-- Free-delivery experiment. Requires sql/01_cleaning.sql.
-- Significance tests and confidence intervals are computed in src/zippto/experiment.py.

-- E1: Balance before launch (weeks 1-8), one row per assigned customer
WITH pre AS (
    SELECT customer_id, COUNT(*) AS orders, SUM(gmv) AS gmv
    FROM delivered WHERE NOT since_launch GROUP BY customer_id
)
SELECT e.experiment_group, COUNT(*) AS customers,
       ROUND(AVG(COALESCE(p.orders, 0)), 4) AS pre_orders_per_customer,
       ROUND(AVG(COALESCE(p.gmv, 0)), 2) AS pre_gmv_per_customer,
       ROUND(AVG(date_diff('day', c.signup_date, DATE '2026-09-28')), 2) AS tenure_days
FROM experiment e
JOIN customers c USING (customer_id)
LEFT JOIN pre p USING (customer_id)
GROUP BY e.experiment_group ORDER BY e.experiment_group;

-- E2: Conversion, frequency, AOV and contribution since launch (night orders)
WITH night AS (
    SELECT customer_id, COUNT(*) AS orders, SUM(gmv) AS gmv,
           SUM(contribution + night_store_cost) AS cm_before_store
    FROM delivered WHERE is_night AND since_launch GROUP BY customer_id
)
SELECT e.experiment_group, COUNT(*) AS customers,
       ROUND(100.0 * COUNT(n.customer_id) / COUNT(*), 2) AS conversion_pct,
       ROUND(SUM(COALESCE(n.orders, 0)) * 1.0 / COUNT(*), 4) AS night_orders_per_customer,
       ROUND(SUM(n.gmv) / SUM(n.orders), 2) AS night_aov,
       ROUND(SUM(n.cm_before_store) / SUM(n.orders), 2) AS cm_per_order_before_store,
       ROUND(SUM(COALESCE(n.cm_before_store, 0)) / COUNT(*), 2) AS night_cm_per_customer
FROM experiment e LEFT JOIN night n USING (customer_id)
GROUP BY e.experiment_group ORDER BY e.experiment_group;

-- E3: Week-by-week lift in night orders per assigned customer
WITH sizes AS (SELECT experiment_group, COUNT(*) AS customers FROM experiment GROUP BY experiment_group),
weekly AS (
    SELECT week, experiment_group, COUNT(*) AS orders
    FROM delivered WHERE is_night AND since_launch GROUP BY week, experiment_group
),
rates AS (
    SELECT week, experiment_group, orders * 1.0 / customers AS rate FROM weekly JOIN sizes USING (experiment_group)
)
SELECT t.week, ROUND(t.rate, 4) AS free_delivery, ROUND(c.rate, 4) AS control,
       ROUND(100 * (t.rate / c.rate - 1), 2) AS lift_pct
FROM rates t JOIN rates c ON c.week = t.week AND c.experiment_group = 'control'
WHERE t.experiment_group = 'free_delivery' ORDER BY t.week;
