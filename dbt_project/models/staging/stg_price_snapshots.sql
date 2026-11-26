WITH ranked_snapshots AS (
    SELECT
        id AS snapshot_id,
        (scraped_at AT TIME ZONE 'Asia/Kolkata')::date AS snapshot_date,
        (scraped_at AT TIME ZONE 'Asia/Kolkata') AS scraped_at_ist,
        retailer,
        sku_id,
        category,
        brand,
        product_name,
        mrp,
        selling_price,
        COALESCE(bank_discount_amount, 0) AS bank_discount_amount,
        effective_price,
        in_stock,
        ROUND(((mrp - selling_price) / NULLIF(mrp, 0)) * 100, 2) AS listed_discount_pct,
        ROUND(((mrp - effective_price) / NULLIF(mrp, 0)) * 100, 2) AS total_discount_pct,
        ROW_NUMBER() OVER (
            PARTITION BY sku_id, retailer, (scraped_at AT TIME ZONE 'Asia/Kolkata')::date
            ORDER BY scraped_at DESC
        ) AS rn
    FROM {{ source('raw_retail', 'daily_price_snapshots') }}
)

SELECT
    snapshot_id,
    snapshot_date,
    scraped_at_ist,
    retailer,
    sku_id,
    category,
    brand,
    product_name,
    mrp,
    selling_price,
    bank_discount_amount,
    effective_price,
    in_stock,
    listed_discount_pct,
    total_discount_pct
FROM ranked_snapshots
WHERE rn = 1