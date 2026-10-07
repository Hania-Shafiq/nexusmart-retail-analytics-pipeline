-- =============================================================================
-- Analysis: Q15 Monthly Unit Economics & Margin Compression Progression
-- Script: analysis/q15_monthly_unit_economics.sql
-- Description: Longitudinal tracking of unit economic cost drivers across 18 months:
--              - NMV
--              - Discount % of Gross Revenue
--              - Courier Cost % of NMV
--              - Return Refunds % of NMV
--              - Contribution Margin %
--              Includes benchmark comparison rows between the First 3 Months (2024-Q1)
--              and the Last 3 Months (2025-Q2).
-- Metrics Definition (Rule 9):
--   - NMV: SUM(net_amount) on non-cancelled lines.
--   - Discount % of Gross: (Discounts / Gross Revenue) * 100.
--   - Courier Cost % of NMV: (Allocated Shipping / NMV) * 100.
--   - Refunds % of NMV: (Refunded Amount / NMV) * 100.
--   - Contribution Margin %: ((Net Revenue - Kept Cost - Allocated Shipping) / NMV) * 100.
-- =============================================================================

WITH monthly_series AS (
    SELECT
        d.year_month AS period,
        ROUND(SUM(f.net_amount) FILTER (WHERE NOT f.is_cancelled), 2) AS nmv,
        ROUND(100.0 * SUM(f.discount_amount) / NULLIF(SUM(f.gross_amount), 0), 2) AS discount_pct_of_gross,
        ROUND(100.0 * SUM(f.shipping_fee_alloc) / 
              NULLIF(SUM(f.net_amount) FILTER (WHERE NOT f.is_cancelled), 0), 2) AS courier_cost_pct_of_nmv,
        ROUND(100.0 * SUM(f.returned_amount) FILTER (WHERE NOT f.is_cancelled) / 
              NULLIF(SUM(f.net_amount) FILTER (WHERE NOT f.is_cancelled), 0), 2) AS refunds_pct_of_nmv,
        ROUND(100.0 * (SUM(f.net_amount - f.returned_amount) FILTER (WHERE NOT f.is_cancelled) - 
                       SUM(f.cost_amount) FILTER (WHERE NOT f.is_cancelled AND NOT f.is_returned) - 
                       SUM(f.shipping_fee_alloc) FILTER (WHERE NOT f.is_cancelled)) / 
              NULLIF(SUM(f.net_amount) FILTER (WHERE NOT f.is_cancelled), 0), 2) AS contribution_margin_pct,
        1 AS sort_group,
        d.year_month AS sort_key
    FROM dw.fact_sales f
    JOIN dw.dim_date d ON f.date_key = d.date_key
    WHERE f.date_key != -1
    GROUP BY d.year_month
),
benchmark_cohorts AS (
    SELECT
        'Avg First 3 Months (2024-01 to 2024-03)' AS period,
        ROUND(AVG(nmv), 2) AS nmv,
        ROUND(AVG(discount_pct_of_gross), 2) AS discount_pct_of_gross,
        ROUND(AVG(courier_cost_pct_of_nmv), 2) AS courier_cost_pct_of_nmv,
        ROUND(AVG(refunds_pct_of_nmv), 2) AS refunds_pct_of_nmv,
        ROUND(AVG(contribution_margin_pct), 2) AS contribution_margin_pct,
        2 AS sort_group,
        'B1' AS sort_key
    FROM monthly_series
    WHERE sort_key IN ('2024-01', '2024-02', '2024-03')
    UNION ALL
    SELECT
        'Avg Last 3 Months (2025-04 to 2025-06)' AS period,
        ROUND(AVG(nmv), 2) AS nmv,
        ROUND(AVG(discount_pct_of_gross), 2) AS discount_pct_of_gross,
        ROUND(AVG(courier_cost_pct_of_nmv), 2) AS courier_cost_pct_of_nmv,
        ROUND(AVG(refunds_pct_of_nmv), 2) AS refunds_pct_of_nmv,
        ROUND(AVG(contribution_margin_pct), 2) AS contribution_margin_pct,
        2 AS sort_group,
        'B2' AS sort_key
    FROM monthly_series
    WHERE sort_key IN ('2025-04', '2025-05', '2025-06')
),
combined_report AS (
    SELECT * FROM monthly_series
    UNION ALL
    SELECT * FROM benchmark_cohorts
)
SELECT
    period,
    nmv,
    discount_pct_of_gross,
    courier_cost_pct_of_nmv,
    refunds_pct_of_nmv,
    contribution_margin_pct
FROM combined_report
ORDER BY sort_group ASC, sort_key ASC;
