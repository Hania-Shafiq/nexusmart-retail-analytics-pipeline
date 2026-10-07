-- =============================================================================
-- Analysis: Q5 Gross vs NMV vs Net Revenue & Revenue Leakage Waterfall
-- Script: analysis/q05_revenue_leakage.sql
-- Description: Analyzes the revenue waterfall across product categories from
--              top-line Gross Value down to Net Revenue. Quantifies total revenue
--              leakage resulting from promotional discounts, order cancellations,
--              and customer return refunds.
-- Metrics Definition (Rule 9):
--   - Gross Revenue: SUM(gross_amount) = quantity * unit_price.
--   - Discounts: SUM(discount_amount) promotional deductions.
--   - Cancellation Loss: SUM(net_amount) on cancelled lines.
--   - Return Refunds: SUM(returned_amount) on valid customer returns.
--   - NMV: SUM(net_amount) on non-cancelled lines.
--   - Net Revenue: NMV - Return Refunds.
--   - Total Leakage: Gross Revenue - Net Revenue = Discounts + Cancellations + Refunds.
--   - Leakage %: (Total Leakage / Gross Revenue) * 100.
-- =============================================================================

WITH category_waterfall AS (
    SELECT
        p.category,
        ROUND(SUM(f.gross_amount), 2) AS gross_revenue,
        ROUND(SUM(f.discount_amount), 2) AS total_discounts,
        ROUND(SUM(f.net_amount) FILTER (WHERE f.is_cancelled), 2) AS cancellation_loss,
        ROUND(SUM(f.returned_amount) FILTER (WHERE NOT f.is_cancelled), 2) AS return_refunds,
        ROUND(SUM(f.net_amount) FILTER (WHERE NOT f.is_cancelled), 2) AS nmv,
        ROUND(SUM(f.net_amount - f.returned_amount) FILTER (WHERE NOT f.is_cancelled), 2) AS net_revenue
    FROM dw.fact_sales f
    JOIN dw.dim_product p ON f.product_key = p.product_key
    WHERE p.category != 'Unknown'
    GROUP BY p.category
)
SELECT
    category,
    gross_revenue,
    nmv,
    net_revenue,
    ROUND(gross_revenue - net_revenue, 2) AS total_leakage,
    ROUND(100.0 * (gross_revenue - net_revenue) / NULLIF(gross_revenue, 0), 2) AS leakage_pct,
    total_discounts,
    cancellation_loss,
    return_refunds
FROM category_waterfall
ORDER BY gross_revenue DESC;
