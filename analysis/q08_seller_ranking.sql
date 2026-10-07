-- =============================================================================
-- Analysis: Q8 Seller Quality Ranking (Top 10 & Bottom 10) & Score Components
-- Script: analysis/q08_seller_ranking.sql
-- Description: Ranks marketplace sellers by seller_quality_score (0-100), listing
--              the Top 10 and Bottom 10 evaluated sellers (>= 30 order lines).
--              Explicitly breaks down the 4 underlying score components:
--              1. Revenue Percentile (30% weight, percent_rank of NMV)
--              2. Return Performance (25% weight, 1 - min(return_rate / 0.20, 1))
--              3. Cancellation Performance (20% weight, 1 - min(cancel_rate / 0.20, 1))
--              4. On-Time Delivery Performance (25% weight, on_time_rate)
-- Metrics Definition (Rule 9):
--   - NMV: SUM(net_amount) on non-cancelled lines.
--   - Return Rate: Lines with valid returns / delivered lines.
--   - Cancellation Rate: Cancelled distinct orders / total distinct orders.
--   - On-Time Rate: Delivered lines meeting tier SLA / total delivered lines.
-- =============================================================================

WITH evaluated_merchants AS (
    SELECT
        s.seller_id,
        s.seller_name,
        s.seller_quality_score,
        s.seller_quality_band,
        COUNT(f.sales_key) AS evaluated_lines,
        ROUND(SUM(f.net_amount) FILTER (WHERE NOT f.is_cancelled), 2) AS nmv,
        ROUND(100.0 * COUNT(*) FILTER (WHERE f.is_returned) / 
              NULLIF(COUNT(*) FILTER (WHERE f.is_delivered), 0), 2) AS return_rate_pct,
        ROUND(100.0 * COUNT(DISTINCT f.order_id) FILTER (WHERE f.is_cancelled) / 
              NULLIF(COUNT(DISTINCT f.order_id), 0), 2) AS cancel_rate_pct,
        ROUND(100.0 * COUNT(*) FILTER (WHERE f.is_on_time) / 
              NULLIF(COUNT(*) FILTER (WHERE f.is_delivered), 0), 2) AS on_time_rate_pct,
        -- The 4 Weighted Components (pts out of total 100)
        ROUND((30.0 * PERCENT_RANK() OVER (ORDER BY SUM(f.net_amount) FILTER (WHERE NOT f.is_cancelled)))::NUMERIC, 2) AS comp1_revenue_pts,
        ROUND((25.0 * (1.0 - LEAST((COUNT(*) FILTER (WHERE f.is_returned)::NUMERIC / 
            NULLIF(COUNT(*) FILTER (WHERE f.is_delivered), 0)) / 0.20, 1.0)))::NUMERIC, 2) AS comp2_return_pts,
        ROUND((20.0 * (1.0 - LEAST((COUNT(DISTINCT f.order_id) FILTER (WHERE f.is_cancelled)::NUMERIC / 
            NULLIF(COUNT(DISTINCT f.order_id), 0)) / 0.20, 1.0)))::NUMERIC, 2) AS comp3_cancel_pts,
        ROUND((25.0 * (COUNT(*) FILTER (WHERE f.is_on_time)::NUMERIC / 
            NULLIF(COUNT(*) FILTER (WHERE f.is_delivered), 0)))::NUMERIC, 2) AS comp4_ontime_pts,
        DENSE_RANK() OVER (ORDER BY s.seller_quality_score DESC) AS rank_desc,
        DENSE_RANK() OVER (ORDER BY s.seller_quality_score ASC) AS rank_asc
    FROM dw.dim_seller s
    JOIN dw.fact_sales f ON s.seller_key = f.seller_key
    WHERE s.seller_quality_score IS NOT NULL
    GROUP BY s.seller_id, s.seller_name, s.seller_quality_score, s.seller_quality_band
)
SELECT
    CASE WHEN rank_desc <= 10 THEN 'Top 10' ELSE 'Bottom 10' END AS group_type,
    CASE WHEN rank_desc <= 10 THEN rank_desc ELSE (393 - rank_asc) END AS seller_rank,
    seller_id,
    seller_name,
    seller_quality_score,
    seller_quality_band,
    nmv,
    comp1_revenue_pts,
    return_rate_pct,
    comp2_return_pts,
    cancel_rate_pct,
    comp3_cancel_pts,
    on_time_rate_pct,
    comp4_ontime_pts
FROM evaluated_merchants
WHERE rank_desc <= 10 OR rank_asc <= 10
ORDER BY seller_quality_score DESC;
