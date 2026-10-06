-- =============================================================================
-- Script: sql/07_load_fact_sales.sql
-- Description: Idempotently loads the central FactSales table in the dw schema:
--              dw.fact_sales (Grain: Exactly 1 row per order_item_id).
--
-- Transformation Logic & Anti-Cartesian Guarantee:
--   1. Payments: Pre-aggregated to 1 row per order_id via DISTINCT ON (order_id)
--      selecting the primary payment method (highest amount, earliest date).
--   2. Shipping: Deduplicated to 1 row per order_id via DISTINCT ON (order_id)
--      selecting the authoritative shipment (delivered date DESC, shipping_id).
--   3. Valid Returns: Filtered to valid returns ('Refunded', 'Approved'),
--      excluding cancelled orders, pre-aggregated to 1 row per order_item_id.
--      Returned amount is strictly capped at line net_amount (returned_amount_capped flag).
--   4. Dimensions: Conformed star joins with fallback to -1 Unknown Member rows
--      for orphan customer, product, seller, and location references.
--   5. Logistics & Financial Measures:
--      - Proportional shipping fee allocation ensuring line sums match order fee.
--      - Unit price and quantity repair per cleaning rules and catalog baselines.
--      - Precise discount derivation from order promotional percentages.
--      - Delivery SLAs: Metro <= 3 days, Tier-2 <= 5 days, Tier-3 <= 7 days.
--
-- Idempotency Policy:
--   - Strict UPSERT: INSERT ... ON CONFLICT (order_item_id) DO UPDATE.
--   - ZERO TRUNCATE: Preserves surrogate primary keys across repeated runs.
--
-- Author: NexusMart Data Engineering Team
-- Compliance: AGENT_RULES.md (Rule 2, 3, 5, 9, 10) & docs/LOADER_PLAN.md.
-- =============================================================================

INSERT INTO dw.fact_sales (
    order_item_id,
    order_id,
    date_key,
    customer_key,
    product_key,
    seller_key,
    location_key,
    return_date_key,
    delivered_date_key,
    quantity,
    unit_price,
    gross_amount,
    discount_amount,
    net_amount,
    cost_amount,
    shipping_fee_alloc,
    return_count,
    returned_amount,
    returned_amount_capped,
    is_returned,
    return_reason,
    return_status,
    days_to_return,
    is_delivered,
    is_cancelled,
    is_in_transit,
    is_on_time,
    shipping_days,
    discount_pct,
    discount_band,
    order_status,
    payment_method,
    channel,
    _loaded_at
)
WITH
-- -----------------------------------------------------------------------------
-- CTE 1: deduped_shipping
-- Purpose: Deduplicates shipments to exactly 1 record per order_id, eliminating
--          multiplication of order lines during star join.
-- -----------------------------------------------------------------------------
deduped_shipping AS (
    SELECT DISTINCT ON (order_id)
        order_id,
        courier,
        shipped_date,
        delivered_date,
        delivery_status,
        shipping_fee
    FROM staging.stg_shipping
    ORDER BY order_id, delivered_date DESC NULLS LAST, shipping_id
),

-- -----------------------------------------------------------------------------
-- CTE 2: aggregated_payments
-- Purpose: Reduces payments to exactly 1 row per order_id, picking the primary
--          payment method by settled volume to avoid Cartesian row expansion.
-- -----------------------------------------------------------------------------
aggregated_payments AS (
    SELECT DISTINCT ON (order_id)
        order_id,
        payment_method AS primary_payment_method,
        payment_status,
        amount AS primary_payment_amount
    FROM staging.stg_payments
    ORDER BY order_id, amount DESC, payment_date ASC NULLS LAST, payment_id
),

-- -----------------------------------------------------------------------------
-- CTE 3: valid_returns_agg
-- Purpose: Pre-aggregates valid, non-rejected return requests to exactly 1 row
--          per order_item_id, extracting cumulative refund and latest return metadata.
-- -----------------------------------------------------------------------------
valid_returns_agg AS (
    SELECT
        order_item_id,
        COUNT(*) AS raw_return_count,
        SUM(refund_amount) AS raw_returned_amount,
        (ARRAY_AGG(return_reason ORDER BY return_date DESC NULLS LAST, return_id DESC))[1] AS latest_reason,
        (ARRAY_AGG(return_status ORDER BY return_date DESC NULLS LAST, return_id DESC))[1] AS latest_status,
        (ARRAY_AGG(return_date ORDER BY return_date DESC NULLS LAST, return_id DESC))[1]   AS latest_return_date
    FROM staging.stg_returns
    WHERE return_status IN ('Refunded', 'Approved')
    GROUP BY order_item_id
),

-- -----------------------------------------------------------------------------
-- CTE 4: prepared_items
-- Purpose: Resolves catalog product metadata, applies quantity bounds (resetting
--          extreme wholesale anomalies > 20 to 1 per cleaning rules), and repairs
--          unreasonable unit prices against catalog baselines.
-- -----------------------------------------------------------------------------
prepared_items AS (
    SELECT
        oi.order_item_id,
        oi.order_id,
        oi.product_id,
        oi.seller_id,
        -- Reset non-positive or bulk quantities (> 20) to 1 per cleaning rules
        CASE
            WHEN oi.quantity <= 0 OR oi.quantity > 20 THEN 1
            ELSE oi.quantity
        END AS quantity,
        -- Repair extreme price outliers and corrupted currency values
        CASE
            WHEN oi.unit_price >= 50000 AND p.list_price >= 50000 THEN ROUND(COALESCE(p.cost_price * 1.5, 1000.0), 2)
            WHEN oi.unit_price >= 50000 AND p.list_price > 0 THEN p.list_price
            WHEN oi.unit_price <= 0 AND p.list_price > 0 AND p.list_price < 50000 THEN p.list_price
            WHEN p.list_price > 0 AND p.list_price < 50000 AND (oi.unit_price / p.list_price NOT BETWEEN 0.6 AND 1.6) THEN p.list_price
            ELSE oi.unit_price
        END AS unit_price,
        p.product_key,
        p.cost_price
    FROM staging.stg_order_items oi
    LEFT JOIN staging.product_id_mapping pm ON oi.product_id = pm.product_id_raw
    LEFT JOIN dw.dim_product p ON COALESCE(pm.master_product_id, oi.product_id) = p.product_id
),

-- -----------------------------------------------------------------------------
-- CTE 5: order_gross_totals
-- Purpose: Computes total order gross across repaired items to serve as the
--          denominator for proportional shipping fee allocation.
-- -----------------------------------------------------------------------------
order_gross_totals AS (
    SELECT
        order_id,
        SUM(quantity * unit_price) AS total_order_gross,
        COUNT(*) AS total_line_count
    FROM prepared_items
    GROUP BY order_id
),

-- -----------------------------------------------------------------------------
-- CTE 6: fact_source
-- Purpose: Performs star schema conformed dimension joins and computes all
--          line-level financial, logistics, return, and status attributes.
-- -----------------------------------------------------------------------------
fact_source AS (
    SELECT
        pi.order_item_id,
        pi.order_id,

        -- Dimension Foreign Keys (with -1 Unknown Member fallback for orphans)
        COALESCE(d_ord.date_key, -1)     AS date_key,
        COALESCE(c.customer_key, -1)     AS customer_key,
        COALESCE(pi.product_key, -1)     AS product_key,
        COALESCE(s.seller_key, -1)       AS seller_key,
        COALESCE(l.location_key, -1)     AS location_key,

        -- Role-Playing Date Keys
        CASE
            WHEN o.order_status = 'Cancelled' OR ret.order_item_id IS NULL OR ret.latest_return_date IS NULL THEN -1
            ELSE COALESCE(d_ret.date_key, -1)
        END AS return_date_key,
        d_deliv.date_key                 AS delivered_date_key,

        -- Purchase Quantitative & Monetary Measures
        pi.quantity,
        pi.unit_price,
        ROUND(pi.quantity * pi.unit_price, 2) AS gross_amount,
        ROUND(pi.quantity * pi.unit_price * COALESCE(o.discount_pct, 0) / 100.0, 2) AS discount_amount,
        ROUND(pi.quantity * pi.unit_price - (pi.quantity * pi.unit_price * COALESCE(o.discount_pct, 0) / 100.0), 2) AS net_amount,
        ROUND(pi.quantity * COALESCE(pi.cost_price, 0.00), 2) AS cost_amount,

        -- Proportional Shipping Fee Allocation
        CASE
            WHEN shp.shipping_fee IS NULL THEN 0.00
            WHEN ogt.total_order_gross > 0 THEN ROUND(shp.shipping_fee * ((pi.quantity * pi.unit_price) / ogt.total_order_gross), 2)
            ELSE ROUND(shp.shipping_fee / ogt.total_line_count, 2)
        END AS shipping_fee_alloc,

        -- Return Measures (Cancelled orders cannot have valid fulfilled returns)
        CASE
            WHEN o.order_status = 'Cancelled' OR ret.order_item_id IS NULL THEN 0
            ELSE ret.raw_return_count
        END AS return_count,

        CASE
            WHEN o.order_status = 'Cancelled' OR ret.order_item_id IS NULL THEN 0.00
            ELSE LEAST(
                ret.raw_returned_amount,
                ROUND(pi.quantity * pi.unit_price - (pi.quantity * pi.unit_price * COALESCE(o.discount_pct, 0) / 100.0), 2)
            )
        END AS returned_amount,

        CASE
            WHEN o.order_status = 'Cancelled' OR ret.order_item_id IS NULL THEN FALSE
            WHEN ret.raw_returned_amount > ROUND(pi.quantity * pi.unit_price - (pi.quantity * pi.unit_price * COALESCE(o.discount_pct, 0) / 100.0), 2) THEN TRUE
            ELSE FALSE
        END AS returned_amount_capped,

        CASE
            WHEN o.order_status = 'Cancelled' OR ret.order_item_id IS NULL THEN FALSE
            ELSE TRUE
        END AS is_returned,

        CASE
            WHEN o.order_status = 'Cancelled' OR ret.order_item_id IS NULL THEN NULL
            ELSE ret.latest_reason
        END AS return_reason,

        CASE
            WHEN o.order_status = 'Cancelled' OR ret.order_item_id IS NULL THEN NULL
            ELSE ret.latest_status
        END AS return_status,

        CASE
            WHEN o.order_status = 'Cancelled' OR ret.order_item_id IS NULL OR ret.latest_return_date IS NULL OR o.order_date IS NULL THEN NULL
            ELSE (ret.latest_return_date - o.order_date)
        END AS days_to_return,

        -- Logistics & Fulfillment Attributes
        COALESCE(shp.delivery_status, o.order_status) = 'Delivered'   AS is_delivered,
        o.order_status = 'Cancelled'                                   AS is_cancelled,
        COALESCE(shp.delivery_status, o.order_status) = 'In Transit'  AS is_in_transit,

        -- On-Time Delivery SLA Verification (Metro <= 3 days, Tier-2 <= 5 days, Tier-3 <= 7 days)
        CASE
            WHEN COALESCE(shp.delivery_status, o.order_status) != 'Delivered'
                 OR shp.shipped_date IS NULL
                 OR shp.delivered_date IS NULL
            THEN NULL
            WHEN COALESCE(l.tier, 'Tier-2') = 'Metro'  THEN (shp.delivered_date - shp.shipped_date <= 3)
            WHEN COALESCE(l.tier, 'Tier-2') = 'Tier-2' THEN (shp.delivered_date - shp.shipped_date <= 5)
            WHEN COALESCE(l.tier, 'Tier-2') = 'Tier-3' THEN (shp.delivered_date - shp.shipped_date <= 7)
            ELSE (shp.delivered_date - shp.shipped_date <= 5)
        END AS is_on_time,

        CASE
            WHEN shp.shipped_date IS NOT NULL AND shp.delivered_date IS NOT NULL THEN (shp.delivered_date - shp.shipped_date)
            ELSE NULL
        END AS shipping_days,

        -- Promotional & Discount Brackets
        COALESCE(o.discount_pct, 0) AS discount_pct,
        CASE
            WHEN COALESCE(o.discount_pct, 0) <= 0 THEN '0%'
            WHEN o.discount_pct BETWEEN 1 AND 10  THEN '1-10%'
            WHEN o.discount_pct BETWEEN 11 AND 20 THEN '11-20%'
            WHEN o.discount_pct BETWEEN 21 AND 30 THEN '21-30%'
            ELSE '>30%'
        END AS discount_band,

        -- Transaction Channel & Method Attributes
        o.order_status,
        COALESCE(pay.primary_payment_method, o.payment_method, 'COD') AS payment_method,
        COALESCE(o.channel, 'Web') AS channel,
        CURRENT_TIMESTAMP AS _loaded_at
    FROM prepared_items pi
    JOIN staging.stg_orders o ON pi.order_id = o.order_id
    JOIN order_gross_totals ogt ON pi.order_id = ogt.order_id
    LEFT JOIN deduped_shipping shp ON pi.order_id = shp.order_id
    LEFT JOIN aggregated_payments pay ON pi.order_id = pay.order_id
    LEFT JOIN valid_returns_agg ret ON pi.order_item_id = ret.order_item_id
    LEFT JOIN staging.customer_id_mapping cm ON o.customer_id = cm.customer_id_raw
    LEFT JOIN dw.dim_customer c ON COALESCE(cm.golden_customer_id, o.customer_id) = c.customer_id
    LEFT JOIN dw.dim_seller s ON pi.seller_id = s.seller_id
    LEFT JOIN dw.dim_location l ON UPPER(o.ship_city_id) = UPPER(l.city_id)
    LEFT JOIN dw.dim_date d_ord ON o.order_date = d_ord.full_date
    LEFT JOIN dw.dim_date d_deliv ON shp.delivered_date = d_deliv.full_date
    LEFT JOIN dw.dim_date d_ret ON ret.latest_return_date = d_ret.full_date
)
SELECT * FROM fact_source
ON CONFLICT (order_item_id) DO UPDATE SET
    order_id               = EXCLUDED.order_id,
    date_key               = EXCLUDED.date_key,
    customer_key           = EXCLUDED.customer_key,
    product_key            = EXCLUDED.product_key,
    seller_key             = EXCLUDED.seller_key,
    location_key           = EXCLUDED.location_key,
    return_date_key        = EXCLUDED.return_date_key,
    delivered_date_key     = EXCLUDED.delivered_date_key,
    quantity               = EXCLUDED.quantity,
    unit_price             = EXCLUDED.unit_price,
    gross_amount           = EXCLUDED.gross_amount,
    discount_amount        = EXCLUDED.discount_amount,
    net_amount             = EXCLUDED.net_amount,
    cost_amount            = EXCLUDED.cost_amount,
    shipping_fee_alloc     = EXCLUDED.shipping_fee_alloc,
    return_count           = EXCLUDED.return_count,
    returned_amount        = EXCLUDED.returned_amount,
    returned_amount_capped = EXCLUDED.returned_amount_capped,
    is_returned            = EXCLUDED.is_returned,
    return_reason          = EXCLUDED.return_reason,
    return_status          = EXCLUDED.return_status,
    days_to_return         = EXCLUDED.days_to_return,
    is_delivered           = EXCLUDED.is_delivered,
    is_cancelled           = EXCLUDED.is_cancelled,
    is_in_transit          = EXCLUDED.is_in_transit,
    is_on_time             = EXCLUDED.is_on_time,
    shipping_days          = EXCLUDED.shipping_days,
    discount_pct           = EXCLUDED.discount_pct,
    discount_band          = EXCLUDED.discount_band,
    order_status           = EXCLUDED.order_status,
    payment_method         = EXCLUDED.payment_method,
    channel                = EXCLUDED.channel,
    _loaded_at             = CURRENT_TIMESTAMP;
