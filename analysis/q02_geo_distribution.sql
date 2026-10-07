-- =============================================================================
-- Analysis: Q2 Geographic Distribution Analysis
-- Script: analysis/q02_geo_distribution.sql
-- Description: Analyzes NMV and national revenue share by:
--              1. Province Summary (all provinces ranked by NMV)
--              2. Population Tier Breakdown (Metro, Tier-2, Tier-3)
--              3. Top 5 Cities by NMV and National Share
--              4. Bottom 10 Cities by NMV and National Share
-- Metrics Definition (Rule 9):
--   - NMV: SUM(net_amount) for non-cancelled lines.
--   - National Share %: (Entity NMV / Total Geographic NMV) * 100.
-- =============================================================================

WITH total_geographic AS (
    SELECT SUM(net_amount) FILTER (WHERE NOT is_cancelled) AS national_nmv
    FROM dw.fact_sales
    WHERE location_key != -1
),
provinces AS (
    SELECT
        '1. Province Summary' AS section,
        l.province AS entity_name,
        l.province AS province,
        'All Tiers' AS tier,
        ROUND(SUM(f.net_amount) FILTER (WHERE NOT f.is_cancelled), 2) AS nmv,
        ROUND(100.0 * SUM(f.net_amount) FILTER (WHERE NOT f.is_cancelled) / (SELECT national_nmv FROM total_geographic), 2) AS share_pct,
        DENSE_RANK() OVER (ORDER BY SUM(f.net_amount) FILTER (WHERE NOT f.is_cancelled) DESC) AS rank_order
    FROM dw.fact_sales f
    JOIN dw.dim_location l ON f.location_key = l.location_key
    WHERE l.location_key != -1
    GROUP BY l.province
),
tiers AS (
    SELECT
        '2. Population Tier Table' AS section,
        l.tier AS entity_name,
        'National' AS province,
        l.tier AS tier,
        ROUND(SUM(f.net_amount) FILTER (WHERE NOT f.is_cancelled), 2) AS nmv,
        ROUND(100.0 * SUM(f.net_amount) FILTER (WHERE NOT f.is_cancelled) / (SELECT national_nmv FROM total_geographic), 2) AS share_pct,
        DENSE_RANK() OVER (ORDER BY SUM(f.net_amount) FILTER (WHERE NOT f.is_cancelled) DESC) AS rank_order
    FROM dw.fact_sales f
    JOIN dw.dim_location l ON f.location_key = l.location_key
    WHERE l.location_key != -1
    GROUP BY l.tier
),
all_cities AS (
    SELECT
        l.city AS entity_name,
        l.province,
        l.tier,
        ROUND(SUM(f.net_amount) FILTER (WHERE NOT f.is_cancelled), 2) AS nmv,
        ROUND(100.0 * SUM(f.net_amount) FILTER (WHERE NOT f.is_cancelled) / (SELECT national_nmv FROM total_geographic), 2) AS share_pct,
        ROW_NUMBER() OVER (ORDER BY SUM(f.net_amount) FILTER (WHERE NOT f.is_cancelled) DESC) AS city_rank_desc,
        ROW_NUMBER() OVER (ORDER BY SUM(f.net_amount) FILTER (WHERE NOT f.is_cancelled) ASC) AS city_rank_asc
    FROM dw.fact_sales f
    JOIN dw.dim_location l ON f.location_key = l.location_key
    WHERE l.location_key != -1
    GROUP BY l.city, l.province, l.tier
),
top_5_cities AS (
    SELECT
        '3. Top 5 Cities' AS section,
        entity_name,
        province,
        tier,
        nmv,
        share_pct,
        city_rank_desc AS rank_order
    FROM all_cities
    WHERE city_rank_desc <= 5
),
bottom_10_cities AS (
    SELECT
        '4. Bottom 10 Cities' AS section,
        entity_name,
        province,
        tier,
        nmv,
        share_pct,
        city_rank_asc AS rank_order
    FROM all_cities
    WHERE city_rank_asc <= 10
),
combined_results AS (
    SELECT * FROM provinces
    UNION ALL
    SELECT * FROM tiers
    UNION ALL
    SELECT * FROM top_5_cities
    UNION ALL
    SELECT * FROM bottom_10_cities
)
SELECT
    section,
    entity_name,
    province,
    tier,
    nmv,
    share_pct,
    rank_order
FROM combined_results
ORDER BY section ASC, rank_order ASC;
