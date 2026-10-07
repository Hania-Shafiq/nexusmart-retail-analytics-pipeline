-- =============================================================================
-- Analysis: Q3 Monthly NMV Trend, MoM Growth & 3-Month Moving Average
-- Script: analysis/q03_monthly_trend.sql
-- Description: Analyzes longitudinal revenue trends by month across 2024-2025.
--              Computes month-over-month (MoM) growth percentage and rolling
--              3-month moving average to smooth seasonality (Ramadan, Q4 campaigns).
-- Metrics Definition (Rule 9):
--   - Monthly NMV: SUM(net_amount) for non-cancelled lines per calendar month.
--   - MoM Growth %: ((NMV_current - NMV_prior) / NMV_prior) * 100.
--   - 3-Month Moving Average: Rolling average of NMV over (2 PRECEDING AND CURRENT ROW).
-- =============================================================================

WITH monthly_sales AS (
    SELECT
        d.year_month,
        d.year,
        d.month,
        ROUND(SUM(f.net_amount) FILTER (WHERE NOT f.is_cancelled), 2) AS monthly_nmv
    FROM dw.fact_sales f
    JOIN dw.dim_date d ON f.date_key = d.date_key
    WHERE f.date_key != -1
    GROUP BY d.year_month, d.year, d.month
)
SELECT
    year_month,
    monthly_nmv,
    ROUND(100.0 * (monthly_nmv - LAG(monthly_nmv) OVER (ORDER BY year_month)) / 
          NULLIF(LAG(monthly_nmv) OVER (ORDER BY year_month), 0), 2) AS mom_growth_pct,
    ROUND(AVG(monthly_nmv) OVER (
        ORDER BY year_month 
        ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
    ), 2) AS moving_avg_3m
FROM monthly_sales
ORDER BY year_month ASC;
