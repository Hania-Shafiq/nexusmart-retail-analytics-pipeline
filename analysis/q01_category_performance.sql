-- =============================================================================
-- Analysis: Q1 Category Performance Analysis
-- Script: analysis/q01_category_performance.sql
-- Description: Calculates NMV, Net Revenue, Kept Cost, Margin in PKR, and Margin %
--              by product category. Ranks each category by Net Revenue and by Margin %.
-- Metrics Definition (Rule 9):
--   - NMV: SUM(net_amount) for non-cancelled lines.
--   - Net Revenue: NMV - SUM(returned_amount) on non-cancelled lines.
--   - Kept Cost: SUM(cost_amount) on lines that are NOT cancelled and NOT returned.
--   - Margin (PKR): Net Revenue - Kept Cost.
--   - Margin %: (Margin / Net Revenue) * 100.
-- =============================================================================

WITH category_summary AS (
    SELECT
        p.category,
        ROUND(SUM(f.net_amount) FILTER (WHERE NOT f.is_cancelled), 2) AS nmv,
        ROUND(SUM(f.net_amount - f.returned_amount) FILTER (WHERE NOT f.is_cancelled), 2) AS net_revenue,
        ROUND(SUM(f.cost_amount) FILTER (WHERE NOT f.is_cancelled AND NOT f.is_returned), 2) AS kept_cost
    FROM dw.fact_sales f
    JOIN dw.dim_product p ON f.product_key = p.product_key
    WHERE p.category != 'Unknown'
    GROUP BY p.category
)
SELECT
    category,
    nmv,
    net_revenue,
    ROUND(net_revenue - kept_cost, 2) AS margin_pkr,
    ROUND(100.0 * (net_revenue - kept_cost) / NULLIF(net_revenue, 0), 2) AS margin_pct,
    DENSE_RANK() OVER (ORDER BY net_revenue DESC) AS revenue_rank,
    DENSE_RANK() OVER (ORDER BY (100.0 * (net_revenue - kept_cost) / NULLIF(net_revenue, 0)) DESC) AS margin_rank
FROM category_summary
ORDER BY revenue_rank ASC;
