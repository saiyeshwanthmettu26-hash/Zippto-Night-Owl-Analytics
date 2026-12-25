import duckdb

con = duckdb.connect("zippto.duckdb")

result = con.execute("""
    SELECT COUNT(*)
    FROM read_csv_auto('data/cleaned_orders.csv')
""").fetchone()

print("Total records:", result[0])


#1)how many orders are delivered after cleaning
result = con.execute("""
    SELECT COUNT(*) AS delivered_orders
    FROM read_csv_auto('data/cleaned_orders.csv')
    WHERE status = 'DELIVERED'
""").fetchone()

print("Delivered orders:", result[0])

#2)net gvm rankedby city
result = con.execute("""
    SELECT
        city_clean AS city,
        ROUND(SUM(gmv), 2) AS net_gmv
    FROM read_csv_auto('data/cleaned_orders.csv')
    WHERE status IN ('DELIVERED', 'REFUNDED')
    GROUP BY city_clean
    ORDER BY net_gmv DESC
""").fetchdf()

print(result.to_string(index=False))

#3)share of night orders since launch
result = con.execute("""
    SELECT
        COUNT(*) AS total_orders,

        SUM(
            CASE
                WHEN EXTRACT(HOUR FROM created_at_ist) IN (0, 1, 2, 3)
                THEN 1
                ELSE 0
            END
        ) AS night_orders,

        ROUND(
            100.0 * SUM(
                CASE
                    WHEN EXTRACT(HOUR FROM created_at_ist) IN (0, 1, 2, 3)
                    THEN 1
                    ELSE 0
                END
            ) / COUNT(*),
            2
        ) AS night_order_share_pct

    FROM read_csv_auto('data/cleaned_orders.csv')
    WHERE status IN ('DELIVERED', 'CANCELLED')
""").fetchdf()

print(result.to_string(index=False))


#4)average order value(gvm) of night and day orders since launch
 
result = con.execute("""
    SELECT
        CASE
            WHEN EXTRACT(HOUR FROM created_at_ist) IN (0, 1, 2, 3)
            THEN 'Night'
            ELSE 'Day'
        END AS order_period,

        COUNT(*) AS total_orders,

        ROUND(SUM(gmv), 2) AS total_gmv,

        ROUND(AVG(gmv), 2) AS average_order_value

    FROM read_csv_auto('data/cleaned_orders.csv')

    WHERE status = 'DELIVERED'

    GROUP BY order_period

    ORDER BY order_period
""").fetchdf()

print(result.to_string(index=False))


#5)how orders are delivered within promised time day and night

result = con.execute("""
    SELECT
        CASE
            WHEN EXTRACT(HOUR FROM created_at_ist) IN (0, 1, 2, 3)
            THEN 'Night'
            ELSE 'Day'
        END AS order_period,

        COUNT(*) AS total_orders,

        SUM(
            CASE
                WHEN delivered_minutes <= promised_minutes
                THEN 1
                ELSE 0
            END
        ) AS on_time_orders,

        ROUND(
            100.0 * SUM(
                CASE
                    WHEN delivered_minutes <= promised_minutes
                    THEN 1
                    ELSE 0
                END
            ) / COUNT(*),
            2
        ) AS on_time_percentage

    FROM read_csv_auto('data/cleaned_orders.csv')

    WHERE status = 'DELIVERED'

    GROUP BY order_period

    ORDER BY order_period
""").fetchdf()

print(result.to_string(index=False))

#6)how much it earns per each order day and night

result = con.execute("""
WITH orders AS (
    SELECT
        order_id,
        created_at_ist,
        gmv,
        discount,
        delivery_fee,
        EXTRACT(HOUR FROM created_at_ist) AS order_hour,
        CASE
            WHEN EXTRACT(HOUR FROM created_at_ist) IN (0, 1, 2, 3)
            THEN 'Night'
            ELSE 'Day'
        END AS order_period
    FROM read_csv_auto('data/cleaned_orders.csv')
    WHERE status = 'DELIVERED'
),

order_costs AS (
    SELECT
        o.*,
        r.rider_cost_per_order,
        (0.22 * (o.gmv - o.discount) + o.delivery_fee)
            AS net_revenue,
        r.rider_cost_per_order + 7.0 AS operating_cost
    FROM orders o
    JOIN read_csv_auto('data/cost_rider_by_hour.csv') r
        ON o.order_hour = r.hour
),

period_summary AS (
    SELECT
        order_period,
        COUNT(*) AS total_orders,
        SUM(net_revenue) AS total_revenue,
        SUM(operating_cost) AS total_operating_cost
    FROM order_costs
    GROUP BY order_period
),

refunds AS (
    SELECT
        o.order_period,
        SUM(ref.gmv * 0.22) AS refund_revenue_adjustment
    FROM read_csv_auto('data/cleaned_orders.csv') ref
    JOIN orders o
        ON REPLACE(ref.order_id, '-R', '') = o.order_id
    WHERE ref.status = 'REFUNDED'
    GROUP BY o.order_period
),

night_store_cost AS (
    SELECT 16 * 56 * 2300.0 AS total_night_store_cost
)

SELECT
    p.order_period,
    p.total_orders,
    ROUND(
        (
            p.total_revenue
            - p.total_operating_cost
            + COALESCE(r.refund_revenue_adjustment, 0)
            - CASE
                WHEN p.order_period = 'Night'
                THEN n.total_night_store_cost
                ELSE 0
              END
        ) / p.total_orders,
        2
    ) AS contribution_margin_per_order

FROM period_summary p
LEFT JOIN refunds r
    ON p.order_period = r.order_period
CROSS JOIN night_store_cost n
ORDER BY p.order_period
""").fetchdf()

print(result.to_string(index=False))


#7)which city has worst contribution per night order

result = con.execute("""
WITH night_orders AS (
    SELECT
        order_id,
        city_clean,
        EXTRACT(HOUR FROM created_at_ist) AS order_hour,
        gmv,
        discount,
        delivery_fee
    FROM read_csv_auto('data/cleaned_orders.csv')
    WHERE status = 'DELIVERED'
      AND EXTRACT(HOUR FROM created_at_ist) IN (0, 1, 2, 3)
),

order_costs AS (
    SELECT
        o.*,
        (0.22 * (o.gmv - o.discount) + o.delivery_fee)
            AS net_revenue,
        r.rider_cost_per_order + 7.0 AS operating_cost
    FROM night_orders o
    JOIN read_csv_auto('data/cost_rider_by_hour.csv') r
        ON o.order_hour = r.hour
),

city_summary AS (
    SELECT
        city_clean AS city,
        COUNT(*) AS night_orders,
        SUM(net_revenue - operating_cost) AS contribution_before_store
    FROM order_costs
    GROUP BY city_clean
),

refunds AS (
    SELECT
        o.city_clean AS city,
        SUM(ref.gmv * 0.22) AS refund_adjustment
    FROM read_csv_auto('data/cleaned_orders.csv') ref
    JOIN night_orders o
        ON REPLACE(ref.order_id, '-R', '') = o.order_id
    WHERE ref.status = 'REFUNDED'
    GROUP BY o.city_clean
),

store_counts AS (
    SELECT
        city,
        COUNT(*) AS night_enabled_stores
    FROM read_csv_auto('data/stores.csv')
    WHERE night_enabled = TRUE
    GROUP BY city
)

SELECT
    c.city,
    c.night_orders,
    ROUND(
        (
            c.contribution_before_store
            + COALESCE(r.refund_adjustment, 0)
            - s.night_enabled_stores * 56 * 2300
        ) / c.night_orders,
        2
    ) AS contribution_per_night_order

FROM city_summary c
JOIN store_counts s
    ON LOWER(c.city) = LOWER(s.city)
LEFT JOIN refunds r
    ON c.city = r.city
ORDER BY contribution_per_night_order ASC
""").fetchdf()

print(result.to_string(index=False))


#8)repetative customers on night hwo many times

result = con.execute("""
WITH customer_night_orders AS (
    SELECT
        customer_id,
        COUNT(*) AS night_order_count
    FROM read_csv_auto('data/cleaned_orders.csv')
    WHERE status = 'DELIVERED'
      AND EXTRACT(HOUR FROM created_at_ist) IN (0, 1, 2, 3)
    GROUP BY customer_id
)

SELECT
    COUNT(*) AS total_night_customers,

    SUM(
        CASE
            WHEN night_order_count >= 2 THEN 1
            ELSE 0
        END
    ) AS repeat_customers,

    ROUND(
        100.0 * SUM(
            CASE
                WHEN night_order_count >= 2 THEN 1
                ELSE 0
            END
        ) / COUNT(*),
        2
    ) AS night_repeat_rate_pct

FROM customer_night_orders
""").fetchdf()

print(result.to_string(index=False))

#9)how much refund rate night vs day

result = con.execute("""
WITH delivered_orders AS (
    SELECT
        order_id,
        EXTRACT(HOUR FROM created_at_ist) AS order_hour,
        gmv,
        CASE
            WHEN EXTRACT(HOUR FROM created_at_ist) IN (0, 1, 2, 3)
            THEN 'Night'
            ELSE 'Day'
        END AS order_period
    FROM read_csv_auto('data/cleaned_orders.csv')
    WHERE status = 'DELIVERED'
),

period_gmv AS (
    SELECT
        order_period,
        SUM(gmv) AS total_gmv
    FROM delivered_orders
    GROUP BY order_period
),

refund_amounts AS (
    SELECT
        o.order_period,
        SUM(ABS(r.gmv)) AS refunded_gmv
    FROM read_csv_auto('data/cleaned_orders.csv') r
    JOIN delivered_orders o
        ON REPLACE(r.order_id, '-R', '') = o.order_id
    WHERE r.status = 'REFUNDED'
    GROUP BY o.order_period
)

SELECT
    p.order_period,
    ROUND(p.total_gmv, 2) AS total_gmv,
    ROUND(COALESCE(r.refunded_gmv, 0), 2) AS refunded_gmv,

    ROUND(
        100.0 * COALESCE(r.refunded_gmv, 0) / p.total_gmv,
        2
    ) AS refund_rate_pct

FROM period_gmv p
LEFT JOIN refund_amounts r
    ON p.order_period = r.order_period
ORDER BY p.order_period
""").fetchdf()

print(result.to_string(index=False))

#10)how many duplicates orders rows did we remove

result = con.execute("""
SELECT
    COUNT(*) AS total_rows,
    COUNT(DISTINCT order_id) AS unique_orders,
    COUNT(*) - COUNT(DISTINCT order_id) AS duplicate_order_rows
FROM read_csv_auto('data/orders.csv')
""").fetchdf()

print(result.to_string(index=False))


#11)how many has utc timestamp

result = con.execute("""
SELECT
    COUNT(*) AS total_raw_rows,

    SUM(
        CASE
            WHEN created_at LIKE '%Z'
            THEN 1
            ELSE 0
        END
    ) AS utc_timestamp_rows

FROM read_csv_auto('data/orders.csv', all_varchar= true)
""").fetchdf()

print(result.to_string(index=False))

#12)experiment who orders more free delivery or control
result = con.execute("""
    SELECT *
    FROM read_csv_auto('data/experiment_assignment.csv')
    LIMIT 5
""").fetchdf()

print("\n--- EXPERIMENT ASSIGNMENT SAMPLE ---")
print(result.to_string(index=False))

result = con.execute("""
WITH assignments AS (
    SELECT
        customer_id,
        experiment_group
    FROM read_csv_auto('data/experiment_assignment.csv')
),

night_orders AS (
    SELECT
        customer_id,
        COUNT(*) AS night_order_count
    FROM read_csv_auto('data/cleaned_orders.csv')
    WHERE EXTRACT(HOUR FROM created_at_ist) IN (0, 1, 2, 3)
      AND status IN ('DELIVERED', 'CANCELLED')
    GROUP BY customer_id
),

customer_activity AS (
    SELECT
        a.customer_id,
        a.experiment_group,
        COALESCE(n.night_order_count, 0) AS night_orders
    FROM assignments a
    LEFT JOIN night_orders n
        ON a.customer_id = n.customer_id
),

group_summary AS (
    SELECT
        experiment_group,
        COUNT(*) AS assigned_users,
        SUM(night_orders) AS total_night_orders,
        AVG(night_orders) AS orders_per_user
    FROM customer_activity
    GROUP BY experiment_group
)

SELECT
    experiment_group,
    assigned_users,
    total_night_orders,
    ROUND(orders_per_user, 4) AS night_orders_per_user,
    CASE
        WHEN experiment_group = 'free_delivery'
        THEN ROUND(
            100.0 * (
                orders_per_user -
                (SELECT orders_per_user
                 FROM group_summary
                 WHERE experiment_group = 'control')
            ) /
            (SELECT orders_per_user
             FROM group_summary
             WHERE experiment_group = 'control'),
            2
        )
        ELSE NULL
    END AS lift_pct
FROM group_summary
ORDER BY experiment_group
""").fetchdf()

print("\n--- Q12: FREE DELIVERY EXPERIMENT ---")
print(result.to_string(index=False))