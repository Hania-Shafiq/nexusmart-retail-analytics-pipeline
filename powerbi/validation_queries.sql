-- =============================================================================
-- Script: powerbi/validation_queries.sql
-- Description: Ground-truth SQL verification suite for NexusMart Power BI KPIs.
--              Enables automated or manual reconciliation between warehouse tables
--              (dw.fact_sales, dw.dim_*) and Power BI DAX cards / visual totals.
--
-- Author: NexusMart Data Engineering & BI Team
-- Compliance: AGENT_RULES.md (Rule 8: No Invented Insights, Rule 9: Standard Metrics, Rule 10: Schema)
-- Database Engine: PostgreSQL 16
-- =============================================================================

-- =============================================================================
-- SECTION 1: FINANCIAL & SALES MEASURES (Display Folder: 01 Financial & Sales)
-- =============================================================================

-- KPI 1: Net Merchandise Value (NMV)
-- DAX: [Net Merchandise Value] = CALCULATE(SUM(FactSales[net_amount]), FactSales[is_cancelled] = FALSE)
-- Target Visual: Executive Overview KPI Card 1
SELECT 
    'Net Merchandise Value (NMV)' AS kpi_name,
    ROUND(SUM(net_amount)::numeric, 2) AS warehouse_value,
    'PKR' AS unit
FROM dw.fact_sales
WHERE is_cancelled = FALSE;


-- KPI 2: Refunds
-- DAX: [Refunds] = CALCULATE(SUM(FactSales[returned_amount]), FactSales[is_cancelled] = FALSE)
-- Target Visual: Executive Overview KPI Card 2 (Sub-callout) & Returns KPI Card 3
SELECT 
    'Refunds' AS kpi_name,
    ROUND(SUM(returned_amount)::numeric, 2) AS warehouse_value,
    'PKR' AS unit
FROM dw.fact_sales
WHERE is_cancelled = FALSE;


-- KPI 3: Net Revenue
-- DAX: [Net Revenue] = [Net Merchandise Value] - [Refunds]
-- Target Visual: Executive Overview KPI Card 2 & Profitability Waterfall
SELECT 
    'Net Revenue' AS kpi_name,
    ROUND((SUM(net_amount) - SUM(returned_amount))::numeric, 2) AS warehouse_value,
    'PKR' AS unit
FROM dw.fact_sales
WHERE is_cancelled = FALSE;


-- KPI 4: COGS (kept goods)
-- DAX: [COGS (kept goods)] = CALCULATE(SUM(FactSales[cost_amount]), FactSales[is_cancelled] = FALSE, FactSales[is_returned] = FALSE)
-- Target Visual: Profitability Table & Waterfall Chart
SELECT 
    'COGS (kept goods)' AS kpi_name,
    ROUND(SUM(cost_amount)::numeric, 2) AS warehouse_value,
    'PKR' AS unit
FROM dw.fact_sales
WHERE is_cancelled = FALSE 
  AND is_returned = FALSE;


-- KPI 5: Gross Margin & Gross Margin %
-- DAX: [Gross Margin] = [Net Revenue] - [COGS (kept goods)]
-- DAX: [Gross Margin %] = DIVIDE([Gross Margin], [Net Revenue], 0)
-- Target Visual: Executive Overview KPI Card 3 & Profitability KPI Card 1 & 2
SELECT 
    'Gross Margin (PKR)' AS kpi_name,
    ROUND((
        SUM(CASE WHEN is_cancelled = FALSE THEN net_amount - returned_amount ELSE 0 END)
        - SUM(CASE WHEN is_cancelled = FALSE AND is_returned = FALSE THEN cost_amount ELSE 0 END)
    )::numeric, 2) AS gross_margin_pkr,
    ROUND((
        (
            SUM(CASE WHEN is_cancelled = FALSE THEN net_amount - returned_amount ELSE 0 END)
            - SUM(CASE WHEN is_cancelled = FALSE AND is_returned = FALSE THEN cost_amount ELSE 0 END)
        )::numeric
        / NULLIF(SUM(CASE WHEN is_cancelled = FALSE THEN net_amount - returned_amount ELSE 0 END), 0)
        * 100
    )::numeric, 2) AS gross_margin_pct
FROM dw.fact_sales;


-- KPI 6: Courier Cost
-- DAX: [Courier Cost] = CALCULATE(SUM(FactSales[shipping_fee_alloc]), FactSales[is_cancelled] = FALSE)
-- Target Visual: Profitability KPI Card 3
SELECT 
    'Courier Cost' AS kpi_name,
    ROUND(SUM(shipping_fee_alloc)::numeric, 2) AS warehouse_value,
    'PKR' AS unit
FROM dw.fact_sales
WHERE is_cancelled = FALSE;


-- KPI 7: Contribution Profit & Contribution Margin %
-- DAX: [Contribution Profit] = [Gross Margin] - [Courier Cost]
-- DAX: [Contribution Margin %] = DIVIDE([Contribution Profit], [Net Merchandise Value], 0)
-- Target Visual: Executive Overview KPI Card 4 & Profitability KPI Card 4 & 5
WITH fin_calc AS (
    SELECT 
        SUM(CASE WHEN is_cancelled = FALSE THEN net_amount ELSE 0 END) AS nmv,
        SUM(CASE WHEN is_cancelled = FALSE THEN net_amount - returned_amount ELSE 0 END) AS net_revenue,
        SUM(CASE WHEN is_cancelled = FALSE AND is_returned = FALSE THEN cost_amount ELSE 0 END) AS cogs_kept,
        SUM(CASE WHEN is_cancelled = FALSE THEN shipping_fee_alloc ELSE 0 END) AS courier_cost
    FROM dw.fact_sales
)
SELECT 
    'Contribution Profit (PKR)' AS kpi_name,
    ROUND(((net_revenue - cogs_kept) - courier_cost)::numeric, 2) AS contribution_profit_pkr,
    ROUND((
        ((net_revenue - cogs_kept) - courier_cost)::numeric 
        / NULLIF(nmv, 0) 
        * 100
    )::numeric, 2) AS contribution_margin_pct
FROM fin_calc;


-- KPI 8: Discount % of Gross
-- DAX: [Discount % of Gross] = DIVIDE(SUM(FactSales[discount_amount]), SUM(FactSales[gross_amount]), 0)
-- Target Visual: Product Analysis & Returns KPI Card 4
SELECT 
    'Discount % of Gross' AS kpi_name,
    ROUND((SUM(discount_amount)::numeric / NULLIF(SUM(gross_amount), 0) * 100)::numeric, 2) AS warehouse_value_pct
FROM dw.fact_sales;


-- =============================================================================
-- SECTION 2: ORDERS & BASKET METRICS (Display Folder: 02 Orders & Basket)
-- =============================================================================

-- KPI 9: Orders (Non-cancelled)
-- DAX: [Orders] = CALCULATE(DISTINCTCOUNT(FactSales[order_id]), FactSales[is_cancelled] = FALSE)
-- Target Visual: Executive Overview KPI Card 5
SELECT 
    'Orders (Non-cancelled)' AS kpi_name,
    COUNT(DISTINCT order_id) AS warehouse_value
FROM dw.fact_sales
WHERE is_cancelled = FALSE;


-- KPI 10: All Orders
-- DAX: [All Orders] = DISTINCTCOUNT(FactSales[order_id])
-- Target Visual: Order Funnel / Waterfall
SELECT 
    'All Orders' AS kpi_name,
    COUNT(DISTINCT order_id) AS warehouse_value
FROM dw.fact_sales;


-- KPI 11: Cancellation Rate
-- DAX: [Cancellation Rate] = DIVIDE([Cancelled Orders], [All Orders], 0)
-- Target Visual: Executive Overview KPI Card 6 & Returns KPI Card 1
SELECT 
    'Cancellation Rate' AS kpi_name,
    ROUND((
        COUNT(DISTINCT CASE WHEN is_cancelled = TRUE THEN order_id END)::numeric
        / NULLIF(COUNT(DISTINCT order_id), 0)
        * 100
    )::numeric, 2) AS cancellation_rate_pct
FROM dw.fact_sales;


-- KPI 12: Units Sold
-- DAX: [Units Sold] = CALCULATE(SUM(FactSales[quantity]), FactSales[is_cancelled] = FALSE)
-- Target Visual: Executive Overview & Product Analysis
SELECT 
    'Units Sold' AS kpi_name,
    SUM(quantity) AS warehouse_value
FROM dw.fact_sales
WHERE is_cancelled = FALSE;


-- KPI 13: Average Order Value (AOV)
-- DAX: [AOV] = DIVIDE([Net Merchandise Value], [Orders], 0)
-- Target Visual: Executive Overview & Customer Analysis
SELECT 
    'Average Order Value (AOV)' AS kpi_name,
    ROUND((
        SUM(net_amount)::numeric 
        / NULLIF(COUNT(DISTINCT order_id), 0)
    )::numeric, 2) AS aov_pkr
FROM dw.fact_sales
WHERE is_cancelled = FALSE;


-- =============================================================================
-- SECTION 3: LOGISTICS & OPERATIONS (Display Folder: 03 Logistics & Operations)
-- =============================================================================

-- KPI 14: Delivered Lines
-- DAX: [Delivered Lines] = CALCULATE(COUNTROWS(FactSales), FactSales[is_delivered] = TRUE)
-- Target Visual: Geography & Logistics Summary
SELECT 
    'Delivered Lines' AS kpi_name,
    COUNT(*) AS warehouse_value
FROM dw.fact_sales
WHERE is_delivered = TRUE;


-- KPI 15: Returned Lines
-- DAX: [Returned Lines] = CALCULATE(COUNTROWS(FactSales), FactSales[is_returned] = TRUE)
-- Target Visual: Returns & Cancellations
SELECT 
    'Returned Lines' AS kpi_name,
    COUNT(*) AS warehouse_value
FROM dw.fact_sales
WHERE is_returned = TRUE;


-- KPI 16: Return Rate
-- DAX: [Return Rate] = DIVIDE([Returned Lines], [Delivered Lines], 0)
-- Target Visual: Returns KPI Card 2 & Category Return Risk Scatter
SELECT 
    'Return Rate' AS kpi_name,
    ROUND((
        COUNT(CASE WHEN is_returned = TRUE THEN 1 END)::numeric
        / NULLIF(COUNT(CASE WHEN is_delivered = TRUE THEN 1 END), 0)
        * 100
    )::numeric, 2) AS return_rate_pct
FROM dw.fact_sales;


-- KPI 17: On-Time Rate
-- DAX: [On-Time Rate] = DIVIDE(CALCULATE(COUNTROWS(FactSales), FactSales[is_on_time] = TRUE, FactSales[is_delivered] = TRUE), [Delivered Lines], 0)
-- Target Visual: Geography Destination Tier Table & Seller Scorecard
SELECT 
    'On-Time Rate' AS kpi_name,
    ROUND((
        COUNT(CASE WHEN is_delivered = TRUE AND is_on_time = TRUE THEN 1 END)::numeric
        / NULLIF(COUNT(CASE WHEN is_delivered = TRUE THEN 1 END), 0)
        * 100
    )::numeric, 2) AS on_time_rate_pct
FROM dw.fact_sales;


-- KPI 18: Avg Shipping Days
-- DAX: [Avg Shipping Days] = CALCULATE(AVERAGE(FactSales[shipping_days]), FactSales[is_delivered] = TRUE)
-- Target Visual: Geography SLA Table
SELECT 
    'Avg Shipping Days' AS kpi_name,
    ROUND(AVG(shipping_days)::numeric, 2) AS avg_shipping_days
FROM dw.fact_sales
WHERE is_delivered = TRUE;


-- =============================================================================
-- SECTION 4: CUSTOMER ECONOMICS (Display Folder: 04 Customer Economics)
-- =============================================================================

-- KPI 19: Active Customers
-- DAX: [Active Customers] = CALCULATE(DISTINCTCOUNT(FactSales[customer_key]), FactSales[is_cancelled] = FALSE, FactSales[customer_key] <> -1)
-- Target Visual: Customer Analysis KPI Card 1
SELECT 
    'Active Customers' AS kpi_name,
    COUNT(DISTINCT customer_key) AS warehouse_value
FROM dw.fact_sales
WHERE is_cancelled = FALSE 
  AND customer_key <> -1;


-- KPI 20: Repeat Customers & Repeat Rate
-- DAX: [Repeat Customers] = Count of active customers with >= 2 non-cancelled orders
-- DAX: [Repeat Rate] = DIVIDE([Repeat Customers], [Active Customers], 0)
-- Target Visual: Customer Analysis KPI Cards 2 & 3
WITH cust_orders AS (
    SELECT 
        customer_key,
        COUNT(DISTINCT order_id) AS completed_orders
    FROM dw.fact_sales
    WHERE is_cancelled = FALSE 
      AND customer_key <> -1
    GROUP BY customer_key
)
SELECT 
    'Customer Retention' AS kpi_name,
    COUNT(*) AS active_customers,
    COUNT(CASE WHEN completed_orders >= 2 THEN 1 END) AS repeat_customers,
    ROUND((
        COUNT(CASE WHEN completed_orders >= 2 THEN 1 END)::numeric
        / NULLIF(COUNT(*), 0)
        * 100
    )::numeric, 2) AS repeat_rate_pct
FROM cust_orders;


-- KPI 21: Customer LTV (Observed LTV in Period)
-- DAX: [Customer LTV] = DIVIDE([Net Revenue], [Active Customers], 0)
-- Target Visual: Customer Analysis KPI Card 4
WITH cust_spend AS (
    SELECT 
        customer_key,
        SUM(net_amount - returned_amount) AS customer_net_revenue
    FROM dw.fact_sales
    WHERE is_cancelled = FALSE 
      AND customer_key <> -1
    GROUP BY customer_key
)
SELECT 
    'Observed Customer LTV' AS kpi_name,
    ROUND(AVG(customer_net_revenue)::numeric, 2) AS customer_ltv_pkr
FROM cust_spend;


-- =============================================================================
-- SECTION 5: TIME INTELLIGENCE & MOMENTUM (Display Folder: 05 Time Intelligence)
-- =============================================================================

-- KPI 22 & 23: Monthly NMV, Previous Month NMV, MoM %, and 3-Month Moving Average
-- DAX: [NMV Previous Month], [NMV MoM %], [NMV 3-month Avg]
-- Target Visual: Time Analysis Page & Monthly Momentum Chart
WITH monthly_nmv AS (
    SELECT 
        d.year,
        d.month,
        d.year_month,
        SUM(f.net_amount) AS nmv
    FROM dw.fact_sales f
    JOIN dw.dim_date d ON f.date_key = d.date_key
    WHERE f.is_cancelled = FALSE 
      AND d.date_key <> -1
    GROUP BY d.year, d.month, d.year_month
)
SELECT 
    year_month,
    ROUND(nmv::numeric, 2) AS current_nmv,
    ROUND(LAG(nmv, 1) OVER (ORDER BY year, month)::numeric, 2) AS nmv_previous_month,
    ROUND((
        (nmv - LAG(nmv, 1) OVER (ORDER BY year, month))::numeric 
        / NULLIF(LAG(nmv, 1) OVER (ORDER BY year, month), 0) 
        * 100
    )::numeric, 2) AS nmv_mom_pct,
    ROUND(
        AVG(nmv) OVER (
            ORDER BY year, month 
            ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
        )::numeric, 2
    ) AS nmv_3_month_avg
FROM monthly_nmv
ORDER BY year, month;


-- KPI 24: Year-over-Year NMV & Growth %
-- DAX: [NMV YoY %]
-- Target Visual: Time Analysis KPI Card 4
WITH annual_nmv AS (
    SELECT 
        d.year,
        SUM(f.net_amount) AS nmv
    FROM dw.fact_sales f
    JOIN dw.dim_date d ON f.date_key = d.date_key
    WHERE f.is_cancelled = FALSE
      AND d.date_key <> -1
    GROUP BY d.year
)
SELECT 
    year,
    ROUND(nmv::numeric, 2) AS annual_nmv,
    ROUND(LAG(nmv, 1) OVER (ORDER BY year)::numeric, 2) AS previous_year_nmv,
    ROUND((
        (nmv - LAG(nmv, 1) OVER (ORDER BY year))::numeric
        / NULLIF(LAG(nmv, 1) OVER (ORDER BY year), 0)
        * 100
    )::numeric, 2) AS nmv_yoy_pct
FROM annual_nmv
ORDER BY year;
