-- Cleaning in SQL (DuckDB). Run from the project root; raw files are only read.

CREATE OR REPLACE TABLE raw_orders AS
SELECT * FROM read_csv('data/raw/orders.csv', header = true, types = {'created_at': 'VARCHAR'});

CREATE OR REPLACE TABLE stores AS SELECT * FROM read_csv('data/raw/stores.csv');
CREATE OR REPLACE TABLE customers AS SELECT * FROM read_csv('data/raw/customers.csv');
CREATE OR REPLACE TABLE experiment AS SELECT * FROM read_csv('data/raw/experiment_assignment.csv');
CREATE OR REPLACE TABLE rider_cost AS SELECT * FROM read_csv('data/raw/cost_rider_by_hour.csv');
CREATE OR REPLACE TABLE costs AS SELECT * FROM read_json_auto('data/raw/cost_sheet.json');

-- Steps 1 and 2: one spelling per city, every timestamp in IST (UTC rows end in 'Z')
CREATE OR REPLACE TABLE standardised AS
SELECT
    * EXCLUDE (city, created_at),
    CASE lower(trim(city))
        WHEN 'bengaluru' THEN 'Bengaluru' WHEN 'bangalore' THEN 'Bengaluru' WHEN 'blr' THEN 'Bengaluru'
        WHEN 'mumbai' THEN 'Mumbai' WHEN 'bombay' THEN 'Mumbai'
        WHEN 'gurugram' THEN 'Gurugram' WHEN 'gurgaon' THEN 'Gurugram'
        WHEN 'hyderabad' THEN 'Hyderabad' WHEN 'hyd' THEN 'Hyderabad'
    END AS city,
    created_at AS created_at_raw,
    CASE WHEN ends_with(created_at, 'Z')
         THEN strptime(created_at, '%Y-%m-%dT%H:%M:%SZ') + INTERVAL 330 MINUTE
         ELSE strptime(created_at, '%Y-%m-%d %H:%M:%S')
    END AS created_at_ist
FROM raw_orders;

-- Step 3: the two copies of a duplicated order agree once standardised, so keep one
CREATE OR REPLACE TABLE deduplicated AS
SELECT * FROM standardised
QUALIFY row_number() OVER (PARTITION BY order_id ORDER BY source_system) = 1;

-- Step 4: remove test orders
CREATE OR REPLACE TABLE no_tests AS
SELECT * FROM deduplicated WHERE NOT is_test AND customer_id <> 'C_TEST_QA';

-- Step 6: refunds are negative rows; link each to its order by removing the '-R' suffix
CREATE OR REPLACE TABLE refunds AS
SELECT regexp_replace(order_id, '-R$', '') AS order_id, -gmv AS refund_amount
FROM no_tests WHERE status = 'REFUNDED';

-- One row per delivered order, with the features and costs used in the analysis
CREATE OR REPLACE TABLE delivered AS
WITH base AS (
    SELECT
        o.order_id, o.customer_id, o.store_id, o.city, o.created_at_ist, o.gmv, o.discount,
        o.delivery_fee, o.promised_minutes, o.delivered_minutes,
        COALESCE(r.refund_amount, 0) AS refund_amount,
        hour(o.created_at_ist) AS hour_ist,
        CAST(o.created_at_ist AS DATE) AS order_date,
        date_diff('day', DATE '2026-08-03', CAST(o.created_at_ist AS DATE)) // 7 + 1 AS week,
        hour(o.created_at_ist) < 4 AS is_night,
        o.created_at_ist >= TIMESTAMP '2026-09-28 00:00:00' AS since_launch,
        e.experiment_group
    FROM no_tests o
    LEFT JOIN refunds r USING (order_id)
    LEFT JOIN experiment e USING (customer_id)
    WHERE o.status = 'DELIVERED'
),
store_night_orders AS (
    SELECT store_id, order_date, COUNT(*) AS n
    FROM base WHERE is_night AND since_launch
    GROUP BY store_id, order_date
),
priced AS (
    SELECT
        b.*,
        c.gross_margin_on_goods * (b.gmv - b.discount) + b.delivery_fee AS net_revenue,
        rc.rider_cost_per_order AS rider_cost,
        c.packaging_cost_per_order AS packaging_cost,
        CASE WHEN b.is_night AND b.since_launch
             THEN c.night_store_cost_per_store_per_night_inr / s.n ELSE 0 END AS night_store_cost
    FROM base b
    CROSS JOIN costs c
    JOIN rider_cost rc ON rc.hour = b.hour_ist
    LEFT JOIN store_night_orders s USING (store_id, order_date)
)
SELECT *, net_revenue - rider_cost - packaging_cost - night_store_cost AS contribution FROM priced;

-- Every night-enabled store on every night since launch (keeps nights with no orders)
CREATE OR REPLACE TABLE store_nights AS
SELECT s.store_id, s.city, CAST(d.day AS DATE) AS order_date,
       COUNT(o.order_id) AS orders,
       ANY_VALUE(c.night_store_cost_per_store_per_night_inr) AS night_store_cost
FROM stores s
CROSS JOIN range(TIMESTAMP '2026-09-28', TIMESTAMP '2026-11-23', INTERVAL 1 DAY) AS d(day)
CROSS JOIN costs c
LEFT JOIN delivered o
       ON o.store_id = s.store_id AND o.order_date = CAST(d.day AS DATE) AND o.is_night
WHERE s.night_enabled
GROUP BY s.store_id, s.city, d.day;
