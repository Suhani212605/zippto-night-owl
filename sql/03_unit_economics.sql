-- Contribution margin build-up since launch. Requires sql/01_cleaning.sql.

-- U1: Night versus day, per order
SELECT CASE WHEN is_night THEN 'Night' ELSE 'Day' END AS period, COUNT(*) AS orders,
       ROUND(AVG(gmv), 2) AS gmv, ROUND(AVG(discount), 2) AS discount,
       ROUND(AVG(delivery_fee), 2) AS delivery_fee, ROUND(AVG(net_revenue), 2) AS net_revenue,
       ROUND(AVG(rider_cost), 2) AS rider_cost, ROUND(AVG(packaging_cost), 2) AS packaging,
       ROUND(AVG(night_store_cost), 2) AS night_store_cost, ROUND(AVG(contribution), 2) AS cm_per_order,
       ROUND(SUM(contribution), 0) AS total_contribution
FROM delivered WHERE since_launch GROUP BY period ORDER BY period;

-- U2: By hour band
SELECT printf('%02d-%02d', (hour_ist // 4) * 4, (hour_ist // 4) * 4 + 4) AS hour_band,
       COUNT(*) AS orders, ROUND(AVG(net_revenue), 2) AS net_revenue, ROUND(AVG(rider_cost), 2) AS rider_cost,
       ROUND(AVG(night_store_cost), 2) AS night_store_cost, ROUND(AVG(contribution), 2) AS cm_per_order,
       ROUND(SUM(contribution), 0) AS total_contribution
FROM delivered WHERE since_launch GROUP BY hour_band ORDER BY hour_band;

-- U3: By city and period
SELECT city, CASE WHEN is_night THEN 'Night' ELSE 'Day' END AS period, COUNT(*) AS orders,
       ROUND(AVG(net_revenue), 2) AS net_revenue, ROUND(AVG(rider_cost), 2) AS rider_cost,
       ROUND(AVG(night_store_cost), 2) AS night_store_cost, ROUND(AVG(contribution), 2) AS cm_per_order,
       ROUND(SUM(contribution), 0) AS total_contribution
FROM delivered WHERE since_launch GROUP BY city, period ORDER BY city, period;

-- U4: Night store-nights and their fixed cost
SELECT COUNT(*) AS store_nights, COUNT(*) FILTER (WHERE orders = 0) AS store_nights_without_orders,
       SUM(night_store_cost) AS total_store_cost, ROUND(AVG(orders), 2) AS avg_orders_per_store_night
FROM store_nights;
