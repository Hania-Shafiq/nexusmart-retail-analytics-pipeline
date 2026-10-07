# NexusMart Power BI Report Pages Specification

**Author:** NexusMart BI & Analytics Engineering Team  
**Architecture:** 8 Analytical Pages + 1 Drill-Through Page + 1 Custom Tooltip Page  
**Compliance:** Strict adherence to [AGENT_RULES.md](file:///c:/Users/PMLS/Desktop/nexusmart-retail-analytics-pipeline/AGENT_RULES.md) Rule 9 & 10.  
**Theme:** Styled per [`powerbi/theme.json`](file:///c:/Users/PMLS/Desktop/nexusmart-retail-analytics-pipeline/powerbi/theme.json).

---

## Global Report Standards

### 1. Global Slicers (Top Filter Header / Sync Slicers across Pages 1–8)
Every analytical page features a uniform top horizontal filter bar (or collapsible filter drawer) containing synchronized slicers:
1. **Date Range Slicer:** `DimDate[full_date]` (Between date range slider; defaults to latest available 12 months).
2. **Product Category:** `DimProduct[category]` (Dropdown / multi-select with search).
3. **Geographic Region:** `DimLocation[region]` (Dropdown: *Punjab, Sindh, KPK, Islamabad, Balochistan*).
4. **Seller Tier:** `DimSeller[tier]` (Dropdown: *Gold, Silver, Bronze*).
5. **Customer RFM Segment:** `DimCustomer[rfm_segment]` (Dropdown: *Champions, Loyal, Potential Loyalist, New Customers, At Risk, Hibernating, Needs Attention*).

### 2. Bookmark Pair: `Revenue View` vs `Margin View`
An interactive button pair placed in the top-right header toggles the primary executive visuals between:
- **Bookmark 1: "Revenue View"**
  - Displays Topline volume: `Net Merchandise Value`, `Orders`, `AOV`, `Units Sold`.
  - Visuals show sales volume trends, category GMV bars, and regional volume shares.
- **Bookmark 2: "Margin View"**
  - Displays Unit Economics: `Net Revenue`, `Gross Margin`, `Gross Margin %`, `Contribution Profit`, `Contribution Margin %`.
  - Visuals show profit waterfall, category gross margin percentages, and logistics cost drag.

---

## Page 1: Executive Overview

**Objective:** High-level C-suite dashboard summarizing overall marketplace velocity, fulfillment health, and bottom-line profit.

### Visual Layout & Configuration
| Visual Name | Visual Type | Primary Fields & Measures | Formatting & Rules |
|:---|:---|:---|:---|
| **KPI Card 1** | Single Value Card | `[Net Merchandise Value]` | Title: "Net Merchandise Value (NMV)", formatted as `PKR #,##0`. |
| **KPI Card 2** | Single Value Card | `[Net Revenue]` | Title: "Net Revenue", formatted as `PKR #,##0`. Sub-callout: `Refunds`. |
| **KPI Card 3** | Single Value Card | `[Gross Margin %]` | Title: "Gross Margin %", formatted as `0.0%`. Green if >= 30%, Amber if 20-30%, Red if < 20%. |
| **KPI Card 4** | Single Value Card | `[Contribution Margin %]` | Title: "Contribution Margin %", formatted as `0.0%`. |
| **KPI Card 5** | Single Value Card | `[Orders]` | Title: "Total Orders", formatted as `#,##0`. |
| **KPI Card 6** | Single Value Card | `[Cancellation Rate]` | Title: "Cancellation Rate", formatted as `0.0%`. Red if > 12%. |
| **Monthly Trend** | Line and Clustered Column Chart | **X-Axis:** `DimDate[year_month]`<br>**Columns:** `[Net Merchandise Value]`<br>**Line:** `[Contribution Margin %]` | Shows monthly GMV expansion against unit economics profitability margin. |
| **Category Breakdown** | Horizontal Bar Chart | **Y-Axis:** `DimProduct[category]`<br>**X-Axis:** `[Net Merchandise Value]`<br>**Tooltip:** `[Gross Margin %]`, `[Units Sold]` | Sorted descending by `[Net Merchandise Value]`. |
| **Regional Sales Share** | Donut Chart | **Legend:** `DimLocation[region]`<br>**Values:** `[Net Merchandise Value]` | Data labels show Category Name + % of total. |
| **Order Status Waterfall** | Waterfall Chart | **Category:** Breakdowns from `[All Orders]` $\rightarrow$ `[Cancelled Orders]` $\rightarrow$ `[Delivered Lines]` $\rightarrow$ `[Returned Lines]` | Visualizes gross demand attrition down to kept goods. |

---

## Page 2: Time Analysis & Seasonality

**Objective:** Temporal trends, monthly rolling velocity, day-of-week demand curves, and promotional holiday spikes (Eid, Ramadan, 11.11, Black Friday).

### Visual Layout & Configuration
| Visual Name | Visual Type | Primary Fields & Measures | Formatting & Rules |
|:---|:---|:---|:---|
| **KPI Card 1** | Card | `[NMV Previous Month]` | Baseline reference. |
| **KPI Card 2** | Card | `[NMV MoM %]` | Callout with dynamic color (Green positive, Red negative). |
| **KPI Card 3** | Card | `[NMV 3-month Avg]` | Trailing trend benchmark. |
| **KPI Card 4** | Card | `[NMV YoY %]` | Year-over-year growth percentage. |
| **Monthly Momentum** | Combo Chart | **X-Axis:** `DimDate[year_month]`<br>**Columns:** `[Net Merchandise Value]`<br>**Line 1:** `[NMV 3-month Avg]`<br>**Line 2:** `[NMV MoM %]` (Secondary Y-Axis) | Demonstrates underlying growth smoothing out event spikes. |
| **Promotional Spikes** | Clustered Column Chart | **X-Axis:** `DimDate[holiday_name]` (or event flag: Ramadan, Eid, 11.11, Black Friday, Normal)<br>**Values:** `[Net Merchandise Value]` / `COUNTROWS(DimDate)` (NMV per Day) | Compares daily sales intensity during mega-campaigns vs baseline days. |
| **Day of Week Heatmap** | Matrix Visual | **Rows:** `DimDate[day_name]` (sorted by `day_of_week`)<br>**Columns:** `DimDate[quarter]`<br>**Values:** `[Net Merchandise Value]` | Conditional formatting: Green gradient based on GMV density. |
| **Post-Campaign Attrition** | Clustered Bar Chart | **Y-Axis:** Period type (Campaign days vs 14 days post-campaign vs Normal)<br>**X-Axis:** `[Cancellation Rate]`, `[Return Rate]` | Highlights operational hangover after shopping festivals. |

---

## Page 3: Product & Category Analysis

**Objective:** Merchandising performance, catalog profitability, promotional discount depth, and SKU drill-down.

### Visual Layout & Configuration
| Visual Name | Visual Type | Primary Fields & Measures | Formatting & Rules |
|:---|:---|:---|:---|
| **Category Matrix** | Matrix / Table | **Rows:** `DimProduct[category]`, `DimProduct[subcategory]`<br>**Values:** `[Net Merchandise Value]`, `[Net Revenue]`, `[Gross Margin]`, `[Gross Margin %]`, `[Discount % of Gross]`, `[Return Rate]` | Data bars on NMV; conditional background color on `[Gross Margin %]`. Drill down enabled. |
| **Discount Band Impact** | Clustered Column Chart | **X-Axis:** `FactSales[discount_band]` (sorted 0%, 1-10%, 11-20%, 21-30%, >30%)<br>**Values:** `[Units Sold]`, `[Net Merchandise Value]`<br>**Line:** `[Gross Margin %]` | Proves margin erosion across promotional discounting tiers. |
| **Top 20 Products** | Clustered Bar Chart | **Y-Axis:** `DimProduct[product_name]`<br>**X-Axis:** `[Net Merchandise Value]`<br>**Color saturation:** `[Gross Margin %]` | Filtered to Top 20 by NMV. Supports drill-through to *Product Detail*. |
| **Category Return Risk** | Scatter Plot | **X-Axis:** `[Net Merchandise Value]`<br>**Y-Axis:** `[Return Rate]`<br>**Size:** `[Refunds]`<br>**Legend:** `DimProduct[category]` | Identifies high-volume categories with toxic return rates (e.g. Fashion vs Groceries). |

---

## Page 4: Geographic Analysis

**Objective:** Spatial performance across Pakistani provinces, delivery destination tiers, and courier logistics SLA compliance.

### Visual Layout & Configuration
| Visual Name | Visual Type | Primary Fields & Measures | Formatting & Rules |
|:---|:---|:---|:---|
| **Provincial Overview** | Filled Map / Shape Map | **Location:** `DimLocation[province]`<br>**Color Saturation:** `[Net Merchandise Value]`<br>**Tooltips:** `[Orders]`, `[AOV]`, `[On-Time Rate]` | Visual distribution across Punjab, Sindh, KPK, Islamabad, Balochistan. |
| **Destination Tier Matrix** | Table Visual | **Rows:** `DimLocation[tier]` (*Metro, Tier-2, Tier-3*)<br>**Values:** `[Orders]`, `[Net Merchandise Value]`, `[Avg Shipping Days]`, `[On-Time Rate]`, `[Cancellation Rate]` | Demonstrates geographic logistics friction and SLA adherence. |
| **Top 10 Cities** | Horizontal Bar Chart | **Y-Axis:** `DimLocation[city_name]` (Top 10 by NMV)<br>**X-Axis:** `[Net Merchandise Value]`<br>**Data Label:** % share of national NMV | Tracks concentration in major metros (Karachi, Lahore, Islamabad, etc.). |
| **Bottom 10 Cities** | Table Visual | **Columns:** `DimLocation[city_name]`, `DimLocation[province]`, `[Orders]`, `[Net Merchandise Value]` | Bottom 10 cities by NMV to identify remote expansion frontiers. |

---

## Page 5: Customer Analysis & RFM Segments

**Objective:** Buyer retention, customer lifetime value, RFM segmentation, and cohort repurchase behavior.

### Visual Layout & Configuration
| Visual Name | Visual Type | Primary Fields & Measures | Formatting & Rules |
|:---|:---|:---|:---|
| **KPI Card 1** | Card | `[Active Customers]` | Unique active shoppers (`customer_key <> -1`). |
| **KPI Card 2** | Card | `[Repeat Customers]` | Customers with $\ge 2$ completed orders. |
| **KPI Card 3** | Card | `[Repeat Rate]` | Repurchase percentage (`Repeat / Active`). |
| **KPI Card 4** | Card | `[Customer LTV]` | Realized net spend per active customer. |
| **RFM Segment Matrix** | Treemap | **Category:** `DimCustomer[rfm_segment]`<br>**Values:** `[Net Revenue]`<br>**Color:** `[Active Customers]` | Shows share of Champions, Loyal, Potential Loyalist, At Risk, Hibernating. |
| **RFM Segment Profile** | Table Visual | **Rows:** `DimCustomer[rfm_segment]`<br>**Values:** `[Active Customers]`, `% of Customers`, `[Net Revenue]`, `% of Net Revenue`, `[Customer LTV]`, `[AOV]` | Validates the Pareto principle (e.g. Champions revenue concentration). |
| **Regional Customer Value** | Clustered Column Chart | **X-Axis:** `DimCustomer[home_region]`<br>**Values:** `[Customer LTV]`<br>**Line:** `[Repeat Rate]` | Evaluates retention and spend across customer geographic origins. |
| **Demographic Breakdown** | Donut Chart | **Legend:** `DimCustomer[age_band]`<br>**Values:** `[Net Merchandise Value]` | Visualizes age profile purchasing power. |

---

## Page 6: Seller Performance & Quality

**Objective:** Merchant marketplace compliance, seller tier contribution, quality score distribution, and penalty monitoring.

### Visual Layout & Configuration
| Visual Name | Visual Type | Primary Fields & Measures | Formatting & Rules |
|:---|:---|:---|:---|
| **Seller Tier Breakdown** | Donut Chart | **Legend:** `DimSeller[tier]` (*Gold, Silver, Bronze*)<br>**Values:** `[Net Merchandise Value]` | Highlights revenue dependence on top merchant tiers. |
| **Quality Band Distribution** | Clustered Column Chart | **X-Axis:** `DimSeller[seller_quality_band]` (*Excellent, Good, Fair, At risk*)<br>**Values:** `COUNTROWS(DimSeller)`<br>**Line:** `[Return Rate]` | Tracks distribution of seller operational scores. |
| **Merchant Scorecard** | Matrix / Table | **Rows:** `DimSeller[seller_name]`<br>**Columns/Values:** `DimSeller[tier]`, `DimSeller[quality_score]`, `[Orders]`, `[Net Merchandise Value]`, `[Cancellation Rate]`, `[Return Rate]`, `[On-Time Rate]` | Equipped with **Report Page Tooltip** (*Seller Card Tooltip*). |
| **High Return Offenders** | Table Visual | **Filter:** `[Return Rate] > 0.12` and `[Delivered Lines] >= 40`<br>**Rows:** `DimSeller[seller_name]`<br>**Values:** `[Delivered Lines]`, `[Returned Lines]`, `[Return Rate]`, `[Refunds]` | Flags problematic sellers generating disproportionate refund losses. |

---

## Page 7: Returns & Cancellations

**Objective:** Deep-dive into marketplace revenue leakage: pre-delivery cancellations, return causes, logistics impact, and payment method friction.

### Visual Layout & Configuration
| Visual Name | Visual Type | Primary Fields & Measures | Formatting & Rules |
|:---|:---|:---|:---|
| **KPI Card 1** | Card | `[Cancellation Rate]` | Marketplace order cancellation rate. |
| **KPI Card 2** | Card | `[Return Rate]` | Line return rate on delivered items. |
| **KPI Card 3** | Card | `[Refunds]` | Total monetary refunds granted. |
| **KPI Card 4** | Card | `Discount % of Gross` | Upfront promotional dilution. |
| **Return Reason Breakdown** | Donut / Bar Chart | **Y-Axis:** `FactSales[return_reason]`<br>**X-Axis:** `[Returned Lines]`<br>**Tooltip:** `[Refunds]` | Ranks primary customer return drivers (Defective, Wrong Item, Changed Mind). |
| **Payment Method Leakage** | Clustered Bar Chart | **Y-Axis:** `FactSales[payment_method]` (*COD, Credit Card, Mobile Wallet, Bank Transfer*)<br>**X-Axis:** `[Cancellation Rate]` and `[Return Rate]` | Highlights Cash-on-Delivery (COD) operational cancellation risk. |
| **Quarterly Leakage Trend** | Line Chart | **X-Axis:** `DimDate[quarter]`<br>**Lines:** `[Cancellation Rate]`, `[Return Rate]` | Tracks multi-quarter trend in fulfillment slippage. |
| **Revenue Leakage Waterfall**| Waterfall Chart | **Categories:** `Gross Demand` $\rightarrow$ `- Discounts` $\rightarrow$ `- Cancellations` $\rightarrow$ `- Refunds` $\rightarrow$ `= Net Revenue` | Visualizes the full gross-to-net bridge and % leakage. |

---

## Page 8: Profitability & Unit Economics

**Objective:** P&L decomposition, margin waterfall, COGS allocation, courier shipping drag, and contribution profitability.

### Visual Layout & Configuration
| Visual Name | Visual Type | Primary Fields & Measures | Formatting & Rules |
|:---|:---|:---|:---|
| **KPI Card 1** | Card | `[Gross Margin]` | PKR gross profit on kept goods. |
| **KPI Card 2** | Card | `[Gross Margin %]` | Gross margin percentage of Net Revenue. |
| **KPI Card 3** | Card | `[Courier Cost]` | Total 3PL delivery expense. |
| **KPI Card 4** | Card | `[Contribution Profit]` | Net retained margin after delivery fees. |
| **KPI Card 5** | Card | `[Contribution Margin %]` | Variable profitability yield. |
| **P&L Waterfall Chart** | Waterfall Chart | **Category Sequence:**<br>1. `[Net Merchandise Value]`<br>2. `- [Refunds]`<br>3. `= [Net Revenue]`<br>4. `- [COGS (kept goods)]`<br>5. `= [Gross Margin]`<br>6. `- [Courier Cost]`<br>7. `= [Contribution Profit]` | Executive financial bridge explaining marketplace unit economics. |
| **Category Profit Table** | Table Visual | **Rows:** `DimProduct[category]`<br>**Values:** `[Net Revenue]`, `[COGS (kept goods)]`, `[Gross Margin]`, `[Gross Margin %]`, `[Courier Cost]`, `[Contribution Profit]`, `[Contribution Margin %]` | Ranked by `[Contribution Profit]` descending. |
| **Monthly P&L Ratios** | Stacked / 100% Area Chart | **X-Axis:** `DimDate[year_month]`<br>**Values:** `[COGS (kept goods)]`, `[Courier Cost]`, `[Refunds]`, `[Contribution Profit]` | Shows percentage allocation of every 100 PKR across cost buckets over time. |

---

## Page 9: Drill-Through Page — Product Detail

* **Page Type:** Drill-through Target (`Drill-through fields:` `DimProduct[product_id]`, `DimProduct[product_name]`).
* **Header:** Back button $\leftarrow$ | Product Name, Brand, Category, SKU ID.
* **Visuals:**
  1. **SKU Vital Cards:** List Price, Cost Price, Kept Units Sold, Gross Margin %.
  2. **Price History & Units Sold Line Chart:** `DimDate[year_month]` vs `[Units Sold]` and `AVERAGE(FactSales[unit_price])`.
  3. **Return Rate by Reason:** Bar chart of returns by reason code for this specific product.
  4. **Active Sellers List:** Table of merchants listing this SKU with their respective seller quality score and cancellation rate.

---

## Page 10: Tooltip Page — Seller Card Tooltip

* **Page Type:** Tooltip (`Page Information > Tooltip: ON`, Size: 320px $\times$ 240px).
* **Target Field:** `DimSeller[seller_name]` / `DimSeller[seller_id]`.
* **Visuals:**
  1. **Merchant Header:** Seller Name, Tier Badge (`Gold/Silver/Bronze`), Location.
  2. **Quality Rating Gauge:** Seller Quality Score (0–100) with color threshold (Red < 60, Green > 80).
  3. **KPI Mini-Cards:**
     - `[Orders]`
     - `[Cancellation Rate]`
     - `[Return Rate]`
     - `[On-Time Rate]`
