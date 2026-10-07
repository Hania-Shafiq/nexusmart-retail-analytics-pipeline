# NexusMart Power BI Semantic Model Specification

**Author:** NexusMart Data Engineering & BI Team  
**Architecture:** Pure Kimball Star Schema centered on `dw.fact_sales`  
**Compliance:** Strict adherence to [AGENT_RULES.md](file:///c:/Users/PMLS/Desktop/nexusmart-retail-analytics-pipeline/AGENT_RULES.md) (Rule 10: *Dimensional Schema Constraints*, Rule 9: *Standardized Metric Definitions*).

---

## 1. Model Overview & Import List

The Power BI dataset uses a clean **Star Schema** with exactly **ONE** central transaction fact table, **FIVE** conformed dimension tables, and **ONE** disconnected calculated table for centralized DAX measure management.

### Imported Tables
| Table Name in Power BI | Warehouse Schema & Table | Grain | Estimated Rows | Purpose & Business Scope |
|:---|:---|:---|---:|:---|
| `FactSales` | `dw.fact_sales` | 1 row per order line item (`order_item_id`) | ~314,920 | Core sales transactions, item economics, delivery flags, returns, allocated fees. |
| `DimDate` | `dw.dim_date` | 1 row per calendar day | 732 | Conformed calendar (2024-01-01 to 2025-12-31), Pakistani gazetted holidays, Ramadan, Eid, shopping events. |
| `DimCustomer` | `dw.dim_customer` | 1 row per master customer profile | 42,445 | Deduplicated customer golden records, demographics, home location, RFM segment, lifetime value. |
| `DimProduct` | `dw.dim_product` | 1 row per SKU | 3,201 | Master catalog SKUs, categories, brands, list prices, wholesale acquisition cost. |
| `DimSeller` | `dw.dim_seller` | 1 row per merchant | 421 | Marketplace merchant partners, tiers, locations, seller quality score and bands. |
| `DimLocation` | `dw.dim_location` | 1 row per ship-to city | 651 | Destination cities, provinces, regions, and courier delivery SLA population tiers (`Metro`, `Tier-2`, `Tier-3`). |
| `_Measures` | *DAX Disconnected Table* | Calculated measure container | 0 rows | Empty container table created in Power BI (`_Measures = #table({}, {})`) holding organized DAX measures. |

> [!IMPORTANT]
> **No Dimension-to-Dimension Relationships:** No snowflake joins exist between `DimCustomer`, `DimSeller`, or `DimLocation`. All geographic rollups (`city`, `province`, `region`, `tier`) are denormalized into their respective dimensions.

---

## 2. Relationships & Cardinality Matrix

All relationships in the semantic model are **1-to-Many** ($1 \rightarrow *$) from the dimension table to the central fact table, configured with **Single** cross-filter direction (`Dimension filters FactSales`).

```mermaid
erDiagram
    DimDate ||--o{ FactSales : "date_key (Active)"
    DimDate ||--o{ FactSales : "return_date_key (Inactive)"
    DimDate ||--o{ FactSales : "delivered_date_key (Inactive)"
    DimCustomer ||--o{ FactSales : "customer_key (Active)"
    DimProduct ||--o{ FactSales : "product_key (Active)"
    DimSeller ||--o{ FactSales : "seller_key (Active)"
    DimLocation ||--o{ FactSales : "location_key (Active)"
```

### Detailed Relationship Table
| From Table (Dimension) | From Column (PK) | To Table (Fact) | To Column (FK) | Cardinality | Cross-Filter Direction | Active Status | Usage / DAX Activation Pattern |
|:---|:---|:---|:---|:---:|:---:|:---:|:---|
| `DimDate` | `date_key` | `FactSales` | `date_key` | $1 \rightarrow *$ | Single | **ACTIVE** | Default calendar slicing on order placement date. |
| `DimDate` | `date_key` | `FactSales` | `return_date_key` | $1 \rightarrow *$ | Single | **INACTIVE** | Activated via `USERELATIONSHIP(DimDate[date_key], FactSales[return_date_key])` for return cohort tracking. |
| `DimDate` | `date_key` | `FactSales` | `delivered_date_key` | $1 \rightarrow *$ | Single | **INACTIVE** | Activated via `USERELATIONSHIP(DimDate[date_key], FactSales[delivered_date_key])` for delivery cohort tracking. |
| `DimCustomer` | `customer_key` | `FactSales` | `customer_key` | $1 \rightarrow *$ | Single | **ACTIVE** | Customer cohort, demographic, and RFM filtering. |
| `DimProduct` | `product_key` | `FactSales` | `product_key` | $1 \rightarrow *$ | Single | **ACTIVE** | Category, brand, and catalog SKU analysis. |
| `DimSeller` | `seller_key` | `FactSales` | `seller_key` | $1 \rightarrow *$ | Single | **ACTIVE** | Merchant performance, tier, and quality score filtering. |
| `DimLocation` | `location_key` | `FactSales` | `location_key` | $1 \rightarrow *$ | Single | **ACTIVE** | Ship-to destination geography, province, and tier SLA slicing. |

---

## 3. Date Table Marking & Sort-By-Column Configurations

### Mark as Date Table
* **Table:** `DimDate`
* **Date Column:** `DimDate[full_date]` (DataType: `Date`, unique contiguous dates from `2024-01-01` to `2025-12-31`).
* **Unknown Member Handling:** Surrogate key `-1` is assigned dummy date `1900-01-01`.

### Sort-By-Column Fixes
To prevent alphabetical sorting bugs in Power BI visuals (e.g., *April, August, December*):
| Target Display Column | Table | Sort-By Column | Rationale |
|:---|:---|:---|:---|
| `month_name` | `DimDate` | `month` (1–12) | Ensures chronological January–December sequence. |
| `day_name` | `DimDate` | `day_of_month` / `day_of_week` | Chronological day ordering. |
| `year_month` | `DimDate` | `date_key` / `month_start_date` | Chronological year-month ordering (`2024-01` to `2025-12`). |
| `discount_band` | `FactSales` | `discount_band_sort` (Calculated: `0%=1, 1-10%=2, 11-20%=3, 21-30%=4, >30%=5`) | Orders discount brackets logically by ascending promotional depth. |
| `seller_quality_band` | `DimSeller` | `seller_band_sort` (Calculated: `Excellent=1, Good=2, Fair=3, At risk=4, Insufficient data=5`) | Orders merchant quality tiers from best to worst. |
| `age_band` | `DimCustomer` | `age_band_sort` (`<18=1, 18-24=2, 25-34=3, 35-49=4, 50+=5, Unknown=6`) | Orders demographic brackets progressively. |

---

## 4. Column Visibility, Data Types & Governance

To enforce single-source-of-truth reporting and prevent report builders from mistakenly aggregating additive raw columns without applying business logic (e.g. summing `net_amount` without filtering out cancelled orders):

### 1. Hidden Columns in FactSales
* **Surrogate Foreign Keys:** `sales_key`, `date_key`, `return_date_key`, `delivered_date_key`, `customer_key`, `product_key`, `seller_key`, `location_key` $\rightarrow$ **Hidden in Report View**.
* **Base Metric Columns:** `gross_amount`, `discount_amount`, `net_amount`, `cost_amount`, `returned_amount`, `shipping_fee_alloc` $\rightarrow$ **Hidden in Report View** (accessible solely via vetted DAX measures).
* **Visible Attributes in FactSales:** `order_id`, `order_item_id`, `order_status`, `payment_method`, `channel`, `is_cancelled`, `is_delivered`, `is_returned`, `is_on_time`, `discount_band`.

### 2. Hidden Columns in Dimension Tables
* All primary surrogate keys (`customer_key`, `product_key`, `seller_key`, `location_key`) $\rightarrow$ **Hidden in Report View**.
* Natural business identifiers (`customer_id`, `product_id`, `seller_id`, `city_id`) remain **Visible** for drill-through search and card tooltips.
