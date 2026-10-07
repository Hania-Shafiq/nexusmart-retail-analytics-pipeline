-- =============================================================================
-- Analysis: Q12 Discount Band Unit Economics & Profitability Impact
-- Script: analysis/q12_discount_band_economics.sql
-- Description: Analyzes pricing elasticity, unit economics, gross margins, and
--              return rates segmented by promotional discount depth:
--              '0%', '1-10%', '11-20%', '21-30%', and '>30%'.
-- Metrics Definition (Rule 9):
--   - Lines: Total order items purchased in the discount tier.
--   - Avg Quantity: Average units purchased per order line.
--   - NMV: SUM(net_amount) on non-cancelled lines.
--   - Gross Margin %: ((Net Revenue - Kept Wholesale Cost) / Net Revenue) * 100.
--   - Return Rate %: (Returned Lines / Delivered Lines) * 100.
-- =============================================================================

WITH discount_summary AS (
    SELECT
        f.discount_band,
        COUNT(*) AS lines,
        ROUND(AVG(f.quantity), 2) AS avg_quantity,
        ROUND(SUM(f.net_amount) FILTER (WHERE NOT f.is_cancelled), 2) AS nmv,
        ROUND(SUM(f.net_amount - f.returned_amount) FILTER (WHERE NOT f.is_cancelled), 2) AS net_revenue,
        ROUND(SUM(f.cost_amount) FILTER (WHERE NOT f.is_cancelled AND NOT f.is_returned), 2) AS kept_cost,
        COUNT(*) FILTER (WHERE f.is_delivered) AS delivered_lines,
        COUNT(*) FILTER (WHERE f.is_returned) AS returned_lines
    FROM dw.fact_sales f
    GROUP BY f.discount_band
)
SELECT
    discount_band,
    lines,
    avg_quantity,
    nmv,
    net_revenue,
    ROUND(net_revenue - kept_cost, 2) AS gross_margin_pkr,
    ROUND(100.0 * (net_revenue - kept_cost) / NULLIF(net_revenue, 0), 2) AS gross_margin_pct,
    ROUND(100.0 * returned_lines / NULLIF(delivered_lines, 0), 2) AS return_rate_pct
FROM discount_summary
ORDER BY 
    CASE discount_band
        WHEN '0%' THEN 1
        WHEN '1-10%' THEN 2
        WHEN '11-20%' THEN 3
        WHEN '21-30%' THEN 4
        WHEN '>30%' THEN 5
        ELSE 6
    END;
