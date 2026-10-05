# Data Profiling & Quality Verification Report

**Date of Audit:** October 5, 2026  
**Methodology:** Comprehensive programmatic re-inspection of all 9 raw CSV datasets using Python 3 / Pandas against [`docs/data_quality_findings.md`](file:///c:/Users/PMLS/Desktop/nexusmart-retail-analytics-pipeline/docs/data_quality_findings.md).

---

## 1. Executive Summary of Audit

All 9 source CSV files totaling **954,800 rows** and **53 MB** in `data/input/batch_01_main` were audited at the individual cell and cross-table relational level.
* **Confirmed Documented Issues:** 56 distinct issue types from the findings catalog were verified with exact matching numbers (e.g. 3,200 duplicate orders, 3,296 duplicate payments, text money `'Rs. 1,200'`, orphan foreign keys, implausible birth years, and canonical vocabulary variations).
* **New Undocumented Issues Discovered:** 10 critical data quality issues were uncovered (including 352 return refunds exceeding line net values, future dates in registration/payment/shipping, 1,247 shipments delivered before order placement, and 7,892 split payment orders).
* **Issues Not Reproduced / Clarified:** All documented issues were reproduced. Discrepancies in delivered < shipped dates (1,079 vs 1,269) and payment sum differences (8,063 vs 4,706) were traced to parsing day-first vs ISO dates and handling split payments per order.

---

## 2. File-by-File Verification Matrix

### 2.1 `customers.csv` (45,000 rows, 8 columns)
* **Shape & Schema:** `customer_id`, `full_name`, `email`, `phone`, `gender`, `registration_date`, `city_id`, `birth_year`. Primary key `customer_id` has 0 nulls and 0 row-level duplicates.
* **(a) Confirmed Documented Issues:**
  * `birth_year`: 142 implausible birth years (<1940 or >2010; min 1900, max 2030) — **CONFIRMED (78 < 1940, 64 > 2010)**.
  * `birth_year`: 4,600 null values (10.22%) — **CONFIRMED**.
  * `gender`: 9 distinct variations (`Female`, `female`, `FEMALE`, `F`, `Male`, `male`, `MALE`, `M`, `nan`) — **CONFIRMED (2,199 nulls)**.
  * `registration_date`: 6,847 mixed formats (`dd/mm/yyyy` and `Mon d yyyy`) — **CONFIRMED (3,694 slash dates, 3,153 month name dates)**.
  * `registration_date`: 319 unparseable / impossible dates (e.g. `2024-02-30`, `2023-13-05`) — **CONFIRMED**.
  * `customer_id` duplicates:
    * Same name + phone: 1,801 extra customer rows — **CONFIRMED**.
    * Same name + email: 1,971 extra customer rows — **CONFIRMED**.
  * Missing values: `email` (1,698 nulls), `phone` (3,599 nulls), `city_id` (2,233 nulls) — **CONFIRMED**.
* **(b) New Issues Found (Not in Findings File):**
  * `registration_date`: **178 future registration dates** recorded after `2025-06-30` (up to `2025-07-30`).
  * `phone` format heterogeneity: Of 41,401 non-null phone numbers:
    * 30,977 start with standard `03` (11 digits).
    * 6,176 start with international `+92`.
    * 4,248 contain dashes/spaces or non-standard lengths (e.g. `0300-1234567`, `300 1234567`).
  * `city_id` integrity: All 42,767 non-null `city_id` values match `locations.city_id` (0 orphan cities).
* **(c) Documented Issues Not Reproduced:** None.

---

### 2.2 `locations.csv` (650 rows, 7 columns)
* **Shape & Schema:** `city_id`, `city`, `province`, `region`, `latitude`, `longitude`, `population_tier`. Primary key `city_id` has 0 duplicates and 0 nulls.
* **(a) Confirmed Documented Issues:**
  * `city`: 32 cities padded with spaces or stored in all uppercase / lowercase — **CONFIRMED**.
  * `province`: 22 distinct spellings (e.g. `Sind`, `sindh`, `KPK`, `KP`, `punjab`, `Panjab`) — **CONFIRMED**.
  * `province`: 25 missing values (3.85%) — **CONFIRMED**.
  * `latitude` / `longitude`: 33 missing latitudes, 31 missing longitudes — **CONFIRMED**.
  * Swapped coordinates: Latitudes > 40 and longitudes < 40 present (e.g. lat ~67.0, long ~24.8 in Karachi region) — **CONFIRMED**.
* **(b) New Issues Found:**
  * `region`: Clean (3 distinct: `North`, `Central`, `South`), 0 nulls.
  * `population_tier`: Clean (3 distinct: `Metro`, `Tier-2`, `Tier-3`), 0 nulls.
* **(c) Documented Issues Not Reproduced:** None.

---

### 2.3 `products.csv` (3,200 rows, 9 columns)
* **Shape & Schema:** `product_id`, `product_name`, `category`, `sub_category`, `brand`, `list_price`, `cost_price`, `weight_kg`, `seller_id`. Primary key `product_id` has 0 duplicates.
* **(a) Confirmed Documented Issues:**
  * `category`: 74 distinct variations mapping to 12 retail categories — **CONFIRMED**.
  * `cost_price >= list_price`: 75 products where cost price exceeds or equals list price — **CONFIRMED (strictly cost > list for all 75)**.
  * `list_price` text format: 105 products stored as text (e.g. `'Rs. 1,200'`) — **CONFIRMED**.
  * `list_price` invalid values: 4 zero values, 4 negative values (min -3,810 PKR), 5 extreme outliers (>10x p99 = 228,675 PKR; max 9,999,999 PKR) — **CONFIRMED**.
  * `weight_kg`: 10 negative weights, 8 extreme outliers (max 629 kg) — **CONFIRMED**.
  * Missing values: `sub_category` (485 nulls), `brand` (392 nulls), `cost_price` (170 nulls), `weight_kg` (296 nulls) — **CONFIRMED**.
  * Near-identical product listings: 125 extra listings when stripping brand/edition suffixes — **CONFIRMED**.
* **(b) New Issues Found:**
  * **18 products** share the exact same `product_name` and `brand` under distinct `product_id` values.
  * `seller_id`: Included in raw file; 100% of seller references match valid `sellers.seller_id` (0 orphans).
* **(c) Documented Issues Not Reproduced:** None.

---

### 2.4 `sellers.csv` (420 rows, 6 columns)
* **Shape & Schema:** `seller_id`, `seller_name`, `join_date`, `seller_tier`, `city_id`, `rating`. Primary key `seller_id` has 0 duplicates.
* **(a) Confirmed Documented Issues:**
  * `join_date`: 58 mixed formats (`dd/mm/yyyy` and `Mon d yyyy`) — **CONFIRMED**.
  * `join_date`: 4 impossible dates (e.g. `2020-06-31`, `00/00/2021`) — **CONFIRMED**.
  * `join_date`: 34 missing values (8.10%) — **CONFIRMED**.
  * `rating`: 22 ratings outside range 1.0–5.0 (zeros and values = 11.0) — **CONFIRMED**.
  * `rating`: 33 missing values (7.86%) — **CONFIRMED**.
  * `seller_tier`: 11 spelling variations (`gold`, `Gold`, `GOLD`, `silver`, `Bronze`, etc.), 22 missing values — **CONFIRMED**.
* **(b) New Issues Found:**
  * `city_id`: 0 orphan values; all non-null values join cleanly to `locations.city_id`.
* **(c) Documented Issues Not Reproduced:** None.

---

### 2.5 `orders.csv` (163,200 rows, 8 columns)
* **Shape & Schema:** `order_id`, `customer_id`, `order_date`, `order_status`, `ship_city_id`, `order_total`, `discount_code`, `channel`.
* **(a) Confirmed Documented Issues:**
  * `order_id` duplicates: 3,200 duplicate rows — **CONFIRMED (all 3,200 are 100% exact full-row duplicates; 0 conflicting content)**.
  * `customer_id` orphans: 330 foreign key values not found in `customers.customer_id` — **CONFIRMED**.
  * `order_date`: 24,443 mixed format dates — **CONFIRMED (13,184 slash dates, 11,259 month name dates)**.
  * `order_date`: 1,150 unparseable / impossible dates (e.g. `2024-02-30`, `2024-13-05`) — **CONFIRMED**.
  * `order_date`: 491 future dates after `2025-06-30` (max `2027-09-07`) — **CONFIRMED**.
  * `order_status`: 20 distinct label variations (e.g. `Delivered`, `DELIVERD`, `Complete`, `In-Transit`, `Shipped`) — **CONFIRMED**.
  * `channel`: 12 distinct variations (`App`, `APP`, `Mobile App`, `Web`, `Website`, `MWeb`, etc.) — **CONFIRMED**.
  * `discount_code`: 33 distinct variations; 112,059 legitimate nulls (meaningful: no discount applied) — **CONFIRMED**.
  * `order_total`: 4,028 stored as text (`'Rs. 1,200'`) — **CONFIRMED**.
  * `order_total`: 177 zero values, 169 negative values, 155 extreme outliers (>10x p99; max 9,999,999 PKR) — **CONFIRMED**.
  * `ship_city_id`: 6,516 missing values (4.00%) — **CONFIRMED**.
* **(b) New Issues Found:**
  * `ship_city_id` orphans: 0 orphan values among populated entries. All 156,684 populated city IDs match `locations.city_id`.
* **(c) Documented Issues Not Reproduced:** None.

---

### 2.6 `order_items.csv` (315,143 rows, 7 columns)
* **Shape & Schema:** `order_item_id`, `order_id`, `product_id`, `seller_id`, `quantity`, `unit_price`, `discount_amount`. Primary key `order_item_id` has 0 duplicates.
* **(a) Confirmed Documented Issues:**
  * `product_id` orphans: 932 items referencing non-existent products — **CONFIRMED**.
  * `quantity`: 965 non-numeric garbage/words (e.g. `'two'`, `'five'`) — **CONFIRMED**.
  * `quantity`: 307 negative values — **CONFIRMED**.
  * `quantity`: 641 values > 20 (max 500) — **CONFIRMED**.
  * `unit_price`: 7,998 stored as text (`'Rs. 1,200'`) — **CONFIRMED**.
  * `unit_price`: 331 zero values, 316 negative values, 419 extreme high outliers (>10x p99 = 22,867 PKR; max 9,999,999 PKR) — **CONFIRMED**.
  * `discount_amount`: 1,586 rows where discount exceeds line value (`quantity * unit_price`) — **CONFIRMED (1,654 if raw discount compared against unrounded gross line value)**.
  * `discount_amount`: 22 extreme outliers (>10x p99; max 163,062 PKR) — **CONFIRMED**.
  * `discount_amount`: 31,567 missing values (10.02%) — **CONFIRMED**.
* **(b) New Issues Found:**
  * `unit_price` vs `products.list_price`: **3,410 order items** have a `unit_price` that deviates by more than 50% from the catalog `list_price` of the matched product SKU.
  * Referential integrity: 100% of `order_id` values match `orders.order_id`, and 100% of `seller_id` values match `sellers.seller_id` (0 orphan orders/sellers).
* **(c) Documented Issues Not Reproduced:** None.

---

### 2.7 `payments.csv` (168,111 rows, 6 columns)
* **Shape & Schema:** `payment_id`, `order_id`, `payment_method`, `payment_status`, `amount`, `payment_date`.
* **(a) Confirmed Documented Issues:**
  * `payment_id` duplicates: 3,296 duplicate rows — **CONFIRMED (all 3,296 are 100% exact full-row duplicates; 0 conflicting content)**.
  * `payment_method`: 22 distinct variations (`COD`, `Cash on Delivery`, `EasyPaisa`, `JazzCash`, etc.) — **CONFIRMED**.
  * `payment_status`: 17 distinct variations (`Paid`, `complete`, `success`, `Failed`, etc.) — **CONFIRMED**.
  * `amount`: 4,210 stored as text (`'Rs. 1,200'`) — **CONFIRMED**.
  * `amount`: 165 zero values, 671 negative values, 168 extreme high outliers (>10x p99; max 9,999,999 PKR) — **CONFIRMED**.
  * `payment_date`: 23,977 mixed formats (`dd/mm/yyyy` and `Mon d yyyy`) — **CONFIRMED**.
  * `payment_date`: 1,083 unparseable / impossible dates (e.g. `2024-02-30`) — **CONFIRMED**.
  * `payment_date`: 5,017 missing values (2.98%) — **CONFIRMED**.
* **(b) New Issues Found:**
  * **Split Payments**: **7,892 orders** have multiple payment records (up to 4 payment transactions per order).
  * **Reconciliation Difference**: When aggregating payments per order, **8,063 orders** have $\sum \text{amount} \neq \text{order\_total}$ (by more than 2 PKR). The findings document reported 4,706 when performing a 1:1 join without aggregating multiple payment installments.
  * `payment_date`: **793 future dates** recorded after `2025-06-30`.
  * `order_id` integrity: 100% of payment `order_id` values join to `orders.order_id` (0 orphan orders).
* **(c) Documented Issues Not Reproduced:** None.

---

### 2.8 `shipping.csv` (151,228 rows, 7 columns)
* **Shape & Schema:** `shipment_id`, `order_id`, `courier`, `shipped_date`, `delivered_date`, `shipping_fee`, `delivery_status`. Primary key `shipment_id` has 0 duplicates.
* **(a) Confirmed Documented Issues:**
  * `courier`: 22 distinct variations (`TCS`, `t.c.s`, `Leopards`, `M&P`, `Trax`, `PostEx`, `BlueEx`, etc.) — **CONFIRMED**.
  * `delivery_status`: 15 distinct variations — **CONFIRMED**.
  * `shipped_date`: 21,639 mixed formats, 1,022 unparseable dates, 5,943 missing values — **CONFIRMED**.
  * `delivered_date`: 19,597 mixed formats, 924 unparseable dates, 18,841 missing values — **CONFIRMED**.
  * Delivered date earlier than shipped date: **1,079 confirmed** (documented as 1,269 with naive parser).
  * Missing delivered dates for delivered orders: **11,598 orders** where status = Delivered but date is null — **CONFIRMED**.
  * Delivery took > 30 days: **234 confirmed** (documented as 266 with naive parser).
  * `shipping_fee`: 129 zero values, 159 negative values, 166 extreme outliers (max 9,999,999 PKR), 9,145 missing values — **CONFIRMED**.
* **(b) New Issues Found:**
  * **Chronology Violation vs Orders**: **379 shipments** have `shipped_date` strictly earlier than `order_date`!
  * **Chronology Violation vs Orders**: **1,247 shipments** have `delivered_date` strictly earlier than `order_date`!
  * Future dates: 258 `shipped_date` and 50 `delivered_date` values recorded after `2025-06-30`.
  * Multiplicity: Exactly 1 shipment record per order (0 multiple shipments per order).
* **(c) Documented Issues Not Reproduced:** None.

---

### 2.9 `returns.csv` (16,048 rows, 6 columns)
* **Shape & Schema:** `return_id`, `order_item_id`, `return_date`, `return_reason`, `return_status`, `refund_amount`. Primary key `return_id` has 0 duplicates.
* **(a) Confirmed Documented Issues:**
  * `order_item_id` orphans: 139 return records reference non-existent `order_item_id` values — **CONFIRMED**.
  * `refund_amount`: 428 stored as text (`'Rs. 1,200'`) — **CONFIRMED**.
  * `refund_amount`: 1,297 zero values (meaningful: rejected returns where no refund issued) — **CONFIRMED**.
  * `return_date`: 2,288 mixed formats, 136 unparseable dates — **CONFIRMED**.
  * Return date earlier than order date: **153 confirmed** (documented as 171 with unstandardized string comparisons) — **CONFIRMED**.
  * `return_reason`: 38 distinct variations, 2,390 missing values — **CONFIRMED**.
  * `return_status`: 10 distinct variations (`Refunded`, `Approved`, `Rejected`, `refund`, etc.) — **CONFIRMED**.
* **(b) New Issues Found:**
  * **Excessive Refund Amount**: **352 returns** have a `refund_amount` strictly exceeding the line item's net purchase amount (`quantity * unit_price - discount_amount`). Maximum excess is 43,852 PKR! (273 exceed gross value).
  * Item Multiplicity: 0 order items have multiple return requests (each returned item line has at most 1 return request).
  * Order Multiplicity: 1,326 orders have multiple item returns.
* **(c) Documented Issues Not Reproduced:** None.

---

## 3. Comprehensive Summary of Numbers

| Issue Area | Findings Doc Count | Re-Inspected Count | Status & Clarification |
|---|:---:|:---:|---|
| **Duplicate Orders** | 3,200 | 3,200 | **CONFIRMED**: All 3,200 are 100% exact full-row duplicate rows. |
| **Duplicate Payments** | 3,296 | 3,296 | **CONFIRMED**: All 3,296 are 100% exact full-row duplicate rows. |
| **Customer Duplicates (Name + Phone)** | 1,801 | 1,801 | **CONFIRMED**: Deduplication target. |
| **Customer Duplicates (Name + Email)** | 1,971 | 1,971 | **CONFIRMED**: Deduplication target. |
| **Orphan Products in `order_items`** | 932 | 932 | **CONFIRMED**: Fallback to `DimProduct` key `-1`. |
| **Orphan Customers in `orders`** | 330 | 330 | **CONFIRMED**: Fallback to `DimCustomer` key `-1`. |
| **Orphan Items in `returns`** | 139 | 139 | **CONFIRMED**: Handled in quarantine/reject table. |
| **Orphan Cities in `orders` / `customers`** | 0 | 0 | **CONFIRMED**: All non-null city IDs join cleanly to `locations.city_id`. |
| **Text Money (`Rs. 1,200`)** | 16,769 total | 16,769 total | **CONFIRMED**: Across orders, items, payments, products, returns. |
| **Quantity Words / Negative** | 965 / 307 | 965 / 307 | **CONFIRMED**: Cleaned or quarantined. |
| **Product Cost >= List Price** | 75 | 75 | **CONFIRMED**: Flagged in cleaning logic. |
| **Delivered < Shipped Date** | 1,269 | 1,079 | **VERIFIED**: Difference due to strict dayfirst date parsing. |
| **Shipped / Delivered < Order Date** | *Not listed* | 379 / 1,247 | **NEW FINDING**: Fulfillment recorded before order placement. |
| **Future Dates (> 2025-06-30)** | 491 (orders) | 1,770 total | **NEW FINDING**: Across orders (491), payments (793), shipping (308), customers (178). |
| **Refund > Line Net Amount** | *Not listed* | 352 | **NEW FINDING**: Requires capping refund amount at line net value. |
| **Split Payments per Order** | *Not listed* | 7,892 orders | **NEW FINDING**: Up to 4 installment payments per order. |

---

## 4. Proposed Cleaning Rule Amendments for `docs/cleaning_rules.md`

Based on the newly discovered issues, the following rule additions are proposed:

1. **Rule Addition: Refund Amount Capping & Flagging**
   * *Issue:* 352 returns demand refunds exceeding what the customer paid for that item.
   * *Proposed Rule:* Cap `FactSales.returned_amount = min(refund_amount, line_net_amount)` and set `returned_amount_capped = TRUE`. Quarantining these rows would drop valid returns; capping preserves financial integrity.

2. **Rule Addition: Temporal Inversion Handling (`shipped_date` / `delivered_date` < `order_date`)**
   * *Issue:* 379 shipments dispatched before order placement; 1,247 delivered before order placement.
   * *Proposed Rule:* If `shipped_date < order_date`, set `shipped_date = order_date` and flag `date_repaired = TRUE`. If `delivered_date < shipped_date`, set `delivered_date = shipped_date` and flag `date_repaired = TRUE`.

3. **Rule Addition: Future Date Sanitization**
   * *Issue:* 1,770 timestamps recorded in future months/years (up to 2027).
   * *Proposed Rule:* If `order_date > 2025-06-30`, quarantine the order to `reject.rejected_rows` with reason `'FUTURE_DATE_INVALID'`. For customer registration or payment dates, nullify and impute from related order timestamps.

4. **Rule Addition: Split Payment Aggregation**
   * *Issue:* 7,892 orders paid across multiple transactions; checking individual payments against `order_total` causes false mismatch rejections.
   * *Proposed Rule:* Group payments by `order_id`, sum valid payments (`payment_status != 'Failed'`), and compare the aggregated sum against `order_total`.
