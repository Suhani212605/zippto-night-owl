-- The 12 business questions. Requires sql/01_cleaning.sql.

-- Q1: Delivered orders after cleaning, all 16 weeks
SELECT COUNT(*) AS delivered_orders FROM delivered;

-- Q2: Net GMV (GMV minus refunds) by city since launch, ranked
SELECT RANK() OVER (ORDER BY SUM(gmv - refund_amount) DESC) AS city_rank, city,
       ROUND(SUM(gmv), 2) AS gmv, ROUND(SUM(refund_amount), 2) AS refunds,
       ROUND(SUM(gmv - refund_amount), 2) AS net_gmv
FROM delivered WHERE since_launch GROUP BY city ORDER BY city_rank;

-- Q3: Share of orders since launch that are night orders
SELECT COUNT(*) FILTER (WHERE is_night) AS night_orders, COUNT(*) AS all_orders,
       ROUND(100.0 * COUNT(*) FILTER (WHERE is_night) / COUNT(*), 2) AS night_share_pct
FROM delivered WHERE since_launch;

-- Q4: Average order value (GMV), night and day, since launch
SELECT CASE WHEN is_night THEN 'Night' ELSE 'Day' END AS period, COUNT(*) AS orders,
       ROUND(AVG(gmv), 2) AS aov
FROM delivered WHERE since_launch GROUP BY period ORDER BY period;

-- Q5: On-time percentage, night and day, since launch
SELECT CASE WHEN is_night THEN 'Night' ELSE 'Day' END AS period,
       ROUND(100.0 * AVG(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END), 2) AS on_time_pct,
       ROUND(AVG(promised_minutes), 2) AS avg_promised_minutes,
       ROUND(AVG(delivered_minutes), 2) AS avg_delivered_minutes
FROM delivered WHERE since_launch GROUP BY period ORDER BY period;

-- Q6: Contribution margin per order, night and day, since launch (empty store-nights included)
WITH idle AS (
    SELECT COALESCE(SUM(night_store_cost), 0) AS cost FROM store_nights WHERE orders = 0
)
SELECT CASE WHEN is_night THEN 'Night' ELSE 'Day' END AS period, COUNT(*) AS orders,
       ROUND((SUM(contribution) - CASE WHEN is_night THEN ANY_VALUE(idle.cost) ELSE 0 END)
             / COUNT(*), 2) AS cm_per_order
FROM delivered CROSS JOIN idle
WHERE since_launch GROUP BY is_night ORDER BY period;

-- Q7: City with the most negative contribution margin per night order
WITH idle AS (
    SELECT city, SUM(CASE WHEN orders = 0 THEN night_store_cost ELSE 0 END) AS cost
    FROM store_nights GROUP BY city
)
SELECT d.city, COUNT(*) AS night_orders,
       ROUND((SUM(d.contribution) - ANY_VALUE(i.cost)) / COUNT(*), 2) AS cm_per_night_order
FROM delivered d JOIN idle i USING (city)
WHERE d.is_night AND d.since_launch
GROUP BY d.city ORDER BY cm_per_night_order;

-- Q8: Night repeat rate
WITH night_customers AS (
    SELECT customer_id, COUNT(*) AS night_orders
    FROM delivered WHERE is_night AND since_launch GROUP BY customer_id
)
SELECT COUNT(*) FILTER (WHERE night_orders >= 2) AS repeat_customers,
       COUNT(*) AS night_customers,
       ROUND(100.0 * COUNT(*) FILTER (WHERE night_orders >= 2) / COUNT(*), 2) AS repeat_rate_pct
FROM night_customers;

-- Q9: Refund rate (refunded GMV as % of GMV), night and day, since launch
SELECT CASE WHEN is_night THEN 'Night' ELSE 'Day' END AS period,
       ROUND(SUM(refund_amount), 2) AS refunded_gmv, ROUND(SUM(gmv), 2) AS gmv,
       ROUND(100.0 * SUM(refund_amount) / SUM(gmv), 2) AS refund_rate_pct
FROM delivered WHERE since_launch GROUP BY period ORDER BY period;

-- Q10: Duplicate order rows removed
SELECT (SELECT COUNT(*) FROM raw_orders) - (SELECT COUNT(*) FROM deduplicated) AS duplicate_rows_removed;

-- Q11: Raw rows with timestamps in UTC
SELECT COUNT(*) AS utc_rows FROM raw_orders WHERE ends_with(created_at, 'Z');

-- Q12: Night orders per assigned user, free delivery vs control, since launch
WITH assigned AS (
    SELECT experiment_group, COUNT(*) AS users FROM experiment GROUP BY experiment_group
),
night AS (
    SELECT experiment_group, COUNT(*) AS night_orders
    FROM delivered WHERE is_night AND since_launch GROUP BY experiment_group
),
rates AS (
    SELECT experiment_group, users, night_orders, night_orders * 1.0 / users AS per_user
    FROM assigned JOIN night USING (experiment_group)
)
SELECT experiment_group, users, night_orders, ROUND(per_user, 4) AS night_orders_per_user,
       ROUND(100 * (per_user / (SELECT per_user FROM rates WHERE experiment_group = 'control') - 1), 2)
           AS lift_vs_control_pct
FROM rates ORDER BY experiment_group;
