WITH daily_prices AS (
    SELECT * FROM {{ ref('int_price_scd2') }}
),

market_benchmarks AS (
    SELECT
        snapshot_date,
        sku_id,
        MIN(effective_price) FILTER (WHERE in_stock = TRUE) AS market_lowest_effective_price,
        MAX(effective_price) FILTER (WHERE in_stock = TRUE) AS market_highest_effective_price,
        MAX(mrp) - MIN(mrp) AS mrp_anchoring_discrepancy,
        COUNT(DISTINCT retailer) AS tracked_retailers_count
    FROM daily_prices
    GROUP BY snapshot_date, sku_id
)

SELECT
    d.snapshot_date,
    d.sku_id,
    d.category,
    d.brand,
    d.product_name,
    d.retailer,
    d.mrp,
    d.selling_price,
    d.bank_discount_amount,
    d.effective_price,
    d.daily_price_change,
    d.price_movement_status,
    d.in_stock,
    d.new_stockout_flag,
    b.market_lowest_effective_price,
    (d.effective_price - b.market_lowest_effective_price) AS spread_from_lowest,
    CASE
        WHEN d.in_stock = TRUE AND d.effective_price = b.market_lowest_effective_price THEN TRUE
        ELSE FALSE
    END AS is_price_leader,
    b.mrp_anchoring_discrepancy,
    b.tracked_retailers_count
FROM daily_prices d
JOIN market_benchmarks b
    ON d.snapshot_date = b.snapshot_date
    AND d.sku_id = b.sku_id