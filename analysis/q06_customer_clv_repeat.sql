-- =============================================================================
-- Analysis: Q6 Customer Lifetime Value (CLV) & Repeat Purchase Rate by Region
-- Script: analysis/q06_customer_clv_repeat.sql
-- Description: Measures observed Customer Lifetime Value (CLV) and repeat buyer
--              rates (customers with >= 2 distinct non-cancelled orders) segmented
--              by the customer's registered geographic home region.
-- Metrics Definition (Rule 9):
--   - Purchasing Customers: Customers having >= 1 non-cancelled order.
--   - Repeat Customers: Customers having >= 2 non-cancelled orders.
--   - Repeat Purchase Rate %: (Repeat Customers / Purchasing Customers) * 100.
--   - Avg CLV (Purchasing): Average lifetime value among active purchasing customers.
--   - Avg CLV (All): Average lifetime value across all registered profiles in region.
--   - Total Regional CLV: Sum of lifetime values for the region.
-- =============================================================================

WITH regional_customers AS (
    SELECT
        COALESCE(NULLIF(home_region, ''), 'Unknown') AS home_region,
        customer_id,
        lifetime_orders,
        lifetime_value
    FROM dw.dim_customer
    WHERE customer_key != -1
)
SELECT
    home_region,
    COUNT(*) AS total_customers,
    COUNT(*) FILTER (WHERE lifetime_orders >= 1) AS purchasing_customers,
    COUNT(*) FILTER (WHERE lifetime_orders >= 2) AS repeat_customers,
    ROUND(100.0 * COUNT(*) FILTER (WHERE lifetime_orders >= 2) / 
          NULLIF(COUNT(*) FILTER (WHERE lifetime_orders >= 1), 0), 2) AS repeat_purchase_rate_pct,
    ROUND(AVG(lifetime_value) FILTER (WHERE lifetime_orders >= 1), 2) AS avg_clv_purchasing_pkr,
    ROUND(AVG(lifetime_value), 2) AS avg_clv_all_pkr,
    ROUND(SUM(lifetime_value), 2) AS total_regional_clv_pkr
FROM regional_customers
GROUP BY home_region
ORDER BY total_regional_clv_pkr DESC;
