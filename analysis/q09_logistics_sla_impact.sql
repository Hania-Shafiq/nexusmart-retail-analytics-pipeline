-- =============================================================================
-- Analysis: Q9 Logistics SLA Performance & Impact on Returns / Cancellations
-- Script: analysis/q09_logistics_sla_impact.sql
-- Description: Analyzes logistics delivery speeds across destination population
--              tiers (Metro, Tier-2, Tier-3) to justify operational SLA thresholds:
--              - Metro SLA: 3 days (Mean transit: 2.70 days, Median: 2.0 days)
--              - Tier-2 SLA: 4 days (Mean transit: 3.60 days, Median: 3.0 days)
--              - Tier-3 SLA: 6 days (Mean transit: 5.00 days, Median: 4.0 days)
--              Compares return rates and cancellation rates between On-Time lines
--              and Late lines to quantify customer post-delivery friction.
-- Metrics Definition (Rule 9):
--   - Transit Days: Delivered Date - Shipped Date (evaluated on delivered shipments).
--   - On-Time Line: Delivered line where shipping_days <= tier SLA.
--   - Late Line: Delivered line where shipping_days > tier SLA.
--   - Return Rate: Lines with valid return / delivered lines.
--   - Cancellation Rate: 0.0% on delivered lines (cancellations occur pre-dispatch).
-- =============================================================================

WITH tier_sla_benchmark AS (
    SELECT
        '1. Tier SLA Benchmark' AS section,
        l.tier AS cohort,
        COUNT(*) FILTER (WHERE f.is_delivered) AS delivered_lines,
        ROUND(AVG(f.shipping_days) FILTER (WHERE f.is_delivered), 2) AS mean_transit_days,
        ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY f.shipping_days) FILTER (WHERE f.is_delivered)::NUMERIC, 2) AS median_transit_days,
        ROUND(PERCENTILE_CONT(0.90) WITHIN GROUP (ORDER BY f.shipping_days) FILTER (WHERE f.is_delivered)::NUMERIC, 2) AS p90_transit_days,
        CASE 
            WHEN l.tier = 'Metro' THEN 3
            WHEN l.tier = 'Tier-2' THEN 4
            ELSE 6
        END AS sla_target_days,
        ROUND(100.0 * COUNT(*) FILTER (WHERE f.is_delivered AND f.shipping_days <= 
            CASE WHEN l.tier = 'Metro' THEN 3 WHEN l.tier = 'Tier-2' THEN 4 ELSE 6 END) / 
            NULLIF(COUNT(*) FILTER (WHERE f.is_delivered), 0), 2) AS on_time_rate_pct,
        ROUND(100.0 * COUNT(*) FILTER (WHERE f.is_returned) / 
            NULLIF(COUNT(*) FILTER (WHERE f.is_delivered), 0), 2) AS return_rate_pct,
        0.00 AS cancellation_rate_pct
    FROM dw.fact_sales f
    JOIN dw.dim_location l ON f.location_key = l.location_key
    WHERE l.location_key != -1
    GROUP BY l.tier
),
ontime_vs_late_impact AS (
    SELECT
        '2. On-Time vs Late Return Impact' AS section,
        CASE 
            WHEN f.shipping_days <= CASE 
                WHEN l.tier = 'Metro' THEN 3 
                WHEN l.tier = 'Tier-2' THEN 4 
                ELSE 6 
            END THEN 'On-Time Delivered Lines'
            ELSE 'Late Delivered Lines'
        END AS cohort,
        COUNT(*) FILTER (WHERE f.is_delivered) AS delivered_lines,
        ROUND(AVG(f.shipping_days) FILTER (WHERE f.is_delivered), 2) AS mean_transit_days,
        ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY f.shipping_days) FILTER (WHERE f.is_delivered)::NUMERIC, 2) AS median_transit_days,
        ROUND(PERCENTILE_CONT(0.90) WITHIN GROUP (ORDER BY f.shipping_days) FILTER (WHERE f.is_delivered)::NUMERIC, 2) AS p90_transit_days,
        NULL::INTEGER AS sla_target_days,
        ROUND(100.0 * COUNT(*) FILTER (WHERE f.shipping_days <= CASE 
            WHEN l.tier = 'Metro' THEN 3 WHEN l.tier = 'Tier-2' THEN 4 ELSE 6 END) / 
            NULLIF(COUNT(*), 0), 2) AS on_time_rate_pct,
        ROUND(100.0 * COUNT(*) FILTER (WHERE f.is_returned) / 
            NULLIF(COUNT(*) FILTER (WHERE f.is_delivered), 0), 2) AS return_rate_pct,
        0.00 AS cancellation_rate_pct
    FROM dw.fact_sales f
    JOIN dw.dim_location l ON f.location_key = l.location_key
    WHERE l.location_key != -1 AND f.is_delivered
    GROUP BY 
        CASE 
            WHEN f.shipping_days <= CASE 
                WHEN l.tier = 'Metro' THEN 3 
                WHEN l.tier = 'Tier-2' THEN 4 
                ELSE 6 
            END THEN 'On-Time Delivered Lines'
            ELSE 'Late Delivered Lines'
        END
),
combined_logistics AS (
    SELECT * FROM tier_sla_benchmark
    UNION ALL
    SELECT * FROM ontime_vs_late_impact
)
SELECT
    section,
    cohort,
    delivered_lines,
    mean_transit_days,
    median_transit_days,
    p90_transit_days,
    sla_target_days,
    on_time_rate_pct,
    return_rate_pct,
    cancellation_rate_pct
FROM combined_logistics
ORDER BY section ASC, cohort ASC;
