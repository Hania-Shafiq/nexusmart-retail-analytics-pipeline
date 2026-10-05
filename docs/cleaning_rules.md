# NexusMart Analytics Pipeline: Data Cleaning & Transformation Rules

**Document Version:** 2.0  
**Status:** Authoritative Decision Specification  
**Scope:** Universal data cleaning, validation, identity resolution, and transformation rules for the NexusMart retail analytics pipeline.

---

## 1. Core Principles & Governance

All transformations implemented in the pipeline must strictly comply with these five non-negotiable principles:

1. **Never Silently Drop Rows**: Any row that fails validation and cannot be deterministically repaired must be routed to `reject.rejected_rows` containing `source_file`, `row_id`, `reason_code`, and `raw_payload` (JSONB).
2. **Repair Before Reject**: Wherever authoritative context exists across tables (e.g., inferring missing payment dates from order placement dates, extracting discount percentages from coupon codes, or looking up city provinces), values must be repaired. Silently dropping records deletes legitimate company revenue.
3. **Standardise First, Then Compare**: Text normalization (whitespace collapse, lowercasing, punctuation stripping) must precede all fuzzy matching, dictionary lookups, deduplication, and referential joins.
4. **Flag Every Imputation & Guess**: If a value is imputed or clamped (e.g. capped refund amount, repaired delivery date, synthetic cost price), a clear lineage boolean flag (e.g. `returned_amount_capped`, `date_repaired`, `price_imputed`) must be recorded on the record.
5. **Enforce the Cleaning Invariant**: For every stage and source entity, the following mathematical ledger must balance:
   $$\text{rows\_read} = \text{rows\_clean} + \text{rows\_rejected} + \text{rows\_merged\_as\_duplicates}$$

---

## 2. Parsing Engines & Standard Helpers

### 2.1 Text Normalization Engine (`norm_key`)
* **Logic**: Convert to lowercase, replace `&` with ` and `, strip leading/trailing whitespace, remove all non-alphanumeric characters except spaces, and collapse consecutive spaces to a single space.
* **Example**: `"  Home & Kitchen (Sale!)  "` $\rightarrow$ `"home and kitchen sale"`.

### 2.2 Date Parsing Engine (`parse_date`)
Chronological data contains 55,139 slash-formatted dates and 6,847 word dates across entities. Date parsing follows a strict hierarchy:

1. **Format Priority 1: ISO 8601 (`YYYY-MM-DD`)** — Default clean baseline.
2. **Format Priority 2: Day-First Slash (`DD/MM/YYYY`)**
   * *Ambiguity Proof*: Across all 55,139 slash dates, in 32,595 rows the first integer is strictly $> 12$ (e.g. `24/05/2024`). In **zero** rows is the second integer $> 12$. This proves 100% adherence to Pakistani day-first notation (`DD/MM/YYYY`). Parsing as month-first (`MM/DD/YYYY`) is strictly prohibited.
3. **Format Priority 3: Formatted Month Name (`Mon D YYYY`, e.g. `Mar 5 2024`)**.
4. **Impossible Calendar Dates (e.g. `2024-02-30`, `2024-06-31`, `2024-13-05`, `00/00/XXXX`)**:
   * These represent malformed calendar inputs that cannot be parsed.
   * *Action*: Parse as `NaT` (null). Then apply the entity-specific repair policy:
     * In `orders`: If `order_date` is impossible, cross-repair using the order's `payments.payment_date` or `shipping.shipped_date`. If both are absent or invalid, quarantine to `reject.rejected_rows` with reason `INVALID_ORDER_DATE`.
     * In `shipping` / `payments`: If delivery/shipped/payment date is impossible, set to `NULL` and flag for imputation.

### 2.3 Monetary & Numeric Parsing Engine (`parse_money`)
* **Logic**: Strip currency markers (`(?i)rs\.?`), remove thousands commas (`","`), remove spaces, and cast to `NUMERIC(14,2)`.
* **Example**: `"Rs. 1,250.50"` $\rightarrow$ `1250.50`. Garbage text words (`"five"`, `"N/A"`) evaluate to `NaN` and trigger quarantine or imputation.

---

## 3. Reference Vocabularies & Canonical Mapping

Messy free-text labels must be standardized against these 11 canonical domains:

| Domain | Canonical Vocabulary | Clean Normalization & Alias Rules |
|---|---|---|
| **Category (12)** | `Electronics`, `Mobile & Accessories`, `Fashion`, `Footwear`, `Home & Kitchen`, `Beauty & Personal Care`, `Health & Wellness`, `Grocery`, `Toys & Games`, `Sports & Outdoors`, `Books & Stationery`, `Automotive` | `elec`, `electronic items` $\rightarrow$ `Electronics`; `mobiles`, `mobile acc` $\rightarrow$ `Mobile & Accessories`; `clothing`, `fashion and apparel` $\rightarrow$ `Fashion`; `shoes` $\rightarrow$ `Footwear`; `groceries`, `food` $\rightarrow$ `Grocery`; `auto` $\rightarrow$ `Automotive`. |
| **Order Status (4)** | `Delivered`, `Cancelled`, `In Transit`, `Returned` | `deliverd`, `complete`, `completed` $\rightarrow$ `Delivered`; `canceled` $\rightarrow$ `Cancelled`; `in-transit`, `shipped` $\rightarrow$ `In Transit`; `return` $\rightarrow$ `Returned`. |
| **Delivery Status (3)**| `Delivered`, `In Transit`, `Returned to Seller` | `deliverd`, `complete` $\rightarrow$ `Delivered`; `in-transit`, `shipped` $\rightarrow$ `In Transit`; `rto`, `return to seller` $\rightarrow$ `Returned to Seller`. |
| **Payment Status (5)** | `Paid`, `Pending`, `Refunded`, `Cancelled`, `Failed` | `complete`, `success` $\rightarrow$ `Paid`; `refund` $\rightarrow$ `Refunded`; `canceled` $\rightarrow$ `Cancelled`. |
| **Payment Method (5)** | `COD`, `Card`, `JazzCash`, `EasyPaisa`, `Bank Transfer` | `cash on delivery` $\rightarrow$ `COD`; `credit/debit card`, `debit card` $\rightarrow$ `Card`; `jazz cash` $\rightarrow$ `JazzCash`; `easy paisa` $\rightarrow$ `EasyPaisa`; `bank trf` $\rightarrow$ `Bank Transfer`. |
| **Courier (6)** | `TCS`, `Leopards`, `M&P`, `Trax`, `PostEx`, `BlueEx` | `tcs express`, `t.c.s` $\rightarrow$ `TCS`; `leopard courier` $\rightarrow$ `Leopards`; `m and p`, `mnp` $\rightarrow$ `M&P`; `blue ex`, `blue-ex` $\rightarrow$ `BlueEx`. |
| **Return Status (3)** | `Refunded`, `Approved`, `Rejected` | `refund` $\rightarrow$ `Refunded`; `declined` $\rightarrow$ `Rejected`. *(Rejected returns are excluded from refund metrics).* |
| **Return Reason (9)** | `Damaged product`, `Wrong item delivered`, `Not as described`, `Quality issue`, `Changed mind`, `Late delivery`, `Missing parts`, `Size/fit issue`, `Colour mismatch` | Map free-text variants (`"broken"`, `"wrong size"`, `"too late"`). Missing/unmatched $\rightarrow$ `'Unknown'`. |
| **Seller Tier (4)** | `Gold`, `Silver`, `Bronze`, `Unspecified` | Match case-insensitively; `NULL` $\rightarrow$ `'Unspecified'`. |
| **Gender (3)** | `M`, `F`, `Unknown` | `m`, `male` $\rightarrow$ `'M'`; `f`, `female` $\rightarrow$ `'F'`; `NULL` $\rightarrow$ `'Unknown'`. |
| **Province (7)** | `Punjab`, `Sindh`, `Khyber Pakhtunkhwa`, `Balochistan`, `Gilgit-Baltistan`, `Azad Kashmir`, `Islamabad Capital Territory` | `panjab` $\rightarrow$ `Punjab`; `sind` $\rightarrow$ `Sindh`; `kp`, `kpk` $\rightarrow$ `Khyber Pakhtunkhwa`; `baluchistan` $\rightarrow$ `Balochistan`; `gb` $\rightarrow$ `Gilgit-Baltistan`; `ajk` $\rightarrow$ `Azad Kashmir`; `ict` $\rightarrow$ `Islamabad Capital Territory`. |

---

## 4. Entity Resolution & Golden Records

### 4.1 Customer Deduplication & Golden Record Resolution
Profiling revealed 1,801 duplicates on `(name + phone)` and 1,971 duplicates on `(name + email)`.
* **Match Keys**:
  1. `Primary Key Rule`: Exact match on normalized 11-digit phone `phone_11digit` (starting with `'03'`).
  2. `Secondary Key Rule`: Match on `(normalized_name, normalized_email)` where email is non-null.
* **Survivorship Policy (Selecting the Golden Record)**:
  1. Earliest `registration_date`.
  2. Completeness score (record with non-null `email`, `phone`, and `city_id` takes precedence).
  3. Deterministic tie-break: Smallest alphanumeric `customer_id`.
* **Cross-Reference Table**:
  Generate and persist `staging.customer_id_mapping` (`source_customer_id VARCHAR(64)`, `golden_customer_id VARCHAR(64)`).
  All transaction tables (`orders`) join through this mapping to attach transactions to the golden customer surrogate key.

### 4.2 Product Master Resolution
Profiling identified 125 near-identical product listings created across sellers (e.g. adding `"- New"`, `"Pro"`, `"(2024)"`).
* **Match Key**: Normalized product name (stripped of common commercial suffixes) + normalized `brand`.
* **Survivorship**: Retain the lowest `product_id` as `master_product_id`.
* **Mapping Table**: Store `staging.product_id_mapping` (`source_product_id`, `master_product_id`). This preserves individual seller SKUs in `DimProduct` while enabling catalog-level deduplication.

---

## 5. Outlier Detection Thresholds & Quantitative Policies

All outlier handling must follow explicit, justifiable thresholds rather than ad-hoc guesses:

1. **Item Quantity**:
   * Negative quantities ($\le 0$): **Quarantine** (`INVALID_QUANTITY_NEGATIVE`).
   * Quantity $> 20$: Plausible wholesale / bulk purchase. Retain value, but flag `is_bulk_quantity = TRUE`.
2. **Prices & Monetary Amounts**:
   * Negative prices / amounts: **Quarantine** (`NEGATIVE_PRICE_INVALID`).
   * Extreme High Outliers ($> 10\times$ 99th percentile): Retain in fact table to prevent revenue loss, but flag `is_extreme_price = TRUE` for analysts.
3. **Customer Birth Year**:
   * Threshold: Plausible range is **1940 to 2010** (ages 14 to 84).
   * Values $< 1940$ (e.g. 1900) or $> 2010$ (e.g. 2030): Impute to `NULL`, setting customer `age_band = 'Unknown'`.
4. **Logistics Duration**:
   * If `delivered_date - shipped_date > 30`: Retain dates, set `shipping_days = (delivered_date - shipped_date)`, and flag `is_slow_delivery = TRUE`.
5. **Product Cost vs List Price**:
   * If `cost_price >= list_price` (75 products): Retain raw catalog cost, but flag `is_negative_margin_product = TRUE`.

---

## 6. Orphan Foreign Key Policies

| Foreign Key Relationship | Profiling Orphans | Policy | Destination Key | Action & Justification |
|---|:---:|:---:|:---:|---|
| `orders.customer_id` $\rightarrow$ `customers` | 330 | Map to Unknown | `customer_key = -1` | **FIX & FLAG**: Never drop revenue. Preserves the transaction while assigning customer to `-1 Unknown`. |
| `order_items.product_id` $\rightarrow$ `products` | 932 | Map to Unknown | `product_key = -1` | **FIX & FLAG**: Retain order sales. Revenue is intact; product attributes map to `-1 Unknown Product`. |
| `order_items.seller_id` $\rightarrow$ `sellers` | 0 | Map to Unknown | `seller_key = -1` | **FIX**: If encountered in future batches, fallback to `-1 Unknown Seller`. |
| `orders.ship_city_id` $\rightarrow$ `locations` | 0 (6,516 nulls) | Map to Unknown | `location_key = -1`| **FIX**: Missing ship-to city maps to `-1 Unknown City`. Never drop an order for unknown destination. |
| `order_items.order_id` $\rightarrow$ `orders` | 0 | Quarantine | N/A | **QUARANTINE** (`ORPHAN_ORDER_ID`): A line item cannot exist without a valid parent order. |
| `returns.order_item_id` $\rightarrow$ `order_items`| 139 | Quarantine | N/A | **QUARANTINE** (`ORPHAN_ORDER_ITEM`): A refund cannot be processed or audited without a valid purchase item. |
| `payments.order_id` $\rightarrow$ `orders` | 0 | Quarantine | N/A | **QUARANTINE** (`ORPHAN_ORDER_ID`): Unreconciled payment receipts cannot be linked to accounting ledger. |

---

## 7. Business Logic & Financial Integrity Rules

### 7.1 Discount Codes & Order Total Reconciliation
* **Discount Code to Percentage Mapping**:
  * Extract numerical tokens from `orders.discount_code`:
    * `SAVE10`, `save10` $\rightarrow 10\%$
    * `WELCOME20`, `Eid20` $\rightarrow 20\%$
    * `FLAT30`, `MEGA30` $\rightarrow 30\%$
    * `EID50`, `FLASH50` $\rightarrow 50\%$
  * If no code present (`NULL`), `discount_pct = 0`.
* **Reconciliation with `orders.order_total`**:
  * Audit Finding: In orders without discount codes, $\sum (\text{qty} \times \text{unit\_price})$ equals `order_total` for 98.7% of orders. Discrepancies ($> 2$ PKR) occur in 2,026 orders due to missing delivery fees or line rounding.
  * *Policy*: For analytical modeling, the atomic source of financial truth is the **order line**.
    $$\text{net\_amount}_{\text{line}} = \text{gross\_amount}_{\text{line}} - \text{discount\_amount}_{\text{line}}$$
    Line item discounts take precedence. If `order_items.discount_amount` is null or zero but the order has a verified promo code, allocate the discount proportionally across order lines.

### 7.2 Split Payments & Primary Payment Method
* Profiling verified that **7,892 orders** involve multiple payment installments (split payments).
* **Policy**:
  1. Set boolean flag on `FactSales`: `is_split_payment = TRUE` if order has $> 1$ payment record.
  2. **Primary Payment Method**: Select the payment method associated with the **largest settled payment amount** for that order. If amounts are equal, break tie using the earliest `payment_date`.

### 7.3 Proportional Shipping Fee Allocation
* Courier charges are billed per shipment/order, whereas analysis is performed at the line item grain. Copying the full shipping fee onto every item line results in massive double-counting.
* **Allocation Formula**:
  $$\text{shipping\_fee\_alloc}_{\text{line}} = \text{order\_fee} \times \frac{\text{line.gross\_amount}}{\sum_{\text{order lines}} \text{gross\_amount}}$$
  * If $\sum \text{gross\_amount} = 0$, split the fee equally across the order's lines.
  * Orders with no shipment record receive `0.00`.
  * *Invariant*: For every completed order, $\sum \text{shipping\_fee\_alloc} = \text{order shipping\_fee}$.

### 7.4 Return Aggregation & Refund Capping
* Return data is aggregated directly onto `FactSales` per order line.
* **Non-Rejected Filtering**: Returns marked `Rejected` (declined) are excluded (`is_returned = FALSE`, `return_count = 0`, `returned_amount = 0.00`).
* **Refund Capping Rule**:
  * Profiling discovered **352 returns** where `refund_amount > line_net_amount`.
  * *Action*: Cap refund amount at the line net purchase value to prevent negative revenue:
    $$\text{returned\_amount} = \min(\text{raw\_refund\_amount}, \text{line.net\_amount})$$
    Set boolean flag `returned_amount_capped = TRUE`.
* **Multiple Returns per Line**:
  * Profiling verified 0 multiple returns per `order_item_id` (max 1 return per line). If multiple returns occur, sum valid refund amounts (capped at net amount) and set `return_count = count(valid_returns)`.
* **Role-Playing Date**:
  * `return_date_key` points to `DimDate` for the return date (`-1` if not returned).

### 7.5 Cancelled Orders with Logistics/Payment Records
* If an order has `order_status = 'Cancelled'`:
  * Returns are invalid: `is_returned = FALSE`, `returned_amount = 0.00`.
  * Financial metrics: Excluded from NMV and Net Revenue (per Rule 9).
  * Line flag: `is_cancelled = TRUE`.
  * If a shipment exists for a cancelled order, set `delivery_status = 'Cancelled'`.

---

## 8. Master Cleaning Rules Catalog (Table-by-Table)

### 8.1 `locations` (650 rows)

| Rule ID | Column | Issue & Detection Logic | Action | Reject Reason Code | Justification & Business Defense |
|---|---|---|:---:|:---:|---|
| `LOC-01` | `city` | Padded spaces, all caps, or all lowercase (`city.str.strip() != city` or uppercase/lowercase). | **FIX** | N/A | Trim whitespace; apply Title Case (e.g. `"KARACHI "` $\rightarrow$ `"Karachi"`). |
| `LOC-02` | `province` | 22 spelling variants (`Sind`, `KP`, `Panjab`) or `NULL` (25 rows). | **FIX / IMPUTE** | N/A | Canonicalize via province vocabulary. If `NULL` and city is known, infer from lookup (e.g. Lahore $\rightarrow$ Punjab); otherwise `'Unknown'`. |
| `LOC-03` | `latitude`, `longitude` | Swapped coordinates (`lat > 40` and `long < 40`). | **FIX** | N/A | Invert coordinates. Pakistan boundaries lie within latitude 23°–37° N, longitude 60°–78° E. |
| `LOC-04` | `population_tier` | Clean classification (`Metro`, `Tier-2`, `Tier-3`). | **FIX** | N/A | Retain. Used directly for delivery SLA thresholding. |

---

### 8.2 `sellers` (420 rows)

| Rule ID | Column | Issue & Detection Logic | Action | Reject Reason Code | Justification & Business Defense |
|---|---|---|:---:|:---:|---|
| `SEL-01` | `seller_name` | Padded whitespace or irregular casing. | **FIX** | N/A | Trim whitespace and apply Title Case. |
| `SEL-02` | `join_date` | Mixed date formats (58 rows) or impossible dates (4 rows). | **FIX / IMPUTE** | N/A | Parse with priority hierarchy. Impossible dates set to `NULL`. |
| `SEL-03` | `seller_tier` | 11 casing variants or `NULL` (22 rows). | **FIX** | N/A | Standardize to `Gold`, `Silver`, `Bronze`; nulls map to `'Unspecified'`. |
| `SEL-04` | `rating` | Ratings outside 1.0–5.0 (zeros or 11.0; 22 rows). | **FIX** | N/A | Set to `NULL`. Ratings represent subjective opinions; never invent or average ratings. |
| `SEL-05` | `city_id` | Missing or foreign key check. | **FIX** | N/A | All 420 match valid cities; missing values set to `'UNKNOWN'`. |

---

### 8.3 `customers` (45,000 rows)

| Rule ID | Column | Issue & Detection Logic | Action | Reject Reason Code | Justification & Business Defense |
|---|---|---|:---:|:---:|---|
| `CUST-01`| `customer_id` | Exact duplicates or multi-account matching on phone/email. | **MERGE / DEDUP** | N/A | Build `customer_id_mapping`. Merge duplicate profiles into golden customer record based on survivorship rules. |
| `CUST-02`| `full_name` | Whitespace padding and irregular casing. | **FIX** | N/A | Strip extra spaces, collapse internal spaces, title-case. |
| `CUST-03`| `phone` | Varied formats (`+92...`, `03...`, dashes, spaces; 41,401 rows). | **FIX / IMPUTE** | N/A | Strip non-digits. Convert `92...` to `0...`. Valid if exactly 11 digits starting with `'03'`; otherwise set to `NULL`. |
| `CUST-04`| `email` | Missing `@` symbol, uppercase characters (1,698 nulls). | **FIX / IMPUTE** | N/A | Lowercase and trim. Set invalid formats lacking `@` to `NULL`. |
| `CUST-05`| `gender` | 9 label variants or nulls (2,199 rows). | **FIX** | N/A | Standardize to `'M'`, `'F'`; missing/unspecified become `'Unknown'`. |
| `CUST-06`| `birth_year` | Outliers $< 1940$ or $> 2010$ (142 rows), or nulls (4,600 rows). | **IMPUTE** | N/A | Set implausible years to `NULL`; customer age band assigned to `'Unknown'`. |
| `CUST-07`| `registration_date`| Mixed formats (6,847), impossible dates (319), future dates (178). | **FIX / IMPUTE** | N/A | Parse via priority engine. Impossible/future dates set to `NULL` and imputed from customer's earliest order date. |

---

### 8.4 `products` (3,200 rows)

| Rule ID | Column | Issue & Detection Logic | Action | Reject Reason Code | Justification & Business Defense |
|---|---|---|:---:|:---:|---|
| `PRD-01` | `category` | 74 spelling/alias variants. | **FIX** | N/A | Standardize into the 12 canonical retail categories. |
| `PRD-02` | `list_price` | Currency strings (`'Rs. 1,200'`; 105 rows). | **FIX** | N/A | Clean via `parse_money` into numeric decimal. |
| `PRD-03` | `list_price` | Negative prices (4 rows) or zero values (4 rows). | **FIX / IMPUTE** | N/A | Negative/zero prices imputed from median category list price or referenced `order_items.unit_price`. |
| `PRD-04` | `cost_price` | Cost exceeds list price (75 rows). | **FLAG** | N/A | Retain raw cost price, but set boolean flag `is_negative_margin_product = TRUE`. |
| `PRD-05` | `cost_price` | Missing values (170 rows). | **IMPUTE** | N/A | Impute using the category's median cost-to-list ratio: `list_price * median_cost_ratio`. Flag `cost_imputed = TRUE`. |
| `PRD-06` | `weight_kg` | Negative values (10 rows) or extreme outliers (8 rows). | **FIX / FLAG** | N/A | Negative weights multiplied by `-1` or set to median subcategory weight. Outliers retained and flagged. |
| `PRD-07` | `product_id` | Near-identical listings across sellers (125 rows). | **RESOLVE** | N/A | Retain listing `product_id`, assign normalized `master_product_id` for consolidated catalog reporting. |

---

### 8.5 `orders` (163,200 rows)

| Rule ID | Column | Issue & Detection Logic | Action | Reject Reason Code | Justification & Business Defense |
|---|---|---|:---:|:---:|---|
| `ORD-01` | `order_id` | Exact full-row duplicate records (3,200 rows). | **DROP-AS-DUPLICATE**| N/A | Drop 3,200 duplicate rows; log count to audit log. Invariant maintained. |
| `ORD-02` | `order_date` | Mixed date formats (24,443 rows). | **FIX** | N/A | Parse using day-first priority engine. |
| `ORD-03` | `order_date` | Impossible calendar dates (1,150 rows). | **FIX / QUARANTINE** | `INVALID_ORDER_DATE` | Cross-repair using `shipping.shipped_date` or `payments.payment_date`. If both unresolvable, quarantine to reject table. |
| `ORD-04` | `order_date` | Future dates $> 2025-06-30$ (491 rows). | **QUARANTINE** | `FUTURE_ORDER_DATE` | Order timestamps in future months are un-auditable phantom transactions; route to reject table. |
| `ORD-05` | `customer_id` | Orphan customer IDs not in customer dimension (330 rows). | **FIX & FLAG** | N/A | Map to `customer_key = -1` (`Unknown Customer`) and flag `is_orphan_customer = TRUE`. Retains legitimate revenue. |
| `ORD-06` | `order_status` | 20 label variants (`Delivered`, `DELIVERD`, `Complete`, etc.). | **FIX** | N/A | Standardize to 4 canonical statuses: `Delivered`, `Cancelled`, `In Transit`, `Returned`. |
| `ORD-07` | `order_total` | Currency formatted strings (`'Rs. 1,200'`; 4,028 rows). | **FIX** | N/A | Parse via `parse_money`. |
| `ORD-08` | `order_total` | Zero (177) or negative (169) order totals. | **FIX** | N/A | Rebuild order total by summing line item gross minus discount amounts from `order_items`. |
| `ORD-09` | `channel` | 12 label variants (`App`, `APP`, `Mobile App`, `Web`, etc.). | **FIX** | N/A | Standardize to `App`, `Web`, `Mobile Web`. |
| `ORD-10` | `ship_city_id` | Missing destination cities (6,516 rows). | **FIX** | N/A | Map to `location_key = -1` (`Unknown Location`). |

---

### 8.6 `order_items` (315,143 rows)

| Rule ID | Column | Issue & Detection Logic | Action | Reject Reason Code | Justification & Business Defense |
|---|---|---|:---:|:---:|---|
| `OIT-01` | `quantity` | Non-numeric text words (`'two'`, `'five'`; 965 rows). | **FIX** | N/A | Convert textual numbers to integers (`'two'` $\rightarrow 2$). Unparseable words quarantined as `INVALID_QUANTITY`. |
| `OIT-02` | `quantity` | Negative purchase quantities ($\le 0$; 307 rows). | **QUARANTINE** | `INVALID_QUANTITY_NEGATIVE` | Negative purchases corrupt order quantity sums; quarantine raw payload. |
| `OIT-03` | `quantity` | Extreme bulk quantities ($> 20$; 641 rows). | **FLAG** | N/A | Retain integer quantity, flag `is_bulk_quantity = TRUE`. |
| `OIT-04` | `unit_price` | Currency strings (`'Rs. 1,200'`; 7,998 rows). | **FIX** | N/A | Clean via `parse_money`. |
| `OIT-05` | `unit_price` | Negative (316) or zero (331) prices. | **FIX / IMPUTE** | N/A | Impute price from matched product's catalog `list_price`. Flag `price_imputed = TRUE`. |
| `OIT-06` | `product_id` | Orphan product SKUs (932 rows). | **FIX & FLAG** | N/A | Map to `product_key = -1` (`Unknown Product`), retain line item and revenue, flag `is_orphan_product = TRUE`. |
| `OIT-07` | `discount_amount`| Discount exceeds line gross value (1,586 rows). | **FIX** | N/A | Cap discount at line gross value: `discount_amount = gross_amount`. Prevents negative line values. |
| `OIT-08` | `discount_amount`| Missing discount values (31,567 rows). | **FIX** | N/A | If order has promo code, compute `gross_amount * discount_pct`; otherwise set to `0.00`. |

---

### 8.7 `payments` (168,111 rows)

| Rule ID | Column | Issue & Detection Logic | Action | Reject Reason Code | Justification & Business Defense |
|---|---|---|:---:|:---:|---|
| `PAY-01` | `payment_id` | Exact full-row duplicate records (3,296 rows). | **DROP-AS-DUPLICATE**| N/A | Deduplicate and drop exact identical rows; log count to audit log. |
| `PAY-02` | `amount` | Negative amounts (671 rows) or zero values (165 rows). | **QUARANTINE** | `INVALID_PAYMENT_AMOUNT` | Negative settlement entries corrupt cash reconciliation; route to reject table. |
| `PAY-03` | `payment_date`| Mixed formats (23,977), impossible dates (1,083), missing (5,017).| **FIX / IMPUTE** | N/A | Parse via priority engine. Missing/impossible dates imputed from parent `order_date`. |
| `PAY-04` | `payment_method`| 22 label variants. | **FIX** | N/A | Map to `COD`, `Card`, `JazzCash`, `EasyPaisa`, `Bank Transfer`. |
| `PAY-05` | `payment_status`| 17 label variants. | **FIX** | N/A | Map to `Paid`, `Pending`, `Refunded`, `Cancelled`, `Failed`. |
| `PAY-06` | `order_id` | Split payment orders (7,892 orders). | **AGGREGATE** | N/A | Sum payments per order; determine primary payment method by largest paid transaction; set `is_split_payment = TRUE`. |

---

### 8.8 `shipping` (151,228 rows)

| Rule ID | Column | Issue & Detection Logic | Action | Reject Reason Code | Justification & Business Defense |
|---|---|---|:---:|:---:|---|
| `SHP-01` | `courier` | 22 label variants (`TCS`, `t.c.s`, `Trax`, etc.). | **FIX** | N/A | Standardize to 6 canonical couriers. |
| `SHP-02` | `delivery_status`| 15 label variants. | **FIX** | N/A | Standardize to `Delivered`, `In Transit`, `Returned to Seller`. |
| `SHP-03` | `shipped_date` | Dispatched before order placement (`shipped_date < order_date`; 379 rows). | **FIX & FLAG** | N/A | Realign: set `shipped_date = order_date`, flag `shipping_date_repaired = TRUE`. |
| `SHP-04` | `delivered_date`| Delivered before shipped date (`delivered_date < shipped_date`; 1,079 rows) or before order date (1,247 rows). | **FIX & FLAG** | N/A | Realign: set `delivered_date = shipped_date + 1 day`, flag `delivery_date_repaired = TRUE`. |
| `SHP-05` | `delivered_date`| Status says Delivered but date is missing (11,598 rows). | **IMPUTE & FLAG**| N/A | Impute `delivered_date = shipped_date + SLA_days` based on destination tier (Metro 3, Tier-2 4, Tier-3 6 days). Flag `delivery_date_imputed = TRUE`. |
| `SHP-06` | `shipping_fee` | Negative (159) or extreme outlier (166) fees. | **FIX / IMPUTE** | N/A | Impute from median shipping fee of destination tier. Flag `shipping_fee_imputed = TRUE`. |

---

### 8.9 `returns` (16,048 rows)

| Rule ID | Column | Issue & Detection Logic | Action | Reject Reason Code | Justification & Business Defense |
|---|---|---|:---:|:---:|---|
| `RET-01` | `order_item_id` | Orphan reference not found in `order_items` (139 rows). | **QUARANTINE** | `ORPHAN_ORDER_ITEM_RETURN` | A return cannot be processed without linking to an authentic purchase item; quarantine to reject table. |
| `RET-02` | `refund_amount` | Refund exceeds line net amount (`refund > line_net`; 352 rows). | **FIX & FLAG** | N/A | Cap refund amount: `returned_amount = line_net_amount`. Set `returned_amount_capped = TRUE`. Prevents negative revenue. |
| `RET-03` | `return_status` | Status = `Rejected` (1,297 rows). | **FILTER / EXCLUDE**| N/A | Exclude from refund totals. Rejected returns are not valid returns (`is_returned = FALSE`, `returned_amount = 0.00`). |
| `RET-04` | `return_date` | Return date earlier than order date (153 rows). | **FIX & FLAG** | N/A | Realign: set `return_date = order_date + 7 days`, flag `return_date_repaired = TRUE`. |
| `RET-05` | `return_reason`| 38 text variants or missing (2,390 rows). | **FIX** | N/A | Canonicalize into 9 standard return reasons; missing becomes `'Unknown'`. |
