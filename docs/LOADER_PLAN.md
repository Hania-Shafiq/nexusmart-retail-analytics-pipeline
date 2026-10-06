# NexusMart Data Warehouse Loader Plan (Phase 4)

## 1. Loader Implementation Status Table

| Pipeline Component | Status | Evidence (Code / DDL / File Path) |
|---|:---:|---|
| **Warehouse Schemas & DDL** | `DONE` | [`sql/00_schemas.sql`](file:///c:/Users/HP/OneDrive/Desktop/nexusmart-retail-analytics-pipeline/sql/00_schemas.sql) defines `staging`, `reject`, `dw`, and `audit` schemas.<br>[`sql/01_staging.sql`](file:///c:/Users/HP/OneDrive/Desktop/nexusmart-retail-analytics-pipeline/sql/01_staging.sql) defines all 9 staging tables.<br>[`sql/02_dimensions.sql`](file:///c:/Users/HP/OneDrive/Desktop/nexusmart-retail-analytics-pipeline/sql/02_dimensions.sql) defines 5 dimensions with `-1` seed rows.<br>[`sql/03_fact_sales.sql`](file:///c:/Users/HP/OneDrive/Desktop/nexusmart-retail-analytics-pipeline/sql/03_fact_sales.sql) defines `dw.fact_sales` and indexes. |
| **Cleaned Datasets (In OUTPUT_DIR)** | `PARTIAL` | `clean_orders.csv` (159,415 rows), `clean_order_items.csv` (313,671 rows), `clean_payments.csv` (163,992 rows), `clean_shipping.csv` (151,228 rows), `clean_returns.csv` (15,838 rows), `golden_customers.csv` (42,444 rows), `clean_products.csv` (3,200 rows), `customer_id_mapping.csv` (45,000 rows), `product_id_mapping.csv` (3,200 rows) exist in `data/output/`.<br>`clean_locations.csv` and `clean_sellers.csv` are **MISSING** from `data/output/`. |
| **Staging Loader Module** | `MISSING` | No staging loader script or Python module in `include/nexusmart/` or `scripts/`. Tables in `staging` schema are currently empty. |
| **Dimension Loaders (DimDate, DimCustomer, DimProduct, DimSeller, DimLocation)** | `MISSING` | DDL and seed `-1` rows exist in [`sql/02_dimensions.sql`](file:///c:/Users/HP/OneDrive/Desktop/nexusmart-retail-analytics-pipeline/sql/02_dimensions.sql), but no Python/SQL loader pipeline exists to populate dimension rows from staging / cleaned files. |
| **Fact Loader (`FactSales`)** | `MISSING` | DDL exists in [`sql/03_fact_sales.sql`](file:///c:/Users/HP/OneDrive/Desktop/nexusmart-retail-analytics-pipeline/sql/03_fact_sales.sql), but no ETL module exists to perform multi-way joins, surrogate key lookups, fee allocations, and upserts. |
| **Warehouse Data Quality Checks** | `PARTIAL` | Quarantine table DDL exists in [`sql/04_reject_tables.sql`](file:///c:/Users/HP/OneDrive/Desktop/nexusmart-retail-analytics-pipeline/sql/04_reject_tables.sql) and cleaning scripts write local reject CSVs. However, automated SQL DQ assertions against warehouse tables (`dw.fact_sales` referential checks, fee reconciliation, net value bounds) are not yet implemented. |
| **Airflow DAG Orchestration** | `MISSING` | [`dags/hello.py`](file:///c:/Users/HP/OneDrive/Desktop/nexusmart-retail-analytics-pipeline/dags/hello.py) is a placeholder dummy DAG. No DAG exists in `dags/` orchestrating staging -> dimensions -> fact -> DQ audit. |
| **End-to-End Loader CLI Run Script** | `MISSING` | [`scripts/run_pipeline_check.py`](file:///c:/Users/HP/OneDrive/Desktop/nexusmart-retail-analytics-pipeline/scripts/run_pipeline_check.py) verifies data cleaning in Python memory, but no standalone script exists to execute end-to-end database loading (`scripts/run_loader.py`). |

---

## 2. Staging Area Specification

Staging tables mirror entity schemas prior to dimension surrogate key mapping. They reside in schema `staging` and are loaded via idempotent upsert on their primary natural keys.

### 2.1 Staging Tables Matrix

| Staging Table | Source Cleaned File | Row Count (Actual) | Natural Key (Upsert Target) | Column Alignment & DDL Mismatches |
|---|---|:---:|---|---|
| `staging.stg_locations` | `data/output/clean_locations.csv` *(or raw `locations.csv` via cleaner)* | 650 (expected) | `city_id` | **Missing clean file on disk**: Needs to be exported to `data/output/clean_locations.csv`. Clean schema matches DDL: `city_id`, `city`, `province`, `region`, `population_tier`, `latitude`, `longitude`. |
| `staging.stg_sellers` | `data/output/clean_sellers.csv` *(or raw `sellers.csv` via cleaner)* | 420 (expected) | `seller_id` | **Missing clean file on disk**: Needs to be exported to `data/output/clean_sellers.csv`. `clean_sellers.py` generates `rating_band` which is not in `stg_sellers` DDL (but used directly by `dw.dim_seller`). DDL columns: `seller_id`, `seller_name`, `seller_tier`, `join_date`, `rating`, `city_id`. |
| `staging.stg_customers` | `data/output/golden_customers.csv` | 42,444 | `customer_id` | **Column Mismatch**: `golden_customers.csv` has enriched attributes (`age_band`, `home_city`, `home_province`, `home_region`, `rfm_segment`) that bypass raw staging directly into `dw.dim_customer`. In addition, `phone` in CSV is formatted as integer without leading 0; loader must format as string `'0' + str(phone)` to match 11-digit convention. `stg_customers` DDL expects: `customer_id`, `full_name`, `email`, `phone`, `gender`, `birth_year`, `registration_date`, `city_id`. |
| `staging.stg_products` | `data/output/clean_products.csv` | 3,200 | `product_id` | **Extra Columns in CSV**: `clean_products.csv` contains `master_product_id`, `seller_id`, and imputation flags (`is_negative_margin_product`, etc.). `stg_products` DDL requires: `product_id`, `product_name`, `category`, `sub_category`, `brand`, `list_price`, `cost_price`, `weight_kg`. `master_product_id` is loaded directly into `dw.dim_product`. |
| `staging.stg_orders` | `data/output/clean_orders.csv` | 159,415 | `order_id` | **Extra Columns in CSV**: CSV has `is_split_payment`, `is_orphan_customer`, and `order_total_repaired`. Staging loader maps the core 10 columns: `order_id`, `customer_id`, `order_date`, `order_status`, `order_total`, `payment_method`, `channel`, `discount_code`, `discount_pct`, `ship_city_id`. |
| `staging.stg_order_items` | `data/output/clean_order_items.csv` | 313,671 | `order_item_id` | **Extra Columns in CSV**: CSV contains `gross_amount`, `net_amount`, `is_bulk_quantity`, `is_orphan_product`, `price_imputed`, `discount_capped`. `stg_order_items` DDL takes the core attributes: `order_item_id`, `order_id`, `product_id`, `seller_id`, `quantity`, `unit_price`, `discount_amount`. |
| `staging.stg_payments` | `data/output/clean_payments.csv` | 163,992 | `payment_id` | **Exact Column Match**: `payment_id`, `order_id`, `payment_date`, `payment_method`, `payment_status`, `amount` match `stg_payments` DDL 1:1. |
| `staging.stg_shipping` | `data/output/clean_shipping.csv` | 151,228 | `shipping_id` | **Column Aliasing**: CSV has both `shipment_id` and `shipping_id` plus derived audit flags (`shipping_days`, `is_on_time`, repair flags). Primary key in DDL is `shipping_id`. Loader selects: `shipping_id`, `order_id`, `courier`, `shipped_date`, `delivered_date`, `delivery_status`, `shipping_fee`. |
| `staging.stg_returns` | `data/output/clean_returns.csv` | 15,838 | `return_id` | **Extra Columns in CSV**: CSV contains `is_valid_return`, `returned_amount_capped`, `days_to_return`. Loader maps core DDL columns: `return_id`, `order_id`, `order_item_id`, `return_date`, `return_reason`, `return_status`, `refund_amount`. |
| *Auxiliary: Customer Mapping* | `data/output/customer_id_mapping.csv` | 45,000 | `customer_id_raw` | Used during staging and fact ingestion to resolve `customer_id_raw -> golden_customer_id`. |
| *Auxiliary: Product Mapping* | `data/output/product_id_mapping.csv` | 3,200 | `product_id_raw` | Used during product dimension and fact ingestion to resolve `product_id_raw -> master_product_id`. |

### 2.2 Staging Load Pattern (COPY & Upsert via Temporary Tables)
To maximize throughput for large tables (such as `clean_orders.csv` ~160k rows and `clean_order_items.csv` ~314k rows):
1. Create a `TEMPORARY TABLE temp_stg_* (LIKE staging.stg_* INCLUDING DEFAULTS) ON COMMIT DROP;`
2. Fast-load data from CSV or in-memory batch into `temp_stg_*` via PostgreSQL binary/text `COPY` (`execute_values` or `copy_expert`).
3. Execute SQL UPSERT into persistent staging table:
   ```sql
   INSERT INTO staging.stg_orders (
       order_id, customer_id, order_date, order_status, order_total,
       payment_method, channel, discount_code, discount_pct, ship_city_id,
       _loaded_at, _source_file
   )
   SELECT
       order_id, customer_id, order_date, order_status, order_total,
       payment_method, channel, discount_code, discount_pct, ship_city_id,
       CURRENT_TIMESTAMP, 'clean_orders.csv'
   FROM temp_stg_orders
   ON CONFLICT (order_id) DO UPDATE SET
       customer_id    = EXCLUDED.customer_id,
       order_date     = EXCLUDED.order_date,
       order_status   = EXCLUDED.order_status,
       order_total    = EXCLUDED.order_total,
       payment_method = EXCLUDED.payment_method,
       channel        = EXCLUDED.channel,
       discount_code  = EXCLUDED.discount_code,
       discount_pct   = EXCLUDED.discount_pct,
       ship_city_id   = EXCLUDED.ship_city_id,
       _loaded_at     = CURRENT_TIMESTAMP;
   ```

---

## 3. Dimensional Loaders Specification

NexusMart adheres strictly to a pure star schema with 5 conformed dimensions in schema `dw`. All dimensions use **SCD Type 1** (in-place updates on natural key conflict) and **must preserve their `-1` Unknown Member row**.

### 3.1 Preservation of `-1` Unknown Member Rows
In [`sql/02_dimensions.sql`](file:///c:/Users/HP/OneDrive/Desktop/nexusmart-retail-analytics-pipeline/sql/02_dimensions.sql), each dimension table seeds an Unknown row with primary key `-1`:
- `dim_date`: `date_key = -1`, `full_date = '1900-01-01'`
- `dim_customer`: `customer_key = -1`, `customer_id = 'UNKNOWN'`
- `dim_product`: `product_key = -1`, `product_id = 'UNKNOWN'`
- `dim_seller`: `seller_key = -1`, `seller_id = 'UNKNOWN'`
- `dim_location`: `location_key = -1`, `city_id = 'UNKNOWN'`

**Rule for Loaders**:
1. Before loading source entities, execute the seed DDL or verify `-1` exists using `INSERT ... ON CONFLICT (...) DO NOTHING`.
2. Upsert statements must include the guard clause: `WHERE <dim_table>.<surrogate_key> != -1` to guarantee the Unknown row is never modified, overwritten, or reassigned.

### 3.2 Dimension-by-Dimension Mapping & Logic

#### A. `dw.dim_date`
* **Source**: Programmatic calendar generator (no CSV dependency). Generated for every day from `2024-01-01` to `2025-12-31` (731 days + 1 Unknown row).
* **Natural Key**: `full_date` (DATE UNIQUE).
* **Surrogate Key**: `date_key` (INTEGER, formatted as `YYYYMMDD`, e.g. `20240315`).
* **Attributes**:
  * `year`, `quarter`, `month`, `month_name`, `year_month`, `week`, `day_of_month`, `day_name`.
  * `is_weekend`: `EXTRACT(ISODOW FROM full_date) IN (6, 7)`.
  * `is_holiday`, `holiday_name`: Pakistani gazetted holidays (Pakistan Day Mar 23, Labour Day May 1, Independence Day Aug 14, Iqbal Day Nov 9, Quaid Day Dec 25, Eid days).
  * `is_ramadan`: Flagged for Ramadan calendar windows (2024: ~Mar 11 – Apr 9; 2025: ~Mar 1 – Mar 30).
  * `is_pre_eid_week`: 7 days prior to Eid-ul-Fitr and Eid-ul-Adha.
  * `shopping_event`: `'11.11'` (Nov 11), `'12.12'` (Dec 12), `'Blessed Friday'` (last Friday of November), else `'None'`.
* **SCD Type 1**: `ON CONFLICT (full_date) DO UPDATE SET ... WHERE dw.dim_date.date_key != -1`.

#### B. `dw.dim_location`
* **Source**: `staging.stg_locations` (from `clean_locations.csv`).
* **Natural Key**: `city_id` (VARCHAR(64) UNIQUE).
* **Surrogate Key**: `location_key` (INTEGER GENERATED BY DEFAULT AS IDENTITY).
* **Attribute Mapping**:
  * `city_id` $\leftarrow$ `stg_locations.city_id`
  * `city` $\leftarrow$ `stg_locations.city`
  * `province` $\leftarrow$ `stg_locations.province`
  * `region` $\leftarrow$ `stg_locations.region`
  * `tier` $\leftarrow$ `stg_locations.population_tier` (Metro, Tier-2, Tier-3)
  * `latitude`, `longitude` $\leftarrow$ `stg_locations.latitude`, `stg_locations.longitude`
* **SCD Type 1**:
  ```sql
  INSERT INTO dw.dim_location (city_id, city, province, region, tier, latitude, longitude)
  SELECT city_id, city, province, region, population_tier, latitude, longitude
  FROM staging.stg_locations
  ON CONFLICT (city_id) DO UPDATE SET
      city = EXCLUDED.city,
      province = EXCLUDED.province,
      region = EXCLUDED.region,
      tier = EXCLUDED.tier,
      latitude = EXCLUDED.latitude,
      longitude = EXCLUDED.longitude
  WHERE dw.dim_location.location_key != -1;
  ```

#### C. `dw.dim_seller`
* **Source**: `staging.stg_sellers` joined with `staging.stg_locations` (to denormalize location text attributes, avoiding snowflake schema).
* **Natural Key**: `seller_id` (VARCHAR(64) UNIQUE).
* **Surrogate Key**: `seller_key` (INTEGER GENERATED BY DEFAULT AS IDENTITY).
* **Attribute Mapping**:
  * `seller_id` $\leftarrow$ `s.seller_id`
  * `seller_name` $\leftarrow$ `s.seller_name`
  * `seller_tier` $\leftarrow$ `s.seller_tier`
  * `join_date` $\leftarrow$ `s.join_date`
  * `rating` $\leftarrow$ `s.rating`
  * `rating_band` $\leftarrow$ `CASE WHEN s.rating >= 4.5 THEN 'Top Rated' WHEN s.rating >= 4.0 THEN 'Good' WHEN s.rating IS NOT NULL THEN 'Average' ELSE 'Unrated' END`
  * `seller_city` $\leftarrow$ `COALESCE(l.city, 'Unknown')`
  * `seller_province` $\leftarrow$ `COALESCE(l.province, 'Unknown')`
  * `seller_region` $\leftarrow$ `COALESCE(l.region, 'Unknown')`
* **SCD Type 1**:
  ```sql
  INSERT INTO dw.dim_seller (seller_id, seller_name, seller_tier, join_date, rating, rating_band, seller_city, seller_province, seller_region)
  SELECT
      s.seller_id, s.seller_name, s.seller_tier, s.join_date, s.rating,
      CASE WHEN s.rating >= 4.5 THEN 'Top Rated' WHEN s.rating >= 4.0 THEN 'Good' WHEN s.rating IS NOT NULL THEN 'Average' ELSE 'Unrated' END,
      COALESCE(l.city, 'Unknown'), COALESCE(l.province, 'Unknown'), COALESCE(l.region, 'Unknown')
  FROM staging.stg_sellers s
  LEFT JOIN staging.stg_locations l ON s.city_id = l.city_id
  ON CONFLICT (seller_id) DO UPDATE SET
      seller_name = EXCLUDED.seller_name,
      seller_tier = EXCLUDED.seller_tier,
      join_date = EXCLUDED.join_date,
      rating = EXCLUDED.rating,
      rating_band = EXCLUDED.rating_band,
      seller_city = EXCLUDED.seller_city,
      seller_province = EXCLUDED.seller_province,
      seller_region = EXCLUDED.seller_region
  WHERE dw.dim_seller.seller_key != -1;
  ```

#### D. `dw.dim_customer`
* **Source**: `data/output/golden_customers.csv` (or staging joined with location denormalization).
* **Natural Key**: `customer_id` (VARCHAR(64) UNIQUE, representing Golden Customer ID).
* **Surrogate Key**: `customer_key` (INTEGER GENERATED BY DEFAULT AS IDENTITY).
* **Attribute Mapping**:
  * `customer_id` $\leftarrow$ `golden_customers.customer_id`
  * `full_name` $\leftarrow$ `golden_customers.full_name`
  * `email` $\leftarrow$ `golden_customers.email`
  * `phone` $\leftarrow$ Standardized string with leading zero (e.g. `'0' + phone.astype(str)`)
  * `gender` $\leftarrow$ `golden_customers.gender`
  * `age_band` $\leftarrow$ `golden_customers.age_band`
  * `registration_date` $\leftarrow$ `golden_customers.registration_date`
  * `home_city` $\leftarrow$ `golden_customers.home_city` (or from `stg_locations.city`)
  * `home_province` $\leftarrow$ `golden_customers.home_province`
  * `home_region` $\leftarrow$ `golden_customers.home_region`
  * `rfm_segment` $\leftarrow$ `COALESCE(golden_customers.rfm_segment, 'New')`
* **SCD Type 1**:
  ```sql
  INSERT INTO dw.dim_customer (customer_id, full_name, email, phone, gender, age_band, registration_date, home_city, home_province, home_region, rfm_segment)
  SELECT customer_id, full_name, email, phone, gender, age_band, registration_date, home_city, home_province, home_region, rfm_segment
  FROM staging_golden_customers
  ON CONFLICT (customer_id) DO UPDATE SET
      full_name = EXCLUDED.full_name,
      email = EXCLUDED.email,
      phone = EXCLUDED.phone,
      gender = EXCLUDED.gender,
      age_band = EXCLUDED.age_band,
      registration_date = EXCLUDED.registration_date,
      home_city = EXCLUDED.home_city,
      home_province = EXCLUDED.home_province,
      home_region = EXCLUDED.home_region,
      rfm_segment = EXCLUDED.rfm_segment
  WHERE dw.dim_customer.customer_key != -1;
  ```

#### E. `dw.dim_product`
* **Source**: `data/output/clean_products.csv` (3,200 unique `product_id`s mapped to their `master_product_id`).
* **Natural Key**: `product_id` (VARCHAR(64) UNIQUE).
* **Surrogate Key**: `product_key` (INTEGER GENERATED BY DEFAULT AS IDENTITY).
* **Attribute Mapping**:
  * `product_id` $\leftarrow$ `clean_products.product_id`
  * `master_product_id` $\leftarrow$ `clean_products.master_product_id`
  * `product_name` $\leftarrow$ `clean_products.product_name`
  * `category` $\leftarrow$ `clean_products.category`
  * `sub_category` $\leftarrow$ `clean_products.sub_category`
  * `brand` $\leftarrow$ `clean_products.brand`
  * `list_price` $\leftarrow$ `clean_products.list_price`
  * `cost_price` $\leftarrow$ `clean_products.cost_price`
  * `weight_kg` $\leftarrow$ `clean_products.weight_kg`
* **SCD Type 1**:
  ```sql
  INSERT INTO dw.dim_product (product_id, master_product_id, product_name, category, sub_category, brand, list_price, cost_price, weight_kg)
  SELECT product_id, master_product_id, product_name, category, sub_category, brand, list_price, cost_price, weight_kg
  FROM staging_clean_products
  ON CONFLICT (product_id) DO UPDATE SET
      master_product_id = EXCLUDED.master_product_id,
      product_name = EXCLUDED.product_name,
      category = EXCLUDED.category,
      sub_category = EXCLUDED.sub_category,
      brand = EXCLUDED.brand,
      list_price = EXCLUDED.list_price,
      cost_price = EXCLUDED.cost_price,
      weight_kg = EXCLUDED.weight_kg
  WHERE dw.dim_product.product_key != -1;
  ```

---

## 4. FactSales Specification

The grain of `FactSales` is strictly **one row per purchased order line item** (`order_item_id`). It links directly to all 5 dimensions with referential integrity.

### 4.1 FactSales Column-by-Column Mapping Table

| Target Column | Target Data Type | Source Table & Column | Calculation / Formula | Rule When Missing / Orphan |
|---|---|---|---|---|
| `sales_key` | `BIGINT GENERATED PK` | Database | Auto-generated identity sequence | N/A |
| `order_item_id` | `VARCHAR(64) UNIQUE` | `stg_order_items.order_item_id` | Natural business line key | Mandatory; quarantined if missing |
| `order_id` | `VARCHAR(64)` | `stg_order_items.order_id` | Degenerate order identifier | Mandatory parent order |
| **`date_key`** | `INTEGER` | `stg_orders.order_date` | `TO_CHAR(order_date, 'YYYYMMDD')::INTEGER` | Defaults to `-1` if unresolvable |
| **`customer_key`** | `INTEGER` | `stg_orders.customer_id` $\rightarrow$ `dim_customer` | Lookup via golden customer mapping | Defaults to `-1` (Unknown Customer) |
| **`product_key`** | `INTEGER` | `stg_order_items.product_id` $\rightarrow$ `dim_product` | Lookup on `product_id` | Defaults to `-1` (Unknown Product) |
| **`seller_key`** | `INTEGER` | `stg_order_items.seller_id` $\rightarrow$ `dim_seller` | Lookup on `seller_id` | Defaults to `-1` (Unknown Seller) |
| **`location_key`** | `INTEGER` | `stg_orders.ship_city_id` $\rightarrow$ `dim_location` | Lookup on `city_id` | Defaults to `-1` (Unknown Location) |
| **`return_date_key`** | `INTEGER` | Latest valid return `return_date` | `TO_CHAR(return_date, 'YYYYMMDD')::INTEGER` | Defaults to `-1` if no valid return |
| **`delivered_date_key`** | `INTEGER` | `stg_shipping.delivered_date` | `TO_CHAR(delivered_date, 'YYYYMMDD')::INTEGER` | `NULL` if not delivered |
| `quantity` | `INTEGER` | `stg_order_items.quantity` | Cleaned purchase quantity | Must be $> 0$ (CHECK constraint) |
| `unit_price` | `NUMERIC(14,2)` | `stg_order_items.unit_price` | Cleaned selling price per unit in PKR | Fallback to product list price |
| `gross_amount` | `NUMERIC(14,2)` | Computed | `quantity * unit_price` | Non-negative |
| `discount_amount` | `NUMERIC(14,2)` | `stg_order_items.discount_amount` | Cleaned discount amount | Defaults to `0.00` |
| `net_amount` | `NUMERIC(14,2)` | Computed | `gross_amount - discount_amount` | Non-negative |
| `cost_amount` | `NUMERIC(14,2)` | Computed | `quantity * COALESCE(dim_product.cost_price, 0.00)` | Defaults to `0.00` if product missing |
| `shipping_fee_alloc` | `NUMERIC(14,2)` | Computed | Proportional share of order shipping fee based on line gross | Defaults to `0.00` if no shipment |
| `return_count` | `INTEGER` | Aggregated from `stg_returns` | Count of valid, approved returns for this line | `0` if not returned |
| `returned_amount` | `NUMERIC(14,2)` | Aggregated from `stg_returns` | $\min(\sum \text{refund\_amount}, \text{net\_amount})$ | `0.00` if not returned |
| `returned_amount_capped`| `BOOLEAN` | Aggregated from `stg_returns` | `TRUE` if raw refund exceeded line net value | `FALSE` if not returned |
| `is_returned` | `BOOLEAN` | Aggregated from `stg_returns` | `TRUE` if valid return exists AND `order_status != 'Cancelled'` | `FALSE` |
| `return_reason` | `VARCHAR(64)` | Latest valid return | Reason code from return with latest `return_date` | `NULL` if not returned |
| `return_status` | `VARCHAR(32)` | Latest valid return | Canonical status from return with latest `return_date` | `NULL` if not returned |
| `days_to_return` | `INTEGER` | Computed | `return_date - order_date` | `NULL` if not returned |
| `is_delivered` | `BOOLEAN` | `stg_shipping.delivery_status` | `delivery_status = 'Delivered'` | `FALSE` |
| `is_cancelled` | `BOOLEAN` | `stg_orders.order_status` | `order_status = 'Cancelled'` | `FALSE` |
| `is_in_transit` | `BOOLEAN` | `stg_shipping.delivery_status` | `delivery_status = 'In Transit'` | `FALSE` |
| `is_on_time` | `BOOLEAN` | Computed | `shipping_days <= SLA` for destination tier | `NULL` if undelivered or missing dates |
| `shipping_days` | `INTEGER` | `stg_shipping` | `delivered_date - shipped_date` | `NULL` if missing delivery date |
| `discount_pct` | `INTEGER` | `stg_orders.discount_pct` | Discount percentage parsed from promo code | Defaults to `0` |
| `discount_band` | `VARCHAR(16)` | Computed | Categorical bracket: `'0%'`, `'1-10%'`, `'11-20%'`, `'21-30%'`, `'>30%'` | Defaults to `'0%'` |
| `order_status` | `VARCHAR(32)` | `stg_orders.order_status` | Canonical order status | Fallback `'In Transit'` |
| `payment_method` | `VARCHAR(32)` | `stg_orders.payment_method` | Primary payment method | Fallback `'COD'` |
| `channel` | `VARCHAR(32)` | `stg_orders.channel` | Canonical sales channel | Fallback `'Web'` |
| `_loaded_at` | `TIMESTAMPTZ` | Ingestion system | `CURRENT_TIMESTAMP` | N/A |

---

### 4.2 Exact Join Path & CTE Architecture

To build `FactSales` with 100% referential integrity and zero Cartesian blowup:

```
### 4.2 Exact Join Path & CTE Pre-Aggregation Architecture (Preventing Row Duplication)

> [!CAUTION]
> **Cardinality Invariant**: `FactSales` grain is strictly 1 row per `order_item_id` (exactly 313,671 rows).
> Direct 1-to-many joins to `stg_payments`, `stg_shipping`, or `stg_returns` would create a **Cartesian explosion and duplicate rows** (`rows duplicate hongi`).
> Therefore, **payments, shipping, and returns MUST be pre-aggregated to exactly 1 row per order / 1 row per item BEFORE joining into FactSales**:
> 1. **Payments**: Pre-aggregated to **1 row per `order_id`** (`aggregated_payments` CTE) to extract primary payment method and split payment flag.
> 2. **Shipping**: Deduplicated/aggregated to **1 row per `order_id`** (`deduped_shipping` CTE) to guarantee exactly one shipment fee per order.
> 3. **Returns**: Filtered to valid returns (`return_status IN ('Refunded', 'Approved')`) and pre-aggregated to **1 row per `order_item_id`** (`aggregated_valid_returns` CTE).

```
[stg_order_items] (Base Grain: exactly 313,671 rows)
       │
       ├─ INNER JOIN [stg_orders] ON order_id
       │
       ├─ LEFT JOIN [aggregated_payments] ON order_id (Pre-aggregated: 1 row per order_id)
       │
       ├─ LEFT JOIN [deduped_shipping] ON order_id (Deduplicated: 1 row per order_id)
       │
       ├─ LEFT JOIN [order_gross_totals] ON order_id (Pre-aggregated: sum of gross per order)
       │
       ├─ LEFT JOIN [aggregated_valid_returns] ON order_item_id (Pre-aggregated: 1 row per item line)
       │
       ├─ LEFT JOIN [customer_mapping] ON customer_id_raw
       │       └─ LEFT JOIN [dw.dim_customer] ON customer_id (Orphan -> customer_key = -1, never deleted)
       │
       ├─ LEFT JOIN [product_mapping] ON product_id_raw
       │       └─ LEFT JOIN [dw.dim_product] ON product_id (Orphan -> product_key = -1, never deleted)
       │
       ├─ LEFT JOIN [dw.dim_seller] ON seller_id (Orphan -> seller_key = -1, never deleted)
       │
       ├─ LEFT JOIN [dw.dim_location] ON ship_city_id = city_id (Orphan -> location_key = -1, never deleted)
       │
       ├─ LEFT JOIN [dw.dim_date] (order_date) ON full_date
       ├─ LEFT JOIN [dw.dim_date] (delivered_date) ON full_date
       └─ LEFT JOIN [dw.dim_date] (return_date) ON full_date
```

---

### 4.3 Detailed Transformation & Allocation Calculations

#### 1. Proportional Shipping Fee Allocation (`shipping_fee_alloc`)
* **Problem**: Courier freight charge is billed per shipment at the order level. Summing order-level freight charges across item lines would multiply shipping expense by line count.
* **Shipment Deduplication**: Ensure exactly **ONE** shipment record per order:
  ```sql
  WITH deduped_shipping AS (
      SELECT DISTINCT ON (order_id)
          order_id, courier, shipped_date, delivered_date, delivery_status, shipping_fee
      FROM staging.stg_shipping
      ORDER BY order_id, delivered_date DESC NULLS LAST, shipping_id
  )
  ```
* **Order Line Gross Aggregation**:
  ```sql
  order_gross_totals AS (
      SELECT
          order_id,
          SUM(quantity * unit_price) AS total_order_gross,
          COUNT(*) AS total_line_count
      FROM staging.stg_order_items
      GROUP BY order_id
  )
  ```
* **Allocation Formula**:
  $$\text{shipping\_fee\_alloc}_{\text{line}} = \begin{cases}
  0.00 & \text{if shipment is missing or fee is NULL} \\
  \text{ROUND}\left(\text{shipping\_fee} \times \frac{\text{line\_gross}}{\text{total\_order\_gross}}, 2\right) & \text{if } \text{total\_order\_gross} > 0 \\
  \text{ROUND}\left(\frac{\text{shipping\_fee}}{\text{total\_line\_count}}, 2\right) & \text{if } \text{total\_order\_gross} = 0
  \end{cases}$$
* **Invariant**: For every shipped order, $\sum_{\text{order lines}} \text{shipping\_fee\_alloc} = \text{order shipping\_fee}$.

#### 2. Financial Metrics (`gross`, `net`, `cost`)
* **`gross_amount`**: $\text{quantity} \times \text{unit\_price}$
* **`discount_amount`**: Cleaned line discount, capped so that $\text{discount\_amount} \le \text{gross\_amount}$.
* **`net_amount`**: $\text{gross\_amount} - \text{discount\_amount}$. Enforced $\ge 0.00$ by CHECK constraint.
* **`cost_amount`**: $\text{quantity} \times \text{COALESCE}(\text{dim\_product.cost\_price}, 0.00)$.

#### 3. Delivery & Status Flags
* **`is_delivered`**: `COALESCE(shipping.delivery_status, orders.order_status) = 'Delivered'`.
* **`is_cancelled`**: `orders.order_status = 'Cancelled'`.
* **`is_in_transit`**: `COALESCE(shipping.delivery_status, orders.order_status) = 'In Transit'`.
* **`shipping_days`**:
  ```sql
  CASE
      WHEN shipping.shipped_date IS NOT NULL AND shipping.delivered_date IS NOT NULL
      THEN (shipping.delivered_date - shipping.shipped_date)
      ELSE NULL
  END
  ```
* **`is_on_time` (SLA Assumption)**:
  * Based on destination population tier defined in [`docs/cleaning_rules.md`](file:///c:/Users/HP/OneDrive/Desktop/nexusmart-retail-analytics-pipeline/docs/cleaning_rules.md) and [`sql/01_staging.sql`](file:///c:/Users/HP/OneDrive/Desktop/nexusmart-retail-analytics-pipeline/sql/01_staging.sql):
    * **Metro (Tier-1)**: SLA $\le 3$ calendar days.
    * **Tier-2**: SLA $\le 5$ calendar days.
    * **Tier-3 / Other**: SLA $\le 7$ calendar days.
    * **Baseline / Unknown Tier**: SLA $\le 5$ calendar days.
  * Formula:
    ```sql
    CASE
        WHEN delivery_status != 'Delivered' OR shipping_days IS NULL THEN NULL
        WHEN COALESCE(dim_location.tier, 'Tier-2') = 'Metro' THEN (shipping_days <= 3)
        WHEN COALESCE(dim_location.tier, 'Tier-2') = 'Tier-2' THEN (shipping_days <= 5)
        WHEN COALESCE(dim_location.tier, 'Tier-2') = 'Tier-3' THEN (shipping_days <= 7)
        ELSE (shipping_days <= 5)
    END
    ```

#### 4. Discount Bands (`discount_band`)
Parsed directly from `orders.discount_pct` (or effective line discount percentage):
```sql
CASE
    WHEN COALESCE(discount_pct, 0) <= 0 THEN '0%'
    WHEN discount_pct BETWEEN 1 AND 10  THEN '1-10%'
    WHEN discount_pct BETWEEN 11 AND 20 THEN '11-20%'
    WHEN discount_pct BETWEEN 21 AND 30 THEN '21-30%'
    ELSE '>30%'
END
```

#### 5. Return Aggregation & Refund Capping
* **Rejection Filter**: Under `AGENT_RULES.md` Rule 9, returns with `return_status = 'Rejected'` (declined) are **NOT** real returns and must be excluded.
* **Cancelled Order Invalidation**: If `order_status = 'Cancelled'`, customer was never delivered products; hence `is_returned = FALSE`, `return_count = 0`, `returned_amount = 0.00`.
* **Aggregation per `order_item_id`**:
  ```sql
  valid_returns_agg AS (
      SELECT
          order_item_id,
          COUNT(*) AS raw_return_count,
          SUM(refund_amount) AS raw_returned_amount,
          -- Latest return metadata
          (ARRAY_AGG(return_reason ORDER BY return_date DESC, return_id DESC))[1] AS latest_reason,
          (ARRAY_AGG(return_status ORDER BY return_date DESC, return_id DESC))[1] AS latest_status,
          (ARRAY_AGG(return_date ORDER BY return_date DESC, return_id DESC))[1]   AS latest_return_date
      FROM staging.stg_returns
      WHERE return_status IN ('Refunded', 'Approved')
      GROUP BY order_item_id
  )
  ```
* **Refund Capping**:
  $$\text{returned\_amount} = \min(\text{raw\_returned\_amount}, \text{line.net\_amount})$$
  $$\text{returned\_amount\_capped} = (\text{raw\_returned\_amount} > \text{line.net\_amount})$$
* **Role-Playing Return Date Key**:
  * If valid return exists: `TO_CHAR(latest_return_date, 'YYYYMMDD')::INTEGER`
  * If no return: `-1` (pointing to `dim_date.date_key = -1` Unknown).

---

## 5. Idempotency & Operational Strategy

### 5.1 Strict Upsert Policy (Never TRUNCATE)
In compliance with `AGENT_RULES.md` Rule 5:
* **Zero TRUNCATE in Production**: We do **not** execute `TRUNCATE TABLE dw.fact_sales` or truncate dimension tables during scheduled runs.
* **Idempotent Upserts**:
  * `dw.fact_sales` has natural unique key constraint on `order_item_id`.
  * Incremental loads use `INSERT INTO dw.fact_sales (...) SELECT ... ON CONFLICT (order_item_id) DO UPDATE SET ...`
  * Re-running the pipeline 10 times produces identical row counts, zero duplicates, and identical aggregates.

### 5.2 Mandatory Load Execution Order
Because of strict foreign key dependencies (`FactSales -> Dim* -> -1 Seed Rows`):
```mermaid
flowchart TD
    S0["1. Schema & Table DDL (00_schemas, 01_staging, 02_dimensions, 03_fact_sales, 04_reject_tables)"] --> S1
    S1["2. Seed -1 Unknown Member Rows in dw.dim_*"] --> S2
    S2["3. Populate dw.dim_date (Programmatic 2024-2025 Calendar)"] --> S3
    S3["4. Ingest Clean Files into staging.stg_* + Mapping Tables"] --> S4
    S4["5. Load Dimensions (dw.dim_location, dw.dim_seller, dw.dim_customer, dw.dim_product)"] --> S5
    S5["6. Load FactSales (dw.fact_sales via multi-way CTE join & upsert)"] --> S6
    S6["7. Execute Data Quality Assertions & Invariant Reconciliations"] --> S7
    S7["8. Write Audit Ledger to audit.pipeline_run_log"]
```

### 5.3 Host vs Docker Container Runtime Differences

| Configuration Parameter | Host Environment (Local Python / IDE) | Docker Airflow Container Environment |
|---|---|---|
| **Database Host** | `localhost` | `warehouse-db` (Docker bridge network DNS) |
| **Database Port** | `5437` (mapped in `docker-compose.yml` `5437:5432`) | `5432` (internal container port) |
| **`WAREHOUSE_URL`** | `postgresql+psycopg2://warehouse:warehouse_pw_123@localhost:5437/nexusmart` | `postgresql+psycopg2://warehouse:warehouse_pw_123@warehouse-db:5432/nexusmart` |
| **Project Root Path** | `C:\Users\HP\OneDrive\Desktop\nexusmart-retail-analytics-pipeline` | `/opt/airflow` |
| **Clean Output Dir** | `data/output` (`PROJECT_ROOT / "data/output"`) | `/opt/airflow/data/output` (volume mounted) |
| **SQL Script Dir** | `sql/` (`PROJECT_ROOT / "sql"`) | `/opt/airflow/sql` (volume mounted) |
| **Python Include Dir**| `include/` (`PROJECT_ROOT / "include"`) | `/opt/airflow/include` (set in `PYTHONPATH`) |

### 5.4 Standard Metric Alignments (Rule 9)
All analytical queries and reporting views against `dw.fact_sales` must follow the standardized definitions in `AGENT_RULES.md`:
* **NMV (Net Merchandise Value)**: Evaluated strictly **excluding cancelled orders**:
  $$\text{NMV} = \sum_{\text{is\_cancelled} = \text{FALSE}} (\text{quantity} \times \text{unit\_price} - \text{discount\_amount})$$
* **Net Revenue**: $\text{NMV} - \sum_{\text{is\_cancelled} = \text{FALSE}} \text{returned\_amount}$ on valid returns (`status != 'Rejected'`).
* **Return Rate**: Evaluated strictly over **delivered order lines**:
  $$\text{Return Rate} = \frac{\sum \text{is\_returned}}{\sum \text{is\_delivered}}$$
* **Cancellation Rate**: Evaluated at order level after deduplication:
  $$\text{Cancellation Rate} = \frac{\text{COUNT}(\text{DISTINCT } \text{order\_id}) \text{ where } \text{is\_cancelled} = \text{TRUE}}{\text{COUNT}(\text{DISTINCT } \text{order\_id})}$$
* **Margin (PKR)**: $\text{Net Revenue} - \sum_{\text{is\_cancelled} = \text{FALSE} \land \text{is\_returned} = \text{FALSE}} \text{cost\_amount}$ on kept lines.

### 5.5 Load Directly from Cleaned Files (No Cleaning Re-run)
* The warehouse loader reads **strictly from the already cleaned files** in `OUTPUT_DIR` (`data/output/*.csv`).
* **Cleaning dobara nahi hogi**: The loader will never re-execute cleaning rules or parsing logic on raw batch inputs during warehouse ingestion. Cleaned datasets are immutable inputs for Phase 4.

---

## 6. Risks, Assumptions, Open Questions & Next Steps

### 6.1 Risks & Mitigation

| Risk | Impact | Mitigation Strategy |
|---|---|---|
| **Missing `clean_locations.csv` & `clean_sellers.csv`** | Cannot populate `staging.stg_locations` or `staging.stg_sellers` if source CSVs are missing. | If raw `data/input/` files are present, generate the clean CSVs via `clean_locations.py` and `clean_sellers.py`. If raw files are absent, build fallback extraction from `golden_customers.csv` and `clean_products.csv`. |
| **Phone number leading zero truncation** | `golden_customers.csv` stores phone as integer (e.g. `3001234567`), violating 11-digit `03XXXXXXXXX` constraint. | Explicitly string-format in loader: `phone.apply(lambda p: f"0{int(p)}" if pd.notna(p) and str(p).isdigit() and len(str(int(p))) == 10 else str(p))`. |
| **Memory pressure during FactSales multi-join** | Joining 314k lines $\times$ 160k orders $\times$ 151k shipments $\times$ 16k returns in Python memory could exceed RAM. | Execute fact transformation inside PostgreSQL using indexed CTE queries rather than in Python pandas. |
| **PostgreSQL Port Mismatch** | Running host script against port 5433 while docker exposes 5437 will fail connection. | Adhere to `.env` configuration (`WAREHOUSE_PORT=5437`) and read via `nexusmart.config.DB_PORT`. |

### 6.2 Key Assumptions
1. **SLA Thresholds**: Metro destinations have 3-day delivery SLA; Tier-2 destinations have 5-day SLA; Tier-3 destinations have 7-day SLA.
2. **Cancelled Returns**: If `order_status = 'Cancelled'`, returns are invalidated (`is_returned = FALSE`, `returned_amount = 0.00`).
3. **Surrogate Key Generation**: Dimension surrogate keys are generated by PostgreSQL `IDENTITY` columns.

### 6.3 Open Questions for User
1. Do you want to export `clean_locations.csv` and `clean_sellers.csv` to `data/output/` first by running `clean_locations` and `clean_sellers` on raw inputs, or extract their distinct rows from the existing clean files?
2. Shall the Fact loader be implemented as a pure SQL pipeline (`sql/load_fact_sales.sql` executed via SQLAlchemy/psycopg2) or as a batch-chunked Python script?

### 6.4 Proposed Ordered Prompts for Implementation
1. **Prompt 4.1: Staging Loader & Dimension Loaders Implementation**
   - Create `include/nexusmart/loaders/staging_loader.py` and `dimension_loader.py`.
   - Ensure `clean_locations.csv` and `clean_sellers.csv` are staged.
   - Seed `DimDate` (2024-2025 calendar) and load 4 remaining dimensions.
2. **Prompt 4.2: FactSales Loader Implementation**
   - Create `include/nexusmart/loaders/fact_loader.py`.
   - Implement shipping fee allocation, return aggregation, and fact upserts.
3. **Prompt 4.3: Warehouse Data Quality Assertions & Invariant Audits**
   - Create `tests/test_warehouse_dq.py` or `scripts/verify_warehouse.py` testing referential integrity, orphan bounds, fee totals, and invariant rows.
4. **Prompt 4.4: Airflow DAG Orchestration (`dags/nexusmart_pipeline.py`)**
   - Assemble end-to-end Airflow DAG tying together staging -> dimension -> fact -> audit tasks.
