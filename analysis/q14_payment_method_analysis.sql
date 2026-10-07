-- =============================================================================
-- Analysis: Q14 Payment Method Dynamics & COD Cancellation Plausibility Test
-- Script: analysis/q14_payment_method_analysis.sql
-- Description: Analyzes order cancellation and line return rates by payment method:
--              1. FactSales Transaction Breakdown (COD, Card, JazzCash, EasyPaisa, Bank Transfer).
--              2. Staging Deduplication Verification: Proves whether COD's elevated
--                 cancellation rate (~13.8%) is an artifact of payment retry duplicates
--                 or reflects authentic consumer buying behavior.
-- Metrics Definition (Rule 9):
--   - Distinct Orders: COUNT(DISTINCT order_id).
--   - Cancellation Rate %: (Cancelled Orders / Total Orders) * 100.
--   - Return Rate %: (Returned Lines / Delivered Lines) * 100.
-- =============================================================================

WITH fact_breakdown AS (
    SELECT
        '1. FactSales Payment Method Breakdown' AS section,
        f.payment_method,
        COUNT(DISTINCT f.order_id) AS total_orders,
        COUNT(DISTINCT f.order_id) FILTER (WHERE f.is_cancelled) AS cancelled_orders,
        ROUND(100.0 * COUNT(DISTINCT f.order_id) FILTER (WHERE f.is_cancelled) / 
              NULLIF(COUNT(DISTINCT f.order_id), 0), 2) AS cancellation_pct,
        COUNT(*) FILTER (WHERE f.is_delivered) AS delivered_lines,
        COUNT(*) FILTER (WHERE f.is_returned) AS returned_lines,
        ROUND(100.0 * COUNT(*) FILTER (WHERE f.is_returned) / 
              NULLIF(COUNT(*) FILTER (WHERE f.is_delivered), 0), 2) AS return_pct,
        1 AS sort_group
    FROM dw.fact_sales f
    GROUP BY f.payment_method
),
staging_dedup_test AS (
    SELECT
        '2. Staging Deduplication Robustness Test' AS section,
        p.payment_method,
        COUNT(DISTINCT p.order_id) AS total_orders,
        COUNT(DISTINCT p.order_id) FILTER (WHERE o.order_status = 'Cancelled') AS cancelled_orders,
        ROUND(100.0 * COUNT(DISTINCT p.order_id) FILTER (WHERE o.order_status = 'Cancelled') / 
              NULLIF(COUNT(DISTINCT p.order_id), 0), 2) AS cancellation_pct,
        NULL::BIGINT AS delivered_lines,
        NULL::BIGINT AS returned_lines,
        NULL::NUMERIC AS return_pct,
        2 AS sort_group
    FROM staging.stg_payments p
    JOIN staging.stg_orders o ON p.order_id = o.order_id
    GROUP BY p.payment_method
),
combined_analysis AS (
    SELECT * FROM fact_breakdown
    UNION ALL
    SELECT * FROM staging_dedup_test
)
SELECT
    section,
    payment_method,
    total_orders,
    cancelled_orders,
    cancellation_pct,
    delivered_lines,
    returned_lines,
    return_pct
FROM combined_analysis
ORDER BY sort_group ASC, total_orders DESC;
