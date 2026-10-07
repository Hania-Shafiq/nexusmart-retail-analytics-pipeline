-- =============================================================================
-- Analysis: Q10 High-Return Products in Top NMV Quartile & Outlier Sellers
-- Script: analysis/q10_top_nmv_high_return_products.sql
-- Description: Identifies high-value merchandise driving disproportionate customer
--              returns, and spotlights marketplace sellers with excessive return rates:
--              1. Products in Top NMV Quartile (>= 40 delivered lines) whose
--                 return rate exceeds 2x the marketplace average (5.15% * 2 = 10.30%).
--              2. Outlier Sellers whose overall return rate exceeds 12.0%,
--                 measuring their contribution to total platform returns.
-- Metrics Definition (Rule 9):
--   - Delivered Lines: COUNT(*) FILTER (WHERE is_delivered).
--   - Return Rate %: (Returned Lines / Delivered Lines) * 100.
--   - NMV: SUM(net_amount) on non-cancelled lines.
--   - Share of All Returns %: (Returned Lines / Total Marketplace Returns) * 100.
-- =============================================================================

WITH marketplace_benchmark AS (
    SELECT
        COUNT(*) FILTER (WHERE is_returned) AS total_market_returns,
        ROUND(100.0 * COUNT(*) FILTER (WHERE is_returned) / 
              NULLIF(COUNT(*) FILTER (WHERE is_delivered), 0), 2) AS mkt_return_rate
    FROM dw.fact_sales
),
product_metrics AS (
    SELECT
        p.product_id,
        p.product_name,
        p.category,
        COUNT(*) FILTER (WHERE f.is_delivered) AS delivered_lines,
        COUNT(*) FILTER (WHERE f.is_returned) AS returned_lines,
        ROUND(SUM(f.net_amount) FILTER (WHERE NOT f.is_cancelled), 2) AS nmv,
        ROUND(100.0 * COUNT(*) FILTER (WHERE f.is_returned) / 
              NULLIF(COUNT(*) FILTER (WHERE f.is_delivered), 0), 2) AS return_rate_pct,
        NTILE(4) OVER (ORDER BY SUM(f.net_amount) FILTER (WHERE NOT f.is_cancelled) DESC) AS nmv_quartile
    FROM dw.fact_sales f
    JOIN dw.dim_product p ON f.product_key = p.product_key
    WHERE p.product_key != -1
    GROUP BY p.product_id, p.product_name, p.category
),
high_return_products AS (
    SELECT
        '1. Top-Quartile NMV Products (>2x Mkt Return Rate)' AS section,
        'Product' AS entity_type,
        pm.product_id AS entity_id,
        pm.product_name AS entity_name,
        pm.category AS category_or_tier,
        pm.delivered_lines,
        pm.returned_lines,
        pm.return_rate_pct,
        pm.nmv,
        ROUND(100.0 * pm.returned_lines / (SELECT total_market_returns FROM marketplace_benchmark), 2) AS share_of_all_returns_pct
    FROM product_metrics pm
    WHERE pm.nmv_quartile = 1
      AND pm.delivered_lines >= 40
      AND pm.return_rate_pct > (2.0 * (SELECT mkt_return_rate FROM marketplace_benchmark))
),
seller_metrics AS (
    SELECT
        '2. Outlier Sellers (Return Rate > 12%)' AS section,
        'Seller' AS entity_type,
        s.seller_id AS entity_id,
        s.seller_name AS entity_name,
        s.seller_tier AS category_or_tier,
        COUNT(*) FILTER (WHERE f.is_delivered) AS delivered_lines,
        COUNT(*) FILTER (WHERE f.is_returned) AS returned_lines,
        ROUND(100.0 * COUNT(*) FILTER (WHERE f.is_returned) / 
              NULLIF(COUNT(*) FILTER (WHERE f.is_delivered), 0), 2) AS return_rate_pct,
        ROUND(SUM(f.net_amount) FILTER (WHERE NOT f.is_cancelled), 2) AS nmv,
        ROUND(100.0 * COUNT(*) FILTER (WHERE f.is_returned) / 
              (SELECT total_market_returns FROM marketplace_benchmark), 2) AS share_of_all_returns_pct
    FROM dw.fact_sales f
    JOIN dw.dim_seller s ON f.seller_key = s.seller_key
    WHERE s.seller_key != -1
    GROUP BY s.seller_id, s.seller_name, s.seller_tier
    HAVING (100.0 * COUNT(*) FILTER (WHERE f.is_returned) / 
            NULLIF(COUNT(*) FILTER (WHERE f.is_delivered), 0)) > 12.0
),
combined_results AS (
    SELECT * FROM high_return_products
    UNION ALL
    SELECT * FROM seller_metrics
)
SELECT
    section,
    entity_type,
    entity_id,
    entity_name,
    category_or_tier,
    delivered_lines,
    returned_lines,
    return_rate_pct,
    nmv,
    share_of_all_returns_pct
FROM combined_results
ORDER BY section ASC, return_rate_pct DESC;
