-- =============================================================================
-- Analysis: Q4 Quarterly and Overall Cancellation and Return Rates
-- Script: analysis/q04_cancellation_return_rates.sql
-- Description: Measures order cancellation rate and delivered-line return rate
--              broken down chronologically by quarter (2024-Q1 through 2025-Q2)
--              and consolidated into a total Overall benchmark row.
-- Metrics Definition (Rule 9):
--   - Cancellation Rate: (Distinct Cancelled Orders / Total Distinct Orders) * 100.
--   - Return Rate: (Lines with Valid Return / Delivered Lines) * 100.
-- =============================================================================

WITH quarterly_metrics AS (
    SELECT
        d.year || '-Q' || d.quarter AS period,
        COUNT(DISTINCT f.order_id) AS total_orders,
        COUNT(DISTINCT f.order_id) FILTER (WHERE f.is_cancelled) AS cancelled_orders,
        ROUND(100.0 * COUNT(DISTINCT f.order_id) FILTER (WHERE f.is_cancelled) / 
              NULLIF(COUNT(DISTINCT f.order_id), 0), 2) AS cancellation_rate_pct,
        COUNT(*) FILTER (WHERE f.is_delivered) AS delivered_lines,
        COUNT(*) FILTER (WHERE f.is_returned) AS returned_lines,
        ROUND(100.0 * COUNT(*) FILTER (WHERE f.is_returned) / 
              NULLIF(COUNT(*) FILTER (WHERE f.is_delivered), 0), 2) AS return_rate_pct,
        d.year AS sort_year,
        d.quarter AS sort_quarter
    FROM dw.fact_sales f
    JOIN dw.dim_date d ON f.date_key = d.date_key
    WHERE f.date_key != -1
    GROUP BY d.year, d.quarter
),
overall_metrics AS (
    SELECT
        'Overall' AS period,
        COUNT(DISTINCT f.order_id) AS total_orders,
        COUNT(DISTINCT f.order_id) FILTER (WHERE f.is_cancelled) AS cancelled_orders,
        ROUND(100.0 * COUNT(DISTINCT f.order_id) FILTER (WHERE f.is_cancelled) / 
              NULLIF(COUNT(DISTINCT f.order_id), 0), 2) AS cancellation_rate_pct,
        COUNT(*) FILTER (WHERE f.is_delivered) AS delivered_lines,
        COUNT(*) FILTER (WHERE f.is_returned) AS returned_lines,
        ROUND(100.0 * COUNT(*) FILTER (WHERE f.is_returned) / 
              NULLIF(COUNT(*) FILTER (WHERE f.is_delivered), 0), 2) AS return_rate_pct,
        9999 AS sort_year,
        9 AS sort_quarter
    FROM dw.fact_sales f
    WHERE f.date_key != -1
),
combined_periods AS (
    SELECT * FROM quarterly_metrics
    UNION ALL
    SELECT * FROM overall_metrics
)
SELECT
    period,
    total_orders,
    cancelled_orders,
    cancellation_rate_pct,
    delivered_lines,
    returned_lines,
    return_rate_pct
FROM combined_periods
ORDER BY sort_year ASC, sort_quarter ASC;
