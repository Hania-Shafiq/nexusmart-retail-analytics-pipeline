-- =============================================================================
-- Analysis: Q13 Destination Tier Operational & Logistics Performance
-- Script: analysis/q13_destination_tier_logistics.sql
-- Description: Measures fulfillment velocity and customer friction metrics
--              across population destination tiers (Metro, Tier-2, Tier-3):
--              - Average shipping days (shipped to delivered)
--              - On-time delivery rate % (vs tier SLA)
--              - Order cancellation rate %
--              - Delivered line return rate %
-- Metrics Definition (Rule 9):
--   - Avg Shipping Days: AVG(shipping_days) on delivered lines.
--   - On-Time %: (Delivered lines with shipping_days <= SLA / Delivered lines) * 100.
--   - Cancellation %: (Cancelled orders / Total orders) * 100.
--   - Return %: (Lines with valid return / Delivered lines) * 100.
-- =============================================================================

WITH tier_performance AS (
    SELECT
        l.tier,
        COUNT(*) AS total_lines,
        COUNT(DISTINCT f.order_id) AS total_orders,
        COUNT(DISTINCT f.order_id) FILTER (WHERE f.is_cancelled) AS cancelled_orders,
        COUNT(*) FILTER (WHERE f.is_delivered) AS delivered_lines,
        COUNT(*) FILTER (WHERE f.is_returned) AS returned_lines,
        ROUND(AVG(f.shipping_days) FILTER (WHERE f.is_delivered), 2) AS avg_shipping_days,
        ROUND(100.0 * COUNT(*) FILTER (WHERE f.is_on_time) / 
              NULLIF(COUNT(*) FILTER (WHERE f.is_delivered), 0), 2) AS on_time_pct,
        ROUND(100.0 * COUNT(DISTINCT f.order_id) FILTER (WHERE f.is_cancelled) / 
              NULLIF(COUNT(DISTINCT f.order_id), 0), 2) AS cancellation_pct,
        ROUND(100.0 * COUNT(*) FILTER (WHERE f.is_returned) / 
              NULLIF(COUNT(*) FILTER (WHERE f.is_delivered), 0), 2) AS return_pct
    FROM dw.fact_sales f
    JOIN dw.dim_location l ON f.location_key = l.location_key
    WHERE l.location_key != -1
    GROUP BY l.tier
)
SELECT
    tier,
    total_lines,
    total_orders,
    avg_shipping_days,
    on_time_pct,
    cancellation_pct,
    return_pct
FROM tier_performance
ORDER BY 
    CASE tier
        WHEN 'Metro' THEN 1
        WHEN 'Tier-2' THEN 2
        WHEN 'Tier-3' THEN 3
        ELSE 4
    END;
