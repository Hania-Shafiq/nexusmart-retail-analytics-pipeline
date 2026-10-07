# NexusMart Power BI DAX Measures Specification

**Author:** NexusMart BI & Analytics Engineering Team  
**Container Table:** `_Measures` (Disconnected calculated table: `_Measures = #table({}, {})`)  
**Compliance:** Strict adherence to [AGENT_RULES.md](file:///c:/Users/PMLS/Desktop/nexusmart-retail-analytics-pipeline/AGENT_RULES.md) Rule 9 (*Standardized Metric Definitions*) and Rule 10 (*Dimensional Schema Constraints*).  
**Standards:**
- Every division strictly utilizes `DIVIDE(numerator, denominator, 0)` to guarantee safe division by zero handling.
- All currency measures formatted in Pakistani Rupees (`PKR #,##0` or `PKR #,##0.00`).
- All rates formatted as percentages (`0.0%` or `0.00%`).
- Clean separation into dedicated **Display Folders**.

---

## Display Folder Structure

```
_Measures
├── 01 Financial & Sales
├── 02 Orders & Basket
├── 03 Logistics & Operations
├── 04 Customer Economics
├── 05 Time Intelligence
└── 06 Cohort Analysis (USERELATIONSHIP)
```

---

## 1. Display Folder: `01 Financial & Sales`

### `Net Merchandise Value` (NMV)
* **Definition:** Sum of line net amounts ($\text{quantity} \times \text{unit\_price} - \text{discount}$) on non-cancelled orders.
* **DAX:**
  ```dax
  Net Merchandise Value = 
  CALCULATE(
      SUM(FactSales[net_amount]),
      FactSales[is_cancelled] = FALSE
  )
  ```
* **Format:** Currency (`PKR #,##0`)
* **Description:** Core gross marketplace merchandise volume excluding cancelled transactions.

### `Refunds`
* **Definition:** Sum of returned amounts on valid approved/refunded return records on non-cancelled orders.
* **DAX:**
  ```dax
  Refunds = 
  CALCULATE(
      SUM(FactSales[returned_amount]),
      FactSales[is_cancelled] = FALSE
  )
  ```
* **Format:** Currency (`PKR #,##0`)
* **Description:** Value of returned merchandise refunded back to customers.

### `Net Revenue`
* **Definition:** Net Merchandise Value minus valid customer refunds.
* **DAX:**
  ```dax
  Net Revenue = 
  [Net Merchandise Value] - [Refunds]
  ```
* **Format:** Currency (`PKR #,##0`)
* **Description:** Recognized net topline revenue retained by the marketplace.

### `COGS (kept goods)`
* **Definition:** Wholesale product acquisition cost for items that were neither cancelled nor returned.
* **DAX:**
  ```dax
  COGS (kept goods) = 
  CALCULATE(
      SUM(FactSales[cost_amount]),
      FactSales[is_cancelled] = FALSE,
      FactSales[is_returned] = FALSE
  )
  ```
* **Format:** Currency (`PKR #,##0`)
* **Description:** Cost of Goods Sold for merchandise actually retained by end customers.

### `Gross Margin`
* **Definition:** Net Revenue minus COGS on kept goods.
* **DAX:**
  ```dax
  Gross Margin = 
  [Net Revenue] - [COGS (kept goods)]
  ```
* **Format:** Currency (`PKR #,##0`)
* **Description:** Product-level gross profit after wholesale costs and return adjustments.

### `Gross Margin %`
* **Definition:** Gross margin expressed as a fraction of Net Revenue.
* **DAX:**
  ```dax
  Gross Margin % = 
  DIVIDE(
      [Gross Margin],
      [Net Revenue],
      0
  )
  ```
* **Format:** Percentage (`0.0%`)
* **Description:** Product gross profitability percentage.

### `Courier Cost`
* **Definition:** Sum of courier shipping fees allocated to non-cancelled order lines.
* **DAX:**
  ```dax
  Courier Cost = 
  CALCULATE(
      SUM(FactSales[shipping_fee_alloc]),
      FactSales[is_cancelled] = FALSE
  )
  ```
* **Format:** Currency (`PKR #,##0`)
* **Description:** Fulfillment and third-party logistics costs absorbed/allocated to sales lines.

### `Contribution Profit`
* **Definition:** Gross Margin minus Courier Cost.
* **DAX:**
  ```dax
  Contribution Profit = 
  [Gross Margin] - [Courier Cost]
  ```
* **Format:** Currency (`PKR #,##0`)
* **Description:** Variable profit remaining after COGS and variable logistics delivery costs.

### `Contribution Margin %`
* **Definition:** Contribution Profit divided by Net Merchandise Value.
* **DAX:**
  ```dax
  Contribution Margin % = 
  DIVIDE(
      [Contribution Profit],
      [Net Merchandise Value],
      0
  )
  ```
* **Format:** Percentage (`0.0%`)
* **Description:** Operating unit economics yield per 100 PKR of GMV.

### `Discount % of Gross`
* **Definition:** Total promotional discount value divided by total gross catalog order value.
* **DAX:**
  ```dax
  Discount % of Gross = 
  DIVIDE(
      SUM(FactSales[discount_amount]),
      SUM(FactSales[gross_amount]),
      0
  )
  ```
* **Format:** Percentage (`0.0%`)
* **Description:** Marketplace promotional markdown intensity across all generated demand.

---

## 2. Display Folder: `02 Orders & Basket`

### `Orders`
* **Definition:** Count of distinct completed (non-cancelled) order IDs.
* **DAX:**
  ```dax
  Orders = 
  CALCULATE(
      DISTINCTCOUNT(FactSales[order_id]),
      FactSales[is_cancelled] = FALSE
  )
  ```
* **Format:** Whole Number (`#,##0`)
* **Description:** Number of realized, non-cancelled customer transactions.

### `All Orders`
* **Definition:** Count of all distinct order IDs, including cancelled orders.
* **DAX:**
  ```dax
  All Orders = 
  DISTINCTCOUNT(FactSales[order_id])
  ```
* **Format:** Whole Number (`#,##0`)
* **Description:** Total checkout attempts / orders created.

### `Cancelled Orders`
* **Definition:** Count of distinct order IDs where `is_cancelled = TRUE`.
* **DAX:**
  ```dax
  Cancelled Orders = 
  CALCULATE(
      DISTINCTCOUNT(FactSales[order_id]),
      FactSales[is_cancelled] = TRUE
  )
  ```
* **Format:** Whole Number (`#,##0`)
* **Description:** Count of orders cancelled prior to completion.

### `Cancellation Rate`
* **Definition:** Distinct cancelled orders divided by all distinct orders.
* **DAX:**
  ```dax
  Cancellation Rate = 
  DIVIDE(
      [Cancelled Orders],
      [All Orders],
      0
  )
  ```
* **Format:** Percentage (`0.0%`)
* **Description:** Share of checkout attempts that drop out due to cancellation.

### `Units Sold`
* **Definition:** Total quantity of physical items sold on non-cancelled lines.
* **DAX:**
  ```dax
  Units Sold = 
  CALCULATE(
      SUM(FactSales[quantity]),
      FactSales[is_cancelled] = FALSE
  )
  ```
* **Format:** Whole Number (`#,##0`)
* **Description:** Total volume of units shipped or committed to non-cancelled orders.

### `AOV` (Average Order Value)
* **Definition:** Net Merchandise Value divided by completed Orders.
* **DAX:**
  ```dax
  AOV = 
  DIVIDE(
      [Net Merchandise Value],
      [Orders],
      0
  )
  ```
* **Format:** Currency (`PKR #,##0`)
* **Description:** Average net order spend per non-cancelled transaction.

### `Items per Order` (Basket Depth)
* **Definition:** Units Sold divided by completed Orders.
* **DAX:**
  ```dax
  Items per Order = 
  DIVIDE(
      [Units Sold],
      [Orders],
      0
  )
  ```
* **Format:** Decimal (`0.00`)
* **Description:** Average physical items bundled per completed order basket.

---

## 3. Display Folder: `03 Logistics & Operations`

### `Delivered Lines`
* **Definition:** Total order lines successfully delivered to customers.
* **DAX:**
  ```dax
  Delivered Lines = 
  CALCULATE(
      COUNTROWS(FactSales),
      FactSales[is_delivered] = TRUE
  )
  ```
* **Format:** Whole Number (`#,##0`)
* **Description:** Total order item rows that reached customer delivery status.

### `Returned Lines`
* **Definition:** Total order lines with a validated returned status.
* **DAX:**
  ```dax
  Returned Lines = 
  CALCULATE(
      COUNTROWS(FactSales),
      FactSales[is_returned] = TRUE
  )
  ```
* **Format:** Whole Number (`#,##0`)
* **Description:** Number of delivered items sent back and approved for return/refund.

### `Return Rate`
* **Definition:** Valid returned lines divided by delivered lines.
* **DAX:**
  ```dax
  Return Rate = 
  DIVIDE(
      [Returned Lines],
      [Delivered Lines],
      0
  )
  ```
* **Format:** Percentage (`0.0%`)
* **Description:** Return frequency evaluated on delivered shipments.

### `On-Time Deliveries`
* **Definition:** Delivered lines that arrived within tier SLA days (Metro <= 3, Tier-2 <= 5, Tier-3 <= 7).
* **DAX:**
  ```dax
  On-Time Deliveries = 
  CALCULATE(
      COUNTROWS(FactSales),
      FactSales[is_delivered] = TRUE,
      FactSales[is_on_time] = TRUE
  )
  ```
* **Format:** Whole Number (`#,##0`)
* **Description:** Shipments reaching customer within promised SLA window.

### `On-Time Rate`
* **Definition:** On-time deliveries divided by all delivered lines.
* **DAX:**
  ```dax
  On-Time Rate = 
  DIVIDE(
      [On-Time Deliveries],
      [Delivered Lines],
      0
  )
  ```
* **Format:** Percentage (`0.0%`)
* **Description:** Logistics SLA compliance percentage.

### `Avg Shipping Days`
* **Definition:** Mean duration in days between order placement and customer delivery.
* **DAX:**
  ```dax
  Avg Shipping Days = 
  CALCULATE(
      AVERAGE(FactSales[shipping_days]),
      FactSales[is_delivered] = TRUE
  )
  ```
* **Format:** Decimal (`0.0` days)
* **Description:** Average transit fulfillment lead time.

---

## 4. Display Folder: `04 Customer Economics`

### `Active Customers`
* **Definition:** Distinct master customers with at least one non-cancelled order line (excluding Unknown member `-1`).
* **DAX:**
  ```dax
  Active Customers = 
  CALCULATE(
      DISTINCTCOUNT(FactSales[customer_key]),
      FactSales[is_cancelled] = FALSE,
      FactSales[customer_key] <> -1
  )
  ```
* **Format:** Whole Number (`#,##0`)
* **Description:** Unique transacting customer count within the filtered context.

### `Repeat Customers`
* **Definition:** Count of distinct active customers who have completed 2 or more non-cancelled orders.
* **DAX:**
  ```dax
  Repeat Customers = 
  CALCULATE(
      COUNTROWS(
          FILTER(
              VALUES(FactSales[customer_key]),
              FactSales[customer_key] <> -1 &&
              CALCULATE(DISTINCTCOUNT(FactSales[order_id]), FactSales[is_cancelled] = FALSE) >= 2
          )
      )
  )
  ```
* **Format:** Whole Number (`#,##0`)
* **Description:** Customers exhibiting multiple transaction loyalty.

### `Repeat Rate`
* **Definition:** Repeat customers divided by Active customers.
* **DAX:**
  ```dax
  Repeat Rate = 
  DIVIDE(
      [Repeat Customers],
      [Active Customers],
      0
  )
  ```
* **Format:** Percentage (`0.0%`)
* **Description:** Customer retention and repurchase rate.

### `Customer LTV` (Observed LTV in Period)
* **Definition:** Net Revenue divided by Active Customers.
* **DAX:**
  ```dax
  Customer LTV = 
  DIVIDE(
      [Net Revenue],
      [Active Customers],
      0
  )
  ```
* **Format:** Currency (`PKR #,##0`)
* **Description:** Realized average monetary yield generated per active buyer.

---

## 5. Display Folder: `05 Time Intelligence`

### `NMV Previous Month`
* **Definition:** Net Merchandise Value shifted back exactly one calendar month.
* **DAX:**
  ```dax
  NMV Previous Month = 
  CALCULATE(
      [Net Merchandise Value],
      DATEADD(DimDate[full_date], -1, MONTH)
  )
  ```
* **Format:** Currency (`PKR #,##0`)
* **Description:** Baseline monthly benchmark for sequential growth evaluation.

### `NMV MoM %` (Month-over-Month Growth)
* **Definition:** Percentage change in NMV relative to the preceding month.
* **DAX:**
  ```dax
  NMV MoM % = 
  DIVIDE(
      [Net Merchandise Value] - [NMV Previous Month],
      [NMV Previous Month],
      0
  )
  ```
* **Format:** Percentage (`+0.0%;-0.0%;0.0%`)
* **Description:** Sequential month-over-month growth rate.

### `NMV 3-month Avg` (Rolling 3-Month Trailing Average)
* **Definition:** Rolling 3-month moving average of Net Merchandise Value.
* **DAX:**
  ```dax
  NMV 3-month Avg = 
  AVERAGEX(
      DATESINPERIOD(
          DimDate[full_date],
          MAX(DimDate[full_date]),
          -3,
          MONTH
      ),
      [Net Merchandise Value]
  )
  ```
* **Format:** Currency (`PKR #,##0`)
* **Description:** Smoothed rolling 3-month demand trend mitigating short-term seasonality spikes.

### `NMV Previous Year`
* **Definition:** Net Merchandise Value shifted back exactly 1 calendar year (365 days).
* **DAX:**
  ```dax
  NMV Previous Year = 
  CALCULATE(
      [Net Merchandise Value],
      DATEADD(DimDate[full_date], -1, YEAR)
  )
  ```
* **Format:** Currency (`PKR #,##0`)
* **Description:** Prior year corresponding NMV baseline.

### `NMV YoY %` (Year-over-Year Growth)
* **Definition:** Percentage growth in NMV versus identical period in previous year.
* **DAX:**
  ```dax
  NMV YoY % = 
  DIVIDE(
      [Net Merchandise Value] - [NMV Previous Year],
      [NMV Previous Year],
      0
  )
  ```
* **Format:** Percentage (`+0.0%;-0.0%;0.0%`)
* **Description:** Annual compound growth trajectory (valid for 2025 vs 2024 comparisons).

---

## 6. Display Folder: `06 Cohort Analysis (USERELATIONSHIP)`

These measures leverage the **inactive** relationships configured between `DimDate[date_key]` and `FactSales` to evaluate events based on arrival or processing date rather than the initial order creation date.

### `Refunds by Return Date`
* **Definition:** Sum of customer refunds grouped by the date the return was accepted/processed.
* **DAX:**
  ```dax
  Refunds by Return Date = 
  CALCULATE(
      [Refunds],
      USERELATIONSHIP(DimDate[date_key], FactSales[return_date_key])
  )
  ```
* **Format:** Currency (`PKR #,##0`)
* **Description:** Measures cash outflows on the day the warehouse processed the return.

### `Delivered Lines by Delivery Date`
* **Definition:** Delivered lines grouped by actual courier delivery date.
* **DAX:**
  ```dax
  Delivered Lines by Delivery Date = 
  CALCULATE(
      [Delivered Lines],
      USERELATIONSHIP(DimDate[date_key], FactSales[delivered_date_key])
  )
  ```
* **Format:** Whole Number (`#,##0`)
* **Description:** Measures fulfillment throughput on the actual day packages reached doorsteps.
