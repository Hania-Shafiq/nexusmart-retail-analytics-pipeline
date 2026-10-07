-- =============================================================================
-- Script: sql/08_marts.sql
-- Description: Analytical Business Marts Transformation & Enrichment.
--              Enriches dimension tables with behavioral analytics, RFM customer
--              segmentation, and merchant operational quality scorecards.
-- Execution: Runs AFTER FactSales loading (task: build_marts).
-- Compliance: AGENT_RULES.md (Rule 1, 2, 3, 5, 8, 9, 10).
-- Idempotency: Fully idempotent; safe to execute repeatedly without drift.
-- =============================================================================

-- =============================================================================
-- PART 1: DDL Schema Alterations (Idempotent column creation)
-- =============================================================================

-- Add RFM and Customer Lifetime Metrics columns to dw.dim_customer
ALTER TABLE dw.dim_customer ADD COLUMN IF NOT EXISTS first_order_date DATE;
ALTER TABLE dw.dim_customer ADD COLUMN IF NOT EXISTS last_order_date  DATE;
ALTER TABLE dw.dim_customer ADD COLUMN IF NOT EXISTS cohort_month    VARCHAR(7);
ALTER TABLE dw.dim_customer ADD COLUMN IF NOT EXISTS lifetime_orders INTEGER DEFAULT 0;
ALTER TABLE dw.dim_customer ADD COLUMN IF NOT EXISTS lifetime_value  NUMERIC(14, 2) DEFAULT 0.00;
ALTER TABLE dw.dim_customer ADD COLUMN IF NOT EXISTS rfm_r           INTEGER;
ALTER TABLE dw.dim_customer ADD COLUMN IF NOT EXISTS rfm_f           INTEGER;
ALTER TABLE dw.dim_customer ADD COLUMN IF NOT EXISTS rfm_m           INTEGER;

COMMENT ON COLUMN dw.dim_customer.first_order_date IS 'Earliest order placement date (non-cancelled).';
COMMENT ON COLUMN dw.dim_customer.last_order_date  IS 'Most recent order placement date (non-cancelled).';
COMMENT ON COLUMN dw.dim_customer.cohort_month     IS 'Customer acquisition cohort month (YYYY-MM) derived from first order.';
COMMENT ON COLUMN dw.dim_customer.lifetime_orders  IS 'Total count of distinct non-cancelled completed orders.';
COMMENT ON COLUMN dw.dim_customer.lifetime_value   IS 'Total net monetary contribution (net_amount - returned_amount) on non-cancelled lines in PKR.';
COMMENT ON COLUMN dw.dim_customer.rfm_r            IS 'Recency score (1 to 5, where 5 represents the most recent orders).';
COMMENT ON COLUMN dw.dim_customer.rfm_f            IS 'Frequency score (1 to 5, using fixed order count bins).';
COMMENT ON COLUMN dw.dim_customer.rfm_m            IS 'Monetary score (1 to 5, using lifetime value quintiles).';
COMMENT ON COLUMN dw.dim_customer.rfm_segment      IS 'Standard behavioral segment label (Champions, Loyal, Potential Loyalist, etc.).';

-- Add Seller Quality Scorecard columns to dw.dim_seller
ALTER TABLE dw.dim_seller ADD COLUMN IF NOT EXISTS seller_quality_score NUMERIC(5, 2);
ALTER TABLE dw.dim_seller ADD COLUMN IF NOT EXISTS seller_quality_band  VARCHAR(32);

COMMENT ON COLUMN dw.dim_seller.seller_quality_score IS 'Composite marketplace quality score (0-100) based on revenue, return rate, cancellation rate, and delivery SLA.';
COMMENT ON COLUMN dw.dim_seller.seller_quality_band  IS 'Operational tier classification: Excellent, Good, Fair, At risk, or Insufficient data.';


-- =============================================================================
-- PART 2: DimCustomer Enrichment (RFM & Behavioral Segmentation)
--
-- Segmentation Rules:
-- 1. R (Recency): NTILE(5) on last_order_date (5 = most recent).
-- 2. F (Frequency): FIXED bins on distinct non-cancelled orders:
--    - 1 order  -> 1
--    - 2 orders -> 2
--    - 3-4      -> 3
--    - 5-7      -> 4
--    - 8+       -> 5
--    (Fixed bins chosen because NTILE on discrete/tied order frequencies produces arbitrary breaks).
-- 3. M (Monetary): NTILE(5) on lifetime_value (sum of net_amount - returned_amount).
-- 4. Behavioral Segment Hierarchy:
--    - Champions:          R >= 4 AND F >= 4 AND M >= 4
--    - Loyal:              F >= 4
--    - Potential Loyalist: R >= 4 AND F IN (2, 3)
--    - New Customers:      R >= 4 AND F = 1
--    - At Risk:            R <= 2 AND F >= 3
--    - Hibernating:        R <= 2 AND F <= 2
--    - Needs Attention:    All other active order profiles
--    - No Completed Orders: Customers without a non-cancelled line (NOT EXISTS)
--    - Unknown:            Unknown seed customer (-1)
-- =============================================================================

-- Step 2A: Update Customers WITH non-cancelled orders
WITH cust_orders AS (
    SELECT
        f.customer_key,
        MIN(d.full_date) AS first_order_date,
        MAX(d.full_date) AS last_order_date,
        COUNT(DISTINCT f.order_id) AS lifetime_orders,
        ROUND(SUM(f.net_amount - f.returned_amount), 2) AS lifetime_value
    FROM dw.fact_sales f
    JOIN dw.dim_date d ON f.date_key = d.date_key
    WHERE NOT f.is_cancelled
      AND f.customer_key != -1
    GROUP BY f.customer_key
),
cust_rfm AS (
    SELECT
        customer_key,
        first_order_date,
        last_order_date,
        TO_CHAR(first_order_date, 'YYYY-MM') AS cohort_month,
        lifetime_orders,
        lifetime_value,
        -- R: NTILE(5) on last_order_date ASC (5 = most recent dates)
        NTILE(5) OVER (ORDER BY last_order_date ASC) AS rfm_r,
        -- F: FIXED bins
        CASE
            WHEN lifetime_orders >= 8 THEN 5
            WHEN lifetime_orders >= 5 THEN 4
            WHEN lifetime_orders >= 3 THEN 3
            WHEN lifetime_orders = 2  THEN 2
            ELSE 1
        END AS rfm_f,
        -- M: NTILE(5) on lifetime_value ASC (5 = highest value)
        NTILE(5) OVER (ORDER BY lifetime_value ASC) AS rfm_m
    FROM cust_orders
),
cust_segmented AS (
    SELECT
        customer_key,
        first_order_date,
        last_order_date,
        cohort_month,
        lifetime_orders,
        lifetime_value,
        rfm_r,
        rfm_f,
        rfm_m,
        CASE
            WHEN rfm_r >= 4 AND rfm_f >= 4 AND rfm_m >= 4 THEN 'Champions'
            WHEN rfm_f >= 4                                THEN 'Loyal'
            WHEN rfm_r >= 4 AND rfm_f IN (2, 3)            THEN 'Potential Loyalist'
            WHEN rfm_r >= 4 AND rfm_f = 1                 THEN 'New Customers'
            WHEN rfm_r <= 2 AND rfm_f >= 3                THEN 'At Risk'
            WHEN rfm_r <= 2 AND rfm_f <= 2                THEN 'Hibernating'
            ELSE 'Needs Attention'
        END AS rfm_segment
    FROM cust_rfm
)
UPDATE dw.dim_customer c
SET
    first_order_date = s.first_order_date,
    last_order_date  = s.last_order_date,
    cohort_month     = s.cohort_month,
    lifetime_orders  = s.lifetime_orders,
    lifetime_value   = s.lifetime_value,
    rfm_r            = s.rfm_r,
    rfm_f            = s.rfm_f,
    rfm_m            = s.rfm_m,
    rfm_segment      = s.rfm_segment
FROM cust_segmented s
WHERE c.customer_key = s.customer_key;

-- Step 2B: Update Customers WITHOUT completed/non-cancelled orders using NOT EXISTS
UPDATE dw.dim_customer c
SET
    first_order_date = NULL,
    last_order_date  = NULL,
    cohort_month     = NULL,
    lifetime_orders  = 0,
    lifetime_value   = 0.00,
    rfm_r            = NULL,
    rfm_f            = NULL,
    rfm_m            = NULL,
    rfm_segment      = 'No Completed Orders'
WHERE c.customer_key != -1
  AND NOT EXISTS (
      SELECT 1
      FROM dw.fact_sales f
      WHERE f.customer_key = c.customer_key
        AND NOT f.is_cancelled
  );

-- Step 2C: Preserve Unknown Member row (-1)
UPDATE dw.dim_customer
SET
    first_order_date = NULL,
    last_order_date  = NULL,
    cohort_month     = NULL,
    lifetime_orders  = 0,
    lifetime_value   = 0.00,
    rfm_r            = NULL,
    rfm_f            = NULL,
    rfm_m            = NULL,
    rfm_segment      = 'Unknown'
WHERE customer_key = -1;


-- =============================================================================
-- PART 3: DimSeller Quality Scorecard & Operational Classification
--
-- Composite Quality Score Formula (Scale: 0 to 100):
-- Weights:
--   - Revenue Percentile (percent_rank of NMV): 30% (weight: 0.30)
--   - Return Resilience (1 - min(return_rate / 0.20, 1)): 25% (weight: 0.25)
--   - Fulfilment Reliability (1 - min(cancel_rate / 0.20, 1)): 20% (weight: 0.20)
--   - Delivery Speed (on_time_rate): 25% (weight: 0.25)
-- Total Weight: 30% + 25% + 20% + 25% = 100%
--
-- Eligibility Filter:
--   - Only sellers with >= 30 lines are evaluated.
--   - Sellers with < 30 lines (or no lines) receive:
--     seller_quality_score = NULL, seller_quality_band = 'Insufficient data'.
--
-- Performance Bands:
--   - >= 70.0:  'Excellent'
--   - 55.0 - 69.99: 'Good'
--   - 40.0 - 54.99: 'Fair'
--   - < 40.0:   'At risk'
-- =============================================================================

WITH seller_metrics AS (
    SELECT
        s.seller_key,
        COUNT(f.order_item_id) AS total_lines,
        -- NMV = sum(net_amount) on non-cancelled lines
        COALESCE(SUM(f.net_amount) FILTER (WHERE NOT f.is_cancelled), 0.00) AS nmv,
        -- return_rate = delivered returned lines / delivered lines
        COALESCE(
            COUNT(*) FILTER (WHERE f.is_returned)::NUMERIC / 
            NULLIF(COUNT(*) FILTER (WHERE f.is_delivered), 0),
            0.0
        ) AS return_rate,
        -- cancel_rate = cancelled orders / total distinct orders
        COALESCE(
            COUNT(DISTINCT f.order_id) FILTER (WHERE f.is_cancelled)::NUMERIC / 
            NULLIF(COUNT(DISTINCT f.order_id), 0),
            0.0
        ) AS cancel_rate,
        -- on_time_rate = on-time lines / delivered lines with known SLA
        COALESCE(
            COUNT(*) FILTER (WHERE f.is_on_time IS TRUE)::NUMERIC / 
            NULLIF(COUNT(*) FILTER (WHERE f.is_on_time IS NOT NULL), 0),
            0.0
        ) AS on_time_rate
    FROM dw.dim_seller s
    JOIN dw.fact_sales f ON s.seller_key = f.seller_key
    WHERE s.seller_key != -1
    GROUP BY s.seller_key
),
qualified_sellers AS (
    SELECT
        seller_key,
        total_lines,
        nmv,
        return_rate,
        cancel_rate,
        on_time_rate,
        -- Percentile rank of NMV among qualified sellers (0.0 to 1.0)
        PERCENT_RANK() OVER (ORDER BY nmv ASC) AS rev_percentile
    FROM seller_metrics
    WHERE total_lines >= 30
),
seller_scores AS (
    SELECT
        seller_key,
        ROUND(
            (
                0.30 * (rev_percentile * 100.0) +
                0.25 * ((1.0 - LEAST(return_rate / 0.20, 1.0)) * 100.0) +
                0.20 * ((1.0 - LEAST(cancel_rate / 0.20, 1.0)) * 100.0) +
                0.25 * (on_time_rate * 100.0)
            )::NUMERIC,
            2
        ) AS quality_score
    FROM qualified_sellers
)
UPDATE dw.dim_seller s
SET
    seller_quality_score = sc.quality_score,
    seller_quality_band  = CASE
        WHEN sc.quality_score >= 70.0 THEN 'Excellent'
        WHEN sc.quality_score >= 55.0 THEN 'Good'
        WHEN sc.quality_score >= 40.0 THEN 'Fair'
        ELSE 'At risk'
    END
FROM seller_scores sc
WHERE s.seller_key = sc.seller_key;

-- Step 3B: Set 'Insufficient data' for sellers with < 30 lines (or no lines)
UPDATE dw.dim_seller s
SET
    seller_quality_score = NULL,
    seller_quality_band  = 'Insufficient data'
WHERE s.seller_key != -1
  AND NOT EXISTS (
      SELECT 1
      FROM dw.fact_sales f
      WHERE f.seller_key = s.seller_key
      GROUP BY f.seller_key
      HAVING COUNT(*) >= 30
  );

-- Step 3C: Preserve Unknown Seller row (-1)
UPDATE dw.dim_seller
SET
    seller_quality_score = NULL,
    seller_quality_band  = 'Unknown'
WHERE seller_key = -1;
