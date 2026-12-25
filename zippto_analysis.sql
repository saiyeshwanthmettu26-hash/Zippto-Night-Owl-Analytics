-- ZIPPTO NIGHT OWL ANALYTICS
-- SQL analysis using DuckDB

-- 1. Load project datasets as views
CREATE OR REPLACE VIEW orders AS
SELECT *
FROM read_csv_auto('data/cleaned_orders.csv');

CREATE OR REPLACE VIEW experiment AS
SELECT *
FROM read_csv_auto('data/experiment_assignment.csv');

CREATE OR REPLACE VIEW rider_cost AS
SELECT *
FROM read_csv_auto('data/cost_rider_by_hour.csv');

CREATE OR REPLACE VIEW stores AS
SELECT *
FROM read_csv_auto('data/stores.csv');


-- 2. Total delivered orders
SELECT COUNT(DISTINCT order_id) AS total_delivered_orders
FROM orders
WHERE status = 'DELIVERED';


-- 3. GMV by city, including refund adjustments
SELECT
    city_clean,
    ROUND(SUM(gmv), 2) AS net_gmv
FROM orders
WHERE status IN ('DELIVERED', 'REFUNDED')
GROUP BY city_clean
ORDER BY net_gmv DESC;


-- 4. Day vs Night order performance
SELECT
    CASE
        WHEN EXTRACT(HOUR FROM created_at_ist) < 4
        THEN 'Night'
        ELSE 'Day'
    END AS hour_band,
    COUNT(DISTINCT order_id) AS delivered_orders,
    ROUND(SUM(gmv), 2) AS total_gmv,
    ROUND(SUM(gmv) / COUNT(DISTINCT order_id), 2) AS aov
FROM orders
WHERE status = 'DELIVERED'
GROUP BY hour_band;


-- 5. On-time delivery percentage
SELECT
    CASE
        WHEN EXTRACT(HOUR FROM created_at_ist) < 4
        THEN 'Night'
        ELSE 'Day'
    END AS hour_band,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE delivered_minutes <= promised_minutes
        ) / COUNT(*), 2
    ) AS on_time_percentage
FROM orders
WHERE status = 'DELIVERED'
GROUP BY hour_band;


-- 6. Repeat customers
SELECT
    COUNT(*) AS night_customers,
    COUNT(*) FILTER (WHERE order_count >= 2) AS repeat_customers
FROM (
    SELECT customer_id, COUNT(DISTINCT order_id) AS order_count
    FROM orders
    WHERE status = 'DELIVERED'
      AND EXTRACT(HOUR FROM created_at_ist) < 4
    GROUP BY customer_id
);


-- 7. Orders by experiment group
SELECT
    e.experiment_group,
    COUNT(DISTINCT o.order_id) AS night_orders
FROM experiment e
LEFT JOIN orders o
    ON e.customer_id = o.customer_id
    AND o.status = 'DELIVERED'
    AND EXTRACT(HOUR FROM o.created_at_ist) < 4
GROUP BY e.experiment_group;


-- 8. City-wise night orders
SELECT
    city_clean,
    COUNT(DISTINCT order_id) AS night_orders
FROM orders
WHERE status = 'DELIVERED'
  AND EXTRACT(HOUR FROM created_at_ist) < 4
GROUP BY city_clean
ORDER BY night_orders DESC;


-- 9. Refund GMV by city
SELECT
    city_clean,
    ROUND(SUM(gmv), 2) AS refund_adjustment
FROM orders
WHERE status = 'REFUNDED'
GROUP BY city_clean;


-- 10. Duplicate order ID check
SELECT
    order_id,
    COUNT(*) AS occurrences
FROM orders
GROUP BY order_id
HAVING COUNT(*) > 1;


-- 11. Hour-wise rider cost
SELECT
    hour,
    rider_cost_per_order
FROM rider_cost
ORDER BY hour;


-- 12. Night-enabled stores by city
SELECT
    city,
    COUNT(*) AS night_enabled_stores
FROM stores
WHERE night_enabled = TRUE
GROUP BY city;