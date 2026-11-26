WITH lagged_prices AS (
    SELECT
        *,
        LAG(effective_price) OVER (
            PARTITION BY sku_id, retailer ORDER BY snapshot_date
        ) AS prev_effective_price,
        LAG(in_stock) OVER (
            PARTITION BY sku_id, retailer ORDER BY snapshot_date
        ) AS prev_in_stock
    FROM {{ ref('stg_price_snapshots') }}
)

SELECT
    snapshot_date,
    retailer,
    sku_id,
    category,
    brand,
    product_name,
    mrp,
    selling_price,
    bank_discount_amount,
    effective_price,
    prev_effective_price,
    COALESCE(effective_price - prev_effective_price, 0) AS daily_price_change,
    CASE
        WHEN prev_effective_price IS NULL THEN 'Initial Capture'
        WHEN effective_price < prev_effective_price THEN 'Price Drop'
        WHEN effective_price > prev_effective_price THEN 'Price Hike'
        ELSE 'Unchanged'
    END AS price_movement_status,
    in_stock,
    CASE
        WHEN prev_in_stock = TRUE AND in_stock = FALSE THEN TRUE
        ELSE FALSE
    END AS new_stockout_flag
FROM lagged_prices