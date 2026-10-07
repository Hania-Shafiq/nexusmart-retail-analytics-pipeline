-- =============================================================================
-- Analysis: Q11 Event Performance & Post-Campaign Cancellation Rates
-- Script: analysis/q11_event_impact_cancellations.sql
-- Description: Analyzes velocity and friction metrics across major calendar events:
--              1. Event Comparison: Normal days, Pre-Eid week, Ramadan, 11.11,
--                 and Blessed Friday (Black Friday) for NMV/day, Cancellation %, Return %.
--              2. Post-Event Analysis: Cancellation and return rates during the
--                 14 days following Eid / 11.11 / Blessed Friday vs all other days.
-- Metrics Definition (Rule 9):
--   - NMV per Day: Total NMV / Number of distinct event calendar days.
--   - Cancellation Rate %: (Cancelled Orders / Total Orders) * 100.
--   - Return Rate %: (Returned Lines / Delivered Lines) * 100.
-- =============================================================================

WITH event_classification AS (
    SELECT
        d.date_key,
        d.full_date,
        CASE
            WHEN d.shopping_event = '11.11' THEN '11.11 Mega Sale'
            WHEN d.shopping_event = 'Blessed Friday' THEN 'Blessed Friday (Black Friday)'
            WHEN d.is_pre_eid_week THEN 'Pre-Eid Week'
            WHEN d.is_ramadan THEN 'Ramadan'
            ELSE 'Normal Days'
        END AS event_name
    FROM dw.dim_date d
    WHERE d.date_key != -1
      AND d.full_date BETWEEN '2024-01-01' AND '2025-06-30'
),
section1_events AS (
    SELECT
        '1. Calendar Event Comparison' AS section,
        c.event_name AS cohort_name,
        COUNT(DISTINCT c.date_key) AS calendar_days,
        ROUND(SUM(f.net_amount) FILTER (WHERE NOT f.is_cancelled) / 
              NULLIF(COUNT(DISTINCT c.date_key), 0), 2) AS nmv_per_day,
        ROUND(SUM(f.net_amount) FILTER (WHERE NOT f.is_cancelled), 2) AS total_nmv,
        COUNT(DISTINCT f.order_id) AS total_orders,
        ROUND(100.0 * COUNT(DISTINCT f.order_id) FILTER (WHERE f.is_cancelled) / 
              NULLIF(COUNT(DISTINCT f.order_id), 0), 2) AS cancellation_rate_pct,
        ROUND(100.0 * COUNT(*) FILTER (WHERE f.is_returned) / 
              NULLIF(COUNT(*) FILTER (WHERE f.is_delivered), 0), 2) AS return_rate_pct,
        1 AS sort_group,
        ROUND(SUM(f.net_amount) FILTER (WHERE NOT f.is_cancelled) / 
              NULLIF(COUNT(DISTINCT c.date_key), 0), 2) AS sort_key
    FROM event_classification c
    JOIN dw.fact_sales f ON c.date_key = f.date_key
    GROUP BY c.event_name
),
major_event_dates AS (
    SELECT DISTINCT full_date
    FROM dw.dim_date
    WHERE (holiday_name ILIKE '%Eid%' OR shopping_event IN ('11.11', 'Blessed Friday'))
      AND date_key != -1
),
post_event_calendar AS (
    SELECT
        d.date_key,
        d.full_date,
        EXISTS (
            SELECT 1 FROM major_event_dates e
            WHERE d.full_date > e.full_date AND d.full_date <= e.full_date + INTERVAL '14 days'
        ) AS is_post_event_window
    FROM dw.dim_date d
    WHERE d.date_key != -1
      AND d.full_date BETWEEN '2024-01-01' AND '2025-06-30'
),
section2_post_events AS (
    SELECT
        '2. 14 Days Post-Event Window vs Other Days' AS section,
        CASE 
            WHEN p.is_post_event_window THEN '14 Days Post-Eid / Major Sale Window' 
            ELSE 'Other Days Benchmark' 
        END AS cohort_name,
        COUNT(DISTINCT p.date_key) AS calendar_days,
        ROUND(SUM(f.net_amount) FILTER (WHERE NOT f.is_cancelled) / 
              NULLIF(COUNT(DISTINCT p.date_key), 0), 2) AS nmv_per_day,
        ROUND(SUM(f.net_amount) FILTER (WHERE NOT f.is_cancelled), 2) AS total_nmv,
        COUNT(DISTINCT f.order_id) AS total_orders,
        ROUND(100.0 * COUNT(DISTINCT f.order_id) FILTER (WHERE f.is_cancelled) / 
              NULLIF(COUNT(DISTINCT f.order_id), 0), 2) AS cancellation_rate_pct,
        ROUND(100.0 * COUNT(*) FILTER (WHERE f.is_returned) / 
              NULLIF(COUNT(*) FILTER (WHERE f.is_delivered), 0), 2) AS return_rate_pct,
        2 AS sort_group,
        ROUND(SUM(f.net_amount) FILTER (WHERE NOT f.is_cancelled) / 
              NULLIF(COUNT(DISTINCT p.date_key), 0), 2) AS sort_key
    FROM post_event_calendar p
    JOIN dw.fact_sales f ON p.date_key = f.date_key
    GROUP BY p.is_post_event_window
),
combined_analysis AS (
    SELECT * FROM section1_events
    UNION ALL
    SELECT * FROM section2_post_events
)
SELECT
    section,
    cohort_name,
    calendar_days,
    nmv_per_day,
    total_nmv,
    total_orders,
    cancellation_rate_pct,
    return_rate_pct
FROM combined_analysis
ORDER BY sort_group ASC, sort_key DESC;
