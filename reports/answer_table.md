# Answer table: the 12 business questions

Night = 00:00 to before 04:00 IST. Since launch = 28 September 2026 00:00 IST onwards. Queries run in DuckDB on the tables built by sql/01_cleaning.sql. Each answer was also computed separately in pandas and the two results match (tests/test_project.py).

| # | Question | Answer |
|---|---|---|
| 1 | Delivered orders after cleaning | 316,981 |
| 2 | Net GMV by city since launch, ranked | 1. Bengaluru ₹32,123,771.74; 2. Mumbai ₹29,164,027.49; 3. Gurugram ₹17,017,372.66; 4. Hyderabad ₹16,815,852.52 |
| 3 | Night share of orders since launch | 16.89% (29,343 of 173,726) |
| 4 | Average order value, night and day | Night ₹475.08; day ₹575.30 |
| 5 | On-time delivery %, night and day | Night 80.31%; day 66.58% |
| 6 | Contribution margin per order, night and day | Night -₹21.52; day ₹97.17 |
| 7 | City with most negative CM per night order | Hyderabad (-₹52.14) |
| 8 | Night repeat rate | 85.72% (7,687 of 8,968) |
| 9 | Refund rate, night and day | Night 2.72%; day 1.81% |
| 10 | Duplicate order rows removed | 3,702 |
| 11 | Raw rows stamped in UTC | 102,224 |
| 12 | Night orders per assigned user, free delivery vs control | Free delivery 0.7467; control 0.6501; lift 14.85% |

## Q1. Delivered orders after cleaning

**Answer:** 316,981

**Filters:** Delivered, all 16 weeks (3 Aug - 22 Nov 2026)

**Calculation:** Count the rows left after de-duplication and test removal that have status DELIVERED.

```sql
SELECT COUNT(*) AS delivered_orders FROM delivered;
```

## Q2. Net GMV by city since launch, ranked

**Answer:** 1. Bengaluru ₹32,123,771.74; 2. Mumbai ₹29,164,027.49; 3. Gurugram ₹17,017,372.66; 4. Hyderabad ₹16,815,852.52

**Filters:** Delivered, created ≥ 28 Sep 2026 00:00 IST (weeks 9-16)

**Calculation:** Add up GMV per city and subtract the refunds linked to those orders.

```sql
SELECT RANK() OVER (ORDER BY SUM(gmv - refund_amount) DESC) AS city_rank, city,
       ROUND(SUM(gmv), 2) AS gmv, ROUND(SUM(refund_amount), 2) AS refunds,
       ROUND(SUM(gmv - refund_amount), 2) AS net_gmv
FROM delivered WHERE since_launch GROUP BY city ORDER BY city_rank;
```

## Q3. Night share of orders since launch

**Answer:** 16.89% (29,343 of 173,726)

**Filters:** Delivered, created ≥ 28 Sep 2026 00:00 IST (weeks 9-16)

**Calculation:** Orders placed 00:00-03:59 IST divided by all orders.

```sql
SELECT COUNT(*) FILTER (WHERE is_night) AS night_orders, COUNT(*) AS all_orders,
       ROUND(100.0 * COUNT(*) FILTER (WHERE is_night) / COUNT(*), 2) AS night_share_pct
FROM delivered WHERE since_launch;
```

## Q4. Average order value, night and day

**Answer:** Night ₹475.08; day ₹575.30

**Filters:** Delivered, created ≥ 28 Sep 2026 00:00 IST (weeks 9-16)

**Calculation:** Total GMV divided by number of orders, before discounts.

```sql
SELECT CASE WHEN is_night THEN 'Night' ELSE 'Day' END AS period, COUNT(*) AS orders,
       ROUND(AVG(gmv), 2) AS aov
FROM delivered WHERE since_launch GROUP BY period ORDER BY period;
```

## Q5. On-time delivery %, night and day

**Answer:** Night 80.31%; day 66.58%

**Filters:** Delivered, created ≥ 28 Sep 2026 00:00 IST (weeks 9-16)

**Calculation:** Share with delivered minutes ≤ promised minutes. Night promises are 15 min, day 10 min.

```sql
SELECT CASE WHEN is_night THEN 'Night' ELSE 'Day' END AS period,
       ROUND(100.0 * AVG(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END), 2) AS on_time_pct,
       ROUND(AVG(promised_minutes), 2) AS avg_promised_minutes,
       ROUND(AVG(delivered_minutes), 2) AS avg_delivered_minutes
FROM delivered WHERE since_launch GROUP BY period ORDER BY period;
```

## Q6. Contribution margin per order, night and day

**Answer:** Night -₹21.52; day ₹97.17

**Filters:** Delivered, created ≥ 28 Sep 2026 00:00 IST (weeks 9-16)

**Calculation:** 22% of (GMV - discount) + delivery fee - rider - ₹7 packaging - night store cost, averaged.

```sql
WITH idle AS (
    SELECT COALESCE(SUM(night_store_cost), 0) AS cost FROM store_nights WHERE orders = 0
)
SELECT CASE WHEN is_night THEN 'Night' ELSE 'Day' END AS period, COUNT(*) AS orders,
       ROUND((SUM(contribution) - CASE WHEN is_night THEN ANY_VALUE(idle.cost) ELSE 0 END)
             / COUNT(*), 2) AS cm_per_order
FROM delivered CROSS JOIN idle
WHERE since_launch GROUP BY is_night ORDER BY period;
```

## Q7. City with most negative CM per night order

**Answer:** Hyderabad (-₹52.14)

**Filters:** Delivered, created ≥ 28 Sep 2026 00:00 IST (weeks 9-16), night only

**Calculation:** Average night CM by city, then take the lowest.

```sql
WITH idle AS (
    SELECT city, SUM(CASE WHEN orders = 0 THEN night_store_cost ELSE 0 END) AS cost
    FROM store_nights GROUP BY city
)
SELECT d.city, COUNT(*) AS night_orders,
       ROUND((SUM(d.contribution) - ANY_VALUE(i.cost)) / COUNT(*), 2) AS cm_per_night_order
FROM delivered d JOIN idle i USING (city)
WHERE d.is_night AND d.since_launch
GROUP BY d.city ORDER BY cm_per_night_order;
```

## Q8. Night repeat rate

**Answer:** 85.72% (7,687 of 8,968)

**Filters:** Delivered, created ≥ 28 Sep 2026 00:00 IST (weeks 9-16), night only

**Calculation:** Customers with 2 or more night orders divided by customers with at least one.

```sql
WITH night_customers AS (
    SELECT customer_id, COUNT(*) AS night_orders
    FROM delivered WHERE is_night AND since_launch GROUP BY customer_id
)
SELECT COUNT(*) FILTER (WHERE night_orders >= 2) AS repeat_customers,
       COUNT(*) AS night_customers,
       ROUND(100.0 * COUNT(*) FILTER (WHERE night_orders >= 2) / COUNT(*), 2) AS repeat_rate_pct
FROM night_customers;
```

## Q9. Refund rate, night and day

**Answer:** Night 2.72%; day 1.81%

**Filters:** Delivered, created ≥ 28 Sep 2026 00:00 IST (weeks 9-16)

**Calculation:** Refunded amount divided by GMV. A refund is dated by its original order.

```sql
SELECT CASE WHEN is_night THEN 'Night' ELSE 'Day' END AS period,
       ROUND(SUM(refund_amount), 2) AS refunded_gmv, ROUND(SUM(gmv), 2) AS gmv,
       ROUND(100.0 * SUM(refund_amount) / SUM(gmv), 2) AS refund_rate_pct
FROM delivered WHERE since_launch GROUP BY period ORDER BY period;
```

## Q10. Duplicate order rows removed

**Answer:** 3,702

**Filters:** All raw rows

**Calculation:** Raw rows minus distinct order_id values.

```sql
SELECT (SELECT COUNT(*) FROM raw_orders) - (SELECT COUNT(*) FROM deduplicated) AS duplicate_rows_removed;
```

## Q11. Raw rows stamped in UTC

**Answer:** 102,224

**Filters:** All raw rows, before cleaning

**Calculation:** Count raw created_at values ending in 'Z'.

```sql
SELECT COUNT(*) AS utc_rows FROM raw_orders WHERE ends_with(created_at, 'Z');
```

## Q12. Night orders per assigned user, free delivery vs control

**Answer:** Free delivery 0.7467; control 0.6501; lift 14.85%

**Filters:** Delivered, created ≥ 28 Sep 2026 00:00 IST (weeks 9-16), night only; denominator is every assigned customer

**Calculation:** 15,754 / 21,098 against 13,589 / 20,902.

```sql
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
```
