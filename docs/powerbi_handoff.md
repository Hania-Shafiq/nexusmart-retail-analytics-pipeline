# NexusMart Power BI Warehouse Handoff Documentation

**Generated:** 2026-10-07  
**Author:** NexusMart Data Engineering Team  
**Target Audience:** Power BI Developers, Data Architects, Analytics Engineers  

---

## 1. SCHEMA

```sql
select table_name, column_name, data_type
    from information_schema.columns
    where table_schema='dw'
      and table_name in ('fact_sales','dim_date','dim_customer','dim_product','dim_seller','dim_location')
    order by table_name, ordinal_position;
```

| table_name   | column_name            | data_type                |
| ------------ | ---------------------- | ------------------------ |
| dim_customer | customer_key           | integer                  |
| dim_customer | customer_id            | character varying        |
| dim_customer | full_name              | character varying        |
| dim_customer | email                  | character varying        |
| dim_customer | phone                  | character varying        |
| dim_customer | gender                 | character varying        |
| dim_customer | age_band               | character varying        |
| dim_customer | registration_date      | date                     |
| dim_customer | home_city              | character varying        |
| dim_customer | home_province          | character varying        |
| dim_customer | home_region            | character varying        |
| dim_customer | rfm_segment            | character varying        |
| dim_customer | first_order_date       | date                     |
| dim_customer | last_order_date        | date                     |
| dim_customer | cohort_month           | character varying        |
| dim_customer | lifetime_orders        | integer                  |
| dim_customer | lifetime_value         | numeric                  |
| dim_customer | rfm_r                  | integer                  |
| dim_customer | rfm_f                  | integer                  |
| dim_customer | rfm_m                  | integer                  |
| dim_date     | date_key               | integer                  |
| dim_date     | full_date              | date                     |
| dim_date     | year                   | integer                  |
| dim_date     | quarter                | integer                  |
| dim_date     | month                  | integer                  |
| dim_date     | month_name             | character varying        |
| dim_date     | year_month             | character varying        |
| dim_date     | week                   | integer                  |
| dim_date     | day_of_month           | integer                  |
| dim_date     | day_name               | character varying        |
| dim_date     | is_weekend             | boolean                  |
| dim_date     | is_holiday             | boolean                  |
| dim_date     | holiday_name           | character varying        |
| dim_date     | is_ramadan             | boolean                  |
| dim_date     | is_pre_eid_week        | boolean                  |
| dim_date     | shopping_event         | character varying        |
| dim_location | location_key           | integer                  |
| dim_location | city_id                | character varying        |
| dim_location | city                   | character varying        |
| dim_location | province               | character varying        |
| dim_location | region                 | character varying        |
| dim_location | tier                   | character varying        |
| dim_location | latitude               | numeric                  |
| dim_location | longitude              | numeric                  |
| dim_product  | product_key            | integer                  |
| dim_product  | product_id             | character varying        |
| dim_product  | master_product_id      | character varying        |
| dim_product  | product_name           | character varying        |
| dim_product  | category               | character varying        |
| dim_product  | sub_category           | character varying        |
| dim_product  | brand                  | character varying        |
| dim_product  | list_price             | numeric                  |
| dim_product  | cost_price             | numeric                  |
| dim_product  | weight_kg              | numeric                  |
| dim_seller   | seller_key             | integer                  |
| dim_seller   | seller_id              | character varying        |
| dim_seller   | seller_name            | character varying        |
| dim_seller   | seller_tier            | character varying        |
| dim_seller   | join_date              | date                     |
| dim_seller   | rating                 | numeric                  |
| dim_seller   | rating_band            | character varying        |
| dim_seller   | seller_city            | character varying        |
| dim_seller   | seller_province        | character varying        |
| dim_seller   | seller_region          | character varying        |
| dim_seller   | seller_quality_score   | numeric                  |
| dim_seller   | seller_quality_band    | character varying        |
| fact_sales   | sales_key              | bigint                   |
| fact_sales   | order_item_id          | character varying        |
| fact_sales   | order_id               | character varying        |
| fact_sales   | date_key               | integer                  |
| fact_sales   | customer_key           | integer                  |
| fact_sales   | product_key            | integer                  |
| fact_sales   | seller_key             | integer                  |
| fact_sales   | location_key           | integer                  |
| fact_sales   | return_date_key        | integer                  |
| fact_sales   | delivered_date_key     | integer                  |
| fact_sales   | quantity               | integer                  |
| fact_sales   | unit_price             | numeric                  |
| fact_sales   | gross_amount           | numeric                  |
| fact_sales   | discount_amount        | numeric                  |
| fact_sales   | net_amount             | numeric                  |
| fact_sales   | cost_amount            | numeric                  |
| fact_sales   | shipping_fee_alloc     | numeric                  |
| fact_sales   | return_count           | integer                  |
| fact_sales   | returned_amount        | numeric                  |
| fact_sales   | returned_amount_capped | boolean                  |
| fact_sales   | is_returned            | boolean                  |
| fact_sales   | return_reason          | character varying        |
| fact_sales   | return_status          | character varying        |
| fact_sales   | days_to_return         | integer                  |
| fact_sales   | is_delivered           | boolean                  |
| fact_sales   | is_cancelled           | boolean                  |
| fact_sales   | is_in_transit          | boolean                  |
| fact_sales   | is_on_time             | boolean                  |
| fact_sales   | shipping_days          | integer                  |
| fact_sales   | discount_pct           | integer                  |
| fact_sales   | discount_band          | character varying        |
| fact_sales   | order_status           | character varying        |
| fact_sales   | payment_method         | character varying        |
| fact_sales   | channel                | character varying        |
| fact_sales   | _loaded_at             | timestamp with time zone |


---

## 2. SAMPLE ROWS

### `dw.dim_date` (Limit 3)

```sql
select * from dw.dim_date limit 3;
```

| date_key | full_date  | year | quarter | month | month_name | year_month | week | day_of_month | day_name | is_weekend | is_holiday | holiday_name | is_ramadan | is_pre_eid_week | shopping_event |
| -------- | ---------- | ---- | ------- | ----- | ---------- | ---------- | ---- | ------------ | -------- | ---------- | ---------- | ------------ | ---------- | --------------- | -------------- |
| -1       | 1900-01-01 | 1900 | 1       | 1     | Unknown    | 1900-01    | 1    | 1            | Unknown  | False      | False      |              | False      | False           | None           |
| 20240112 | 2024-01-12 | 2024 | 1       | 1     | January    | 2024-01    | 2    | 12           | Friday   | False      | False      |              | False      | False           | None           |
| 20240113 | 2024-01-13 | 2024 | 1       | 1     | January    | 2024-01    | 2    | 13           | Saturday | True       | False      |              | False      | False           | None           |


### `dw.dim_customer` (Limit 3)

```sql
select * from dw.dim_customer limit 3;
```

| customer_key | customer_id | full_name  | email                    | phone        | gender | age_band | registration_date | home_city | home_province | home_region | rfm_segment         | first_order_date | last_order_date | cohort_month | lifetime_orders | lifetime_value | rfm_r | rfm_f | rfm_m |
| ------------ | ----------- | ---------- | ------------------------ | ------------ | ------ | -------- | ----------------- | --------- | ------------- | ----------- | ------------------- | ---------------- | --------------- | ------------ | --------------- | -------------- | ----- | ----- | ----- |
| 387          | C000284     | Saad Rizvi | saad.rizvi8912@gmail.com |              | M      | 25-34    | 2024-09-25        | Unknown   | Unknown       | Unknown     | No Completed Orders |                  |                 |              | 0               | 0.00           |       |       |       |
| 683          | C000583     | Saad Mirza | saad.mirza9017@gmail.com |              | M      | 35-49    | 2024-04-02        | Lahore    | Punjab        | Central     | No Completed Orders |                  |                 |              | 0               | 0.00           |       |       |       |
| 1091         | C000990     | Ali Malik  |                          | 923282121380 | M      | 35-49    | 2024-01-18        | Karachi   | Sindh         | South       | No Completed Orders |                  |                 |              | 0               | 0.00           |       |       |       |


### `dw.dim_product` (Limit 3)

```sql
select * from dw.dim_product limit 3;
```

| product_key | product_id | master_product_id | product_name         | category | sub_category       | brand   | list_price | cost_price | weight_kg |
| ----------- | ---------- | ----------------- | -------------------- | -------- | ------------------ | ------- | ---------- | ---------- | --------- |
| -1          | UNKNOWN    | UNKNOWN           | Unknown Product      | Unknown  | Unknown            | Unknown | 0.00       | 0.00       |           |
| 305         | P00303     | P00303            | Generic Hoodie W28   | Fashion  | Fashion Basics     | Generic | 880.00     | 499.00     | 0.44      |
| 2179        | P02178     | P02178            | Orion Dates 1kg X748 | Grocery  | Grocery Essentials | Orion   | 810.00     | 720.00     | 1.66      |


### `dw.dim_seller` (Limit 3)

```sql
select * from dw.dim_seller limit 3;
```

| seller_key | seller_id | seller_name    | seller_tier | join_date  | rating | rating_band | seller_city | seller_province | seller_region | seller_quality_score | seller_quality_band |
| ---------- | --------- | -------------- | ----------- | ---------- | ------ | ----------- | ----------- | --------------- | ------------- | -------------------- | ------------------- |
| 109        | S0109     | Pak Hub 77     | Silver      | 2023-03-16 | 3.20   | Average     | Karachi     | Sindh           | South         | 63.31                | Good                |
| 16         | S0016     | Smart Store 89 | Gold        | 2022-10-03 | 4.30   | Good        | Sukkur      | Sindh           | South         | 62.54                | Good                |
| 28         | S0028     | Smart Mart 7   | Bronze      | 2021-08-13 | 4.70   | Top Rated   | Sialkot     | Punjab          | Central       | 58.63                | Good                |


### `dw.dim_location` (Limit 3)

```sql
select * from dw.dim_location limit 3;
```

| location_key | city_id | city         | province           | region  | tier   | latitude  | longitude |
| ------------ | ------- | ------------ | ------------------ | ------- | ------ | --------- | --------- |
| -1           | UNKNOWN | Unknown City | Unknown            | Unknown | Tier-3 |           |           |
| 1            | 309     | Shahrah      | Punjab             | Central | Tier-3 | 31.707700 | 73.169200 |
| 10           | 8       | Saraijand    | Khyber Pakhtunkhwa | North   | Tier-3 | 32.461100 | 72.638100 |


### `dw.fact_sales` (Limit 3)

```sql
select * from dw.fact_sales limit 3;
```

| sales_key | order_item_id | order_id | date_key | customer_key | product_key | seller_key | location_key | return_date_key | delivered_date_key | quantity | unit_price | gross_amount | discount_amount | net_amount | cost_amount | shipping_fee_alloc | return_count | returned_amount | returned_amount_capped | is_returned | return_reason | return_status | days_to_return | is_delivered | is_cancelled | is_in_transit | is_on_time | shipping_days | discount_pct | discount_band | order_status | payment_method | channel    | _loaded_at                       |
| --------- | ------------- | -------- | -------- | ------------ | ----------- | ---------- | ------------ | --------------- | ------------------ | -------- | ---------- | ------------ | --------------- | ---------- | ----------- | ------------------ | ------------ | --------------- | ---------------------- | ----------- | ------------- | ------------- | -------------- | ------------ | ------------ | ------------- | ---------- | ------------- | ------------ | ------------- | ------------ | -------------- | ---------- | -------------------------------- |
| 153094    | OI00257770    | O0131233 | 20250411 | 16930        | 140         | 353        | 451          | -1              | 20250413           | 1        | 540.00     | 540.00       | 0.00            | 540.00     | 311.00      | 41.25              | 0            | 0.00            | False                  | False       |               |               |                | True         | False        | False         | True       | 1             | 0            | 0%            | Delivered    | COD            | Mobile Web | 2026-10-07 05:52:33.565280+00:00 |
| 153095    | OI00257771    | O0131233 | 20250411 | 16930        | 2851        | 223        | 451          | -1              | 20250413           | 1        | 3073.00    | 3073.00      | 0.00            | 3073.00    | 1808.00     | 234.75             | 0            | 0.00            | False                  | False       |               |               |                | True         | False        | False         | True       | 1             | 0            | 0%            | Delivered    | COD            | Mobile Web | 2026-10-07 05:52:33.565280+00:00 |
| 133642    | OI00257780    | O0131239 | 20250411 | 15090        | 105         | 174        | 435          | -1              | 20250415           | 1        | 2357.00    | 2357.00      | 0.00            | 2357.00    | 1185.00     | 147.13             | 0            | 0.00            | False                  | False       |               |               |                | True         | False        | False         | True       | 3             | 0            | 0%            | Delivered    | EasyPaisa      | Web        | 2026-10-07 05:52:33.565280+00:00 |


### `dw.dim_date` (Unknown Member `date_key = -1`)

```sql
select * from dw.dim_date where date_key = -1;
```

| date_key | full_date  | year | quarter | month | month_name | year_month | week | day_of_month | day_name | is_weekend | is_holiday | holiday_name | is_ramadan | is_pre_eid_week | shopping_event |
| -------- | ---------- | ---- | ------- | ----- | ---------- | ---------- | ---- | ------------ | -------- | ---------- | ---------- | ------------ | ---------- | --------------- | -------------- |
| -1       | 1900-01-01 | 1900 | 1       | 1     | Unknown    | 1900-01    | 1    | 1            | Unknown  | False      | False      |              | False      | False           | None           |


### `dw.dim_date` Bounds (`date_key <> -1`)

```sql
select min(full_date), max(full_date), count(*), count(distinct full_date) from dw.dim_date where date_key <> -1;
```

| min        | max        | count | count |
| ---------- | ---------- | ----- | ----- |
| 2024-01-01 | 2025-12-31 | 731   | 731   |




---

## 3. ROW COUNTS

| table_name      | row_count |
| --------------- | --------- |
| dw.dim_date     | 732       |
| dw.dim_customer | 42445     |
| dw.dim_product  | 3201      |
| dw.dim_seller   | 421       |
| dw.dim_location | 651       |
| dw.fact_sales   | 314920    |


---

## 4. FLAG AND NULL PROFILE OF dw.fact_sales

#### Flag Distribution: `is_cancelled`

```sql
SELECT is_cancelled, COUNT(*) AS cnt FROM dw.fact_sales GROUP BY is_cancelled ORDER BY is_cancelled NULLS LAST;
```

| is_cancelled | count  |
| ------------ | ------ |
| False        | 286148 |
| True         | 28772  |


#### Flag Distribution: `is_returned`

```sql
SELECT is_returned, COUNT(*) AS cnt FROM dw.fact_sales GROUP BY is_returned ORDER BY is_returned NULLS LAST;
```

| is_returned | count  |
| ----------- | ------ |
| False       | 300325 |
| True        | 14595  |


#### Flag Distribution: `is_in_transit`

```sql
SELECT is_in_transit, COUNT(*) AS cnt FROM dw.fact_sales GROUP BY is_in_transit ORDER BY is_in_transit NULLS LAST;
```

| is_in_transit | count  |
| ------------- | ------ |
| False         | 312227 |
| True          | 2693   |


#### Flag Distribution: `is_on_time`

```sql
SELECT is_on_time, COUNT(*) AS cnt FROM dw.fact_sales GROUP BY is_on_time ORDER BY is_on_time NULLS LAST;
```

| is_on_time | count  |
| ---------- | ------ |
| False      | 56190  |
| True       | 214295 |
|            | 44435  |


#### Null Counts in `dw.fact_sales`

```sql
SELECT
    COUNT(*) FILTER (WHERE shipping_days IS NULL) AS shipping_days_nulls,
    COUNT(*) FILTER (WHERE days_to_return IS NULL) AS days_to_return_nulls,
    COUNT(*) FILTER (WHERE return_date_key IS NULL) AS return_date_key_nulls,
    COUNT(*) FILTER (WHERE delivered_date_key IS NULL) AS delivered_date_key_nulls,
    COUNT(*) FILTER (WHERE cost_amount IS NULL) AS cost_amount_nulls,
    COUNT(*) FILTER (WHERE shipping_fee_alloc IS NULL) AS shipping_fee_alloc_nulls,
    COUNT(*) FILTER (WHERE returned_amount IS NULL) AS returned_amount_nulls
FROM dw.fact_sales;
```

| column_name        | null_count |
| ------------------ | ---------- |
| shipping_days      | 44435      |
| days_to_return     | 300453     |
| return_date_key    | 0          |
| delivered_date_key | 32284      |
| cost_amount        | 0          |
| shipping_fee_alloc | 0          |
| returned_amount    | 0          |


#### Integrity Check Invariants

| check_description                                                                    | observed_count | sql_query                                                                                                                                                                                                                                                                                                                                                                         |
| ------------------------------------------------------------------------------------ | -------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Count of rows where is_returned is true and is_cancelled is true                     | 0              | SELECT COUNT(*) FROM dw.fact_sales WHERE is_returned IS TRUE AND is_cancelled IS TRUE;                                                                                                                                                                                                                                                                                            |
| Count of rows where is_on_time is not null and (is_cancelled or is_in_transit)       | 0              | SELECT COUNT(*) FROM dw.fact_sales WHERE is_on_time IS NOT NULL AND (is_cancelled IS TRUE OR is_in_transit IS TRUE);                                                                                                                                                                                                                                                              |
| Count of rows where shipping_fee_alloc > 0 and is_cancelled is true                  | 11619          | SELECT COUNT(*) FROM dw.fact_sales WHERE shipping_fee_alloc > 0 AND is_cancelled IS TRUE;                                                                                                                                                                                                                                                                                         |
| Count of rows where returned_amount > 0 and is_returned is false                     | 0              | SELECT COUNT(*) FROM dw.fact_sales WHERE returned_amount > 0 AND is_returned IS FALSE;                                                                                                                                                                                                                                                                                            |
| Count of rows where returned_amount = 0 and is_returned is true                      | 0              | SELECT COUNT(*) FROM dw.fact_sales WHERE returned_amount = 0 AND is_returned IS TRUE;                                                                                                                                                                                                                                                                                             |
| Count of orders (distinct order_id) that have BOTH cancelled and non-cancelled lines | 0              | WITH order_line_flags AS (              SELECT order_id,                      BOOL_OR(is_cancelled) AS has_cancelled,                      BOOL_OR(NOT is_cancelled) AS has_non_cancelled              FROM dw.fact_sales              GROUP BY order_id          )          SELECT COUNT(*)           FROM order_line_flags           WHERE has_cancelled AND has_non_cancelled; |




---

## 5. REFERENCE KPI VALUES (no filters)

| kpi_name                         | reference_value | unit      | exact_sql                                                                                                                                                                                                          |
| -------------------------------- | --------------- | --------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| NMV (Net Merchandise Value)      | 1196864137.45   | PKR       | SELECT ROUND(SUM(net_amount)::numeric, 2) FROM dw.fact_sales WHERE is_cancelled = FALSE;                                                                                                                           |
| Refunds                          | 57449368.17     | PKR       | SELECT ROUND(SUM(returned_amount)::numeric, 2) FROM dw.fact_sales WHERE is_cancelled = FALSE;                                                                                                                      |
| Net Revenue                      | 1139414769.28   | PKR       | SELECT ROUND((SUM(net_amount) - SUM(returned_amount))::numeric, 2) FROM dw.fact_sales WHERE is_cancelled = FALSE;                                                                                                  |
| Orders (Non-cancelled)           | 145298          | Orders    | SELECT COUNT(DISTINCT order_id) FROM dw.fact_sales WHERE is_cancelled = FALSE;                                                                                                                                     |
| AOV (Average Order Value)        | 8237.31         | PKR       | SELECT ROUND((SUM(net_amount)::numeric / NULLIF(COUNT(DISTINCT order_id), 0))::numeric, 2) FROM dw.fact_sales WHERE is_cancelled = FALSE;                                                                          |
| Cancellation Rate                | 9.13            | %         | SELECT ROUND((COUNT(DISTINCT CASE WHEN is_cancelled THEN order_id END)::numeric / NULLIF(COUNT(DISTINCT order_id), 0) * 100)::numeric, 2) FROM dw.fact_sales;                                                      |
| Return Rate                      | 5.15            | %         | SELECT ROUND((COUNT(CASE WHEN is_returned THEN 1 END)::numeric / NULLIF(COUNT(CASE WHEN is_delivered THEN 1 END), 0) * 100)::numeric, 2) FROM dw.fact_sales;                                                       |
| COGS of kept lines               | 857188593.95    | PKR       | SELECT ROUND(SUM(cost_amount)::numeric, 2) FROM dw.fact_sales WHERE is_cancelled = FALSE AND is_returned = FALSE;                                                                                                  |
| Margin (Net Revenue - COGS kept) | 282226175.33    | PKR       | SELECT ROUND(((SUM(CASE WHEN NOT is_cancelled THEN net_amount - returned_amount ELSE 0 END)) - (SUM(CASE WHEN NOT is_cancelled AND NOT is_returned THEN cost_amount ELSE 0 END)))::numeric, 2) FROM dw.fact_sales; |
| Courier Cost                     | 78849647.62     | PKR       | SELECT ROUND(SUM(shipping_fee_alloc)::numeric, 2) FROM dw.fact_sales WHERE is_cancelled = FALSE;                                                                                                                   |
| On-Time Rate                     | 75.60           | %         | SELECT ROUND((COUNT(CASE WHEN is_delivered AND is_on_time THEN 1 END)::numeric / NULLIF(COUNT(CASE WHEN is_delivered THEN 1 END), 0) * 100)::numeric, 2) FROM dw.fact_sales;                                       |
| Average Shipping Days            | 3.53            | Days      | SELECT ROUND(AVG(shipping_days)::numeric, 2) FROM dw.fact_sales WHERE is_delivered = TRUE;                                                                                                                         |
| Units Sold                       | 469327          | Units     | SELECT SUM(quantity) FROM dw.fact_sales WHERE is_cancelled = FALSE;                                                                                                                                                |
| Active Customers                 | 31487           | Customers | SELECT COUNT(DISTINCT customer_key) FROM dw.fact_sales WHERE is_cancelled = FALSE AND customer_key <> -1;                                                                                                          |


---

## 6. DISTINCT VALUES

#### Distinct Values: `dw.dim_product.category`

```sql
SELECT category, COUNT(*) FROM dw.dim_product GROUP BY category ORDER BY COUNT(*) DESC, category NULLS LAST LIMIT 30;
```

| category               | count |
| ---------------------- | ----- |
| Fashion                | 529   |
| Mobile & Accessories   | 423   |
| Home & Kitchen         | 400   |
| Electronics            | 320   |
| Beauty & Personal Care | 287   |
| Footwear               | 239   |
| Sports & Outdoors      | 212   |
| Grocery                | 183   |
| Health & Wellness      | 169   |
| Books & Stationery     | 160   |
| Toys & Games           | 151   |
| Automotive             | 127   |
| Unknown                | 1     |


#### Distinct Values: `dw.dim_product.sub_category`

```sql
SELECT sub_category, COUNT(*) FROM dw.dim_product GROUP BY sub_category ORDER BY COUNT(*) DESC, sub_category NULLS LAST LIMIT 30;
```

| sub_category           | count |
| ---------------------- | ----- |
| Fashion Essentials     | 211   |
| Mobile Essentials      | 189   |
| Fashion Basics         | 166   |
| Home Essentials        | 159   |
| Fashion Premium        | 152   |
| Electronics Essentials | 143   |
| Home Premium           | 132   |
| Beauty Essentials      | 121   |
| Mobile Premium         | 118   |
| Mobile Basics          | 116   |
| Footwear Essentials    | 109   |
| Home Basics            | 109   |
| Sports Essentials      | 100   |
| Beauty Basics          | 92    |
| Electronics Premium    | 89    |
| Electronics Basics     | 88    |
| Beauty Premium         | 74    |
| Health Essentials      | 74    |
| Footwear Premium       | 71    |
| Toys Essentials        | 69    |
| Books Essentials       | 65    |
| Grocery Basics         | 65    |
| Grocery Essentials     | 60    |
| Footwear Basics        | 59    |
| Sports Basics          | 59    |
| Grocery Premium        | 58    |
| Sports Premium         | 53    |
| Automotive Essentials  | 50    |
| Books Premium          | 50    |
| Health Basics          | 48    |


#### Distinct Values: `dw.dim_location.region`

```sql
SELECT region, COUNT(*) FROM dw.dim_location GROUP BY region ORDER BY COUNT(*) DESC, region NULLS LAST LIMIT 30;
```

| region  | count |
| ------- | ----- |
| Central | 300   |
| South   | 212   |
| North   | 138   |
| Unknown | 1     |


#### Distinct Values: `dw.dim_location.province`

```sql
SELECT province, COUNT(*) FROM dw.dim_location GROUP BY province ORDER BY COUNT(*) DESC, province NULLS LAST LIMIT 30;
```

| province                    | count |
| --------------------------- | ----- |
| Punjab                      | 291   |
| Sindh                       | 150   |
| Khyber Pakhtunkhwa          | 98    |
| Balochistan                 | 56    |
| Unknown                     | 24    |
| Gilgit-Baltistan            | 16    |
| Azad Kashmir                | 15    |
| Islamabad Capital Territory | 1     |


#### Distinct Values: `dw.dim_location.tier`

```sql
SELECT tier, COUNT(*) FROM dw.dim_location GROUP BY tier ORDER BY COUNT(*) DESC, tier NULLS LAST LIMIT 30;
```

| tier   | count |
| ------ | ----- |
| Tier-3 | 635   |
| Tier-2 | 10    |
| Metro  | 6     |


#### Distinct Values: `dw.dim_seller.seller_tier`

```sql
SELECT seller_tier, COUNT(*) FROM dw.dim_seller GROUP BY seller_tier ORDER BY COUNT(*) DESC, seller_tier NULLS LAST LIMIT 30;
```

| seller_tier | count |
| ----------- | ----- |
| Bronze      | 259   |
| Silver      | 99    |
| Gold        | 40    |
| Unspecified | 23    |


#### Distinct Values: `dw.dim_seller.seller_quality_band`

```sql
SELECT seller_quality_band, COUNT(*) FROM dw.dim_seller GROUP BY seller_quality_band ORDER BY COUNT(*) DESC, seller_quality_band NULLS LAST LIMIT 30;
```

| seller_quality_band | count |
| ------------------- | ----- |
| Good                | 220   |
| Excellent           | 122   |
| Fair                | 50    |
| Insufficient data   | 28    |
| Unknown             | 1     |


#### Distinct Values: `dw.dim_customer.rfm_segment`

```sql
SELECT rfm_segment, COUNT(*) FROM dw.dim_customer GROUP BY rfm_segment ORDER BY COUNT(*) DESC, rfm_segment NULLS LAST LIMIT 30;
```

| rfm_segment         | count |
| ------------------- | ----- |
| No Completed Orders | 10957 |
| Hibernating         | 9481  |
| Champions           | 6230  |
| Potential Loyalist  | 4429  |
| Needs Attention     | 4423  |
| Loyal               | 3300  |
| At Risk             | 2296  |
| New Customers       | 1328  |
| Unknown             | 1     |


#### Distinct Values: `dw.dim_customer.age_band`

```sql
SELECT age_band, COUNT(*) FROM dw.dim_customer GROUP BY age_band ORDER BY COUNT(*) DESC, age_band NULLS LAST LIMIT 30;
```

| age_band | count |
| -------- | ----- |
| 25-34    | 15755 |
| 35-49    | 13229 |
| 18-24    | 6082  |
| Unknown  | 4216  |
| <18      | 2258  |
| 50+      | 905   |


#### Distinct Values: `dw.dim_customer.cohort_month`

```sql
SELECT cohort_month, COUNT(*) FROM dw.dim_customer GROUP BY cohort_month ORDER BY COUNT(*) DESC, cohort_month NULLS LAST LIMIT 30;
```

| cohort_month | count |
| ------------ | ----- |
|              | 10958 |
| 2024-01      | 4280  |
| 2024-03      | 3449  |
| 2024-02      | 3206  |
| 2024-04      | 3095  |
| 2024-06      | 2149  |
| 2024-05      | 2004  |
| 2024-08      | 1691  |
| 2024-07      | 1605  |
| 2024-09      | 1429  |
| 2024-11      | 1285  |
| 2024-10      | 1131  |
| 2025-03      | 1110  |
| 2024-12      | 1086  |
| 2025-01      | 902   |
| 2025-02      | 780   |
| 2025-05      | 721   |
| 2025-06      | 719   |
| 2025-04      | 618   |
| 1900-01      | 227   |


#### Distinct Values: `dw.fact_sales.discount_band`

```sql
SELECT discount_band, COUNT(*) FROM dw.fact_sales GROUP BY discount_band ORDER BY COUNT(*) DESC, discount_band NULLS LAST LIMIT 30;
```

| discount_band | count  |
| ------------- | ------ |
| 0%            | 212854 |
| 11-20%        | 31427  |
| 1-10%         | 26870  |
| >30%          | 23604  |
| 21-30%        | 20165  |


#### Distinct Values: `dw.fact_sales.payment_method`

```sql
SELECT payment_method, COUNT(*) FROM dw.fact_sales GROUP BY payment_method ORDER BY COUNT(*) DESC, payment_method NULLS LAST LIMIT 30;
```

| payment_method | count  |
| -------------- | ------ |
| COD            | 164750 |
| Card           | 50617  |
| JazzCash       | 40570  |
| EasyPaisa      | 37705  |
| Bank Transfer  | 21278  |


#### Distinct Values: `dw.fact_sales.return_reason`

```sql
SELECT return_reason, COUNT(*) FROM dw.fact_sales GROUP BY return_reason ORDER BY COUNT(*) DESC, return_reason NULLS LAST LIMIT 30;
```

| return_reason        | count  |
| -------------------- | ------ |
|                      | 300325 |
| Changed mind         | 5514   |
| Not as described     | 2136   |
| Damaged product      | 1757   |
| Size/fit issue       | 1728   |
| Quality issue        | 1525   |
| Wrong item delivered | 683    |
| Colour mismatch      | 501    |
| Late delivery        | 453    |
| Missing parts        | 298    |


#### Distinct Values: `dw.dim_date.shopping_event`

```sql
SELECT shopping_event, COUNT(*) FROM dw.dim_date GROUP BY shopping_event ORDER BY COUNT(*) DESC, shopping_event NULLS LAST LIMIT 30;
```

| shopping_event | count |
| -------------- | ----- |
| None           | 725   |
| Blessed Friday | 3     |
| 11.11          | 2     |
| 12.12          | 2     |


#### Distinct Values: `dw.dim_date.is_pre_eid_week`

```sql
SELECT is_pre_eid_week, COUNT(*) FROM dw.dim_date GROUP BY is_pre_eid_week ORDER BY COUNT(*) DESC, is_pre_eid_week NULLS LAST LIMIT 30;
```

| is_pre_eid_week | count |
| --------------- | ----- |
| False           | 704   |
| True            | 28    |


#### Distinct Values: `dw.dim_date.is_ramadan`

```sql
SELECT is_ramadan, COUNT(*) FROM dw.dim_date GROUP BY is_ramadan ORDER BY COUNT(*) DESC, is_ramadan NULLS LAST LIMIT 30;
```

| is_ramadan | count |
| ---------- | ----- |
| False      | 672   |
| True       | 60    |


#### Distinct Values: `dw.dim_date.year_month`

```sql
SELECT year_month, COUNT(*) FROM dw.dim_date GROUP BY year_month ORDER BY COUNT(*) DESC, year_month NULLS LAST LIMIT 30;
```

| year_month | count |
| ---------- | ----- |
| 2024-01    | 31    |
| 2024-03    | 31    |
| 2024-05    | 31    |
| 2024-07    | 31    |
| 2024-08    | 31    |
| 2024-10    | 31    |
| 2024-12    | 31    |
| 2025-01    | 31    |
| 2025-03    | 31    |
| 2025-05    | 31    |
| 2025-07    | 31    |
| 2025-08    | 31    |
| 2025-10    | 31    |
| 2025-12    | 31    |
| 2024-04    | 30    |
| 2024-06    | 30    |
| 2024-09    | 30    |
| 2024-11    | 30    |
| 2025-04    | 30    |
| 2025-06    | 30    |
| 2025-09    | 30    |
| 2025-11    | 30    |
| 2024-02    | 29    |
| 2025-02    | 28    |
| 1900-01    | 1     |


#### Distinct Values: `dw.dim_date.month_name`

```sql
SELECT month_name, COUNT(*) FROM dw.dim_date GROUP BY month_name ORDER BY COUNT(*) DESC, month_name NULLS LAST LIMIT 30;
```

| month_name | count |
| ---------- | ----- |
| August     | 62    |
| December   | 62    |
| January    | 62    |
| July       | 62    |
| March      | 62    |
| May        | 62    |
| October    | 62    |
| April      | 60    |
| June       | 60    |
| November   | 60    |
| September  | 60    |
| February   | 57    |
| Unknown    | 1     |


#### Distinct Values: `dw.dim_date.day_name`

```sql
SELECT day_name, COUNT(*) FROM dw.dim_date GROUP BY day_name ORDER BY COUNT(*) DESC, day_name NULLS LAST LIMIT 30;
```

| day_name  | count |
| --------- | ----- |
| Monday    | 105   |
| Tuesday   | 105   |
| Wednesday | 105   |
| Friday    | 104   |
| Saturday  | 104   |
| Sunday    | 104   |
| Thursday  | 104   |
| Unknown   | 1     |


#### Distinct Values: `dw.dim_date.day_of_week`

**MISSING: dim_date.day_of_week**



---

## 7. DAX COMMENTS

List of all distinct DAX measure references located across SQL files:

| file_path                      | line_number | dax_comment_content                                                                                                                                  |
| ------------------------------ | ----------- | ---------------------------------------------------------------------------------------------------------------------------------------------------- |
| powerbi/validation_queries.sql | 17          | -- DAX: [Net Merchandise Value] = CALCULATE(SUM(FactSales[net_amount]), FactSales[is_cancelled] = FALSE)                                             |
| powerbi/validation_queries.sql | 28          | -- DAX: [Refunds] = CALCULATE(SUM(FactSales[returned_amount]), FactSales[is_cancelled] = FALSE)                                                      |
| powerbi/validation_queries.sql | 39          | -- DAX: [Net Revenue] = [Net Merchandise Value] - [Refunds]                                                                                          |
| powerbi/validation_queries.sql | 50          | -- DAX: [COGS (kept goods)] = CALCULATE(SUM(FactSales[cost_amount]), FactSales[is_cancelled] = FALSE, FactSales[is_returned] = FALSE)                |
| powerbi/validation_queries.sql | 62          | -- DAX: [Gross Margin] = [Net Revenue] - [COGS (kept goods)]                                                                                         |
| powerbi/validation_queries.sql | 63          | -- DAX: [Gross Margin %] = DIVIDE([Gross Margin], [Net Revenue], 0)                                                                                  |
| powerbi/validation_queries.sql | 83          | -- DAX: [Courier Cost] = CALCULATE(SUM(FactSales[shipping_fee_alloc]), FactSales[is_cancelled] = FALSE)                                              |
| powerbi/validation_queries.sql | 94          | -- DAX: [Contribution Profit] = [Gross Margin] - [Courier Cost]                                                                                      |
| powerbi/validation_queries.sql | 95          | -- DAX: [Contribution Margin %] = DIVIDE([Contribution Profit], [Net Merchandise Value], 0)                                                          |
| powerbi/validation_queries.sql | 117         | -- DAX: [Discount % of Gross] = DIVIDE(SUM(FactSales[discount_amount]), SUM(FactSales[gross_amount]), 0)                                             |
| powerbi/validation_queries.sql | 130         | -- DAX: [Orders] = CALCULATE(DISTINCTCOUNT(FactSales[order_id]), FactSales[is_cancelled] = FALSE)                                                    |
| powerbi/validation_queries.sql | 140         | -- DAX: [All Orders] = DISTINCTCOUNT(FactSales[order_id])                                                                                            |
| powerbi/validation_queries.sql | 149         | -- DAX: [Cancellation Rate] = DIVIDE([Cancelled Orders], [All Orders], 0)                                                                            |
| powerbi/validation_queries.sql | 162         | -- DAX: [Units Sold] = CALCULATE(SUM(FactSales[quantity]), FactSales[is_cancelled] = FALSE)                                                          |
| powerbi/validation_queries.sql | 172         | -- DAX: [AOV] = DIVIDE([Net Merchandise Value], [Orders], 0)                                                                                         |
| powerbi/validation_queries.sql | 189         | -- DAX: [Delivered Lines] = CALCULATE(COUNTROWS(FactSales), FactSales[is_delivered] = TRUE)                                                          |
| powerbi/validation_queries.sql | 199         | -- DAX: [Returned Lines] = CALCULATE(COUNTROWS(FactSales), FactSales[is_returned] = TRUE)                                                            |
| powerbi/validation_queries.sql | 209         | -- DAX: [Return Rate] = DIVIDE([Returned Lines], [Delivered Lines], 0)                                                                               |
| powerbi/validation_queries.sql | 222         | -- DAX: [On-Time Rate] = DIVIDE(CALCULATE(COUNTROWS(FactSales), FactSales[is_on_time] = TRUE, FactSales[is_delivered] = TRUE), [Delivered Lines], 0) |
| powerbi/validation_queries.sql | 235         | -- DAX: [Avg Shipping Days] = CALCULATE(AVERAGE(FactSales[shipping_days]), FactSales[is_delivered] = TRUE)                                           |
| powerbi/validation_queries.sql | 249         | -- DAX: [Active Customers] = CALCULATE(DISTINCTCOUNT(FactSales[customer_key]), FactSales[is_cancelled] = FALSE, FactSales[customer_key] <> -1)       |
| powerbi/validation_queries.sql | 260         | -- DAX: [Repeat Customers] = Count of active customers with >= 2 non-cancelled orders                                                                |
| powerbi/validation_queries.sql | 261         | -- DAX: [Repeat Rate] = DIVIDE([Repeat Customers], [Active Customers], 0)                                                                            |
| powerbi/validation_queries.sql | 285         | -- DAX: [Customer LTV] = DIVIDE([Net Revenue], [Active Customers], 0)                                                                                |
| powerbi/validation_queries.sql | 307         | -- DAX: [NMV Previous Month], [NMV MoM %], [NMV 3-month Avg]                                                                                         |
| powerbi/validation_queries.sql | 341         | -- DAX: [NMV YoY %]                                                                                                                                  |



---

## 8. PIPELINE SUMMARY

```
===================================================================================================================
FACT_SALES RECONCILIATION BLOCK & KPI BENCHMARKS
===================================================================================================================
Fact Rows vs Staging Order Items : 314,920 vs 314,920 (Diff: 0)
Distinct Order Item IDs in Fact  : 314,920
Net Merchandise Value (NMV)      : Rs 1,196,864,137.45 (Target: ~Rs 1,199.6M | Actual: Rs 1196.86M)
Total Refunds (Valid Returns)    : Rs 57,449,368.17 (Target: ~Rs 58.2M | Actual: Rs 57.45M)
Net Revenue (NMV - Refunds)      : Rs 1,139,414,769.28 (Target: ~Rs 1,141.3M | Actual: Rs 1139.41M)
Order Cancellation Rate          : 9.13% (Target: ~9.16%)
Delivered Line Return Rate       : 5.15% (Target: ~5.19%)
Average Order Value (AOV)        : Rs 8,237.31 (Target: ~Rs 8,254)
Orphan Product Key (-1) Lines    : 932 (Target: ~930)
Orphan Customer Key (-1) Lines   : 632 (Target: ~600)
Total Allocated Shipping Fees    : Rs 82,201,467.83
Total Authoritative Order Fees   : Rs 82,201,466.51
Shipping Fee Allocation Diff     : Rs 1.32 (Line sum matches deduplicated order fees within cent rounding)
===================================================================================================================

===================================================================================================================
ANALYTICAL BUSINESS MARTS RECONCILIATION BLOCK (CUSTOMER RFM & SELLER SCORECARD)
===================================================================================================================
Total Customer Dimension Rows    : 42,444
  - Champions (R>=4, F>=4, M>=4) : 6,230
  - Loyal (F>=4)                 : 3,300
  - Potential Loyalist (R>=4,F2-3): 4,429
  - New Customers (R>=4, F=1)    : 1,328
  - At Risk (R<=2, F>=3)         : 2,296
  - Hibernating (R<=2, F<=2)     : 9,481
  - Needs Attention (other)      : 4,423
  - No Completed Orders          : 10,957
Total Seller Dimension Rows      : 420
  - Evaluated Sellers (>=30 lines): 392
  - Excellent (Score >= 70)      : 122
  - Good (Score 55-70)           : 220
  - Fair (Score 40-55)           : 50
  - At Risk (Score < 40)         : 0
  - Insufficient Data (<30 lines): 28
===================================================================================================================

Recent Pipeline Execution Audit Logs (audit.pipeline_run_log):
Run ID                         | Task Name                    |       Read |     Loaded | Status   | Duration (s)
-------------------------------------------------------------------------------------------------------------------
run_load_pass_1_1791352115     | load_stg_returns             |     15,906 |     15,906 | SUCCESS  |         0.63
run_load_pass_1_1791352115     | load_reject_frames           |     11,084 |     11,084 | SUCCESS  |         1.76
run_load_pass_1_1791352115     | load_dimensions              |          0 |     47,450 | SUCCESS  |         2.59
run_load_pass_1_1791352115     | load_fact_sales              |    314,920 |    314,920 | SUCCESS  |        62.58
run_load_pass_1_1791352115     | build_marts                  |     42,864 |     42,864 | SUCCESS  |        14.61
run_load_pass_2_1791352264     | load_customer_id_mapping     |     45,000 |     45,000 | SUCCESS  |         2.96
run_load_pass_2_1791352264     | load_product_id_mapping      |      3,200 |      3,200 | SUCCESS  |         0.35
run_load_pass_2_1791352264     | load_stg_customers           |     42,444 |     42,444 | SUCCESS  |         6.51
run_load_pass_2_1791352264     | load_stg_locations           |        650 |        650 | SUCCESS  |         0.13
run_load_pass_2_1791352264     | load_stg_sellers             |        420 |        420 | SUCCESS  |         0.09
run_load_pass_2_1791352264     | load_stg_products            |      3,200 |      3,200 | SUCCESS  |         0.26
run_load_pass_2_1791352264     | load_stg_orders              |    159,900 |    159,900 | SUCCESS  |        15.28
run_load_pass_2_1791352264     | load_stg_order_items         |    314,920 |    314,920 | SUCCESS  |        23.85
run_load_pass_2_1791352264     | load_stg_payments            |    163,992 |    163,992 | SUCCESS  |        18.90
run_load_pass_2_1791352264     | load_stg_shipping            |    151,228 |    151,228 | SUCCESS  |        10.51
run_load_pass_2_1791352264     | load_stg_returns             |     15,906 |     15,906 | SUCCESS  |         0.67
run_load_pass_2_1791352264     | load_reject_frames           |     11,084 |     11,084 | SUCCESS  |         2.15
run_load_pass_2_1791352264     | load_dimensions              |          0 |     47,450 | SUCCESS  |         5.02
run_load_pass_2_1791352264     | load_fact_sales              |    314,920 |    314,920 | SUCCESS  |        47.92
run_load_pass_2_1791352264     | build_marts                  |     42,864 |     42,864 | SUCCESS  |         3.97
-------------------------------------------------------------------------------------------------------------------

```


---

## 9. DDL FILES

### 9.1 `sql/02_dimensions.sql`

```sql
-- =============================================================================
-- Script: sql/02_dimensions.sql
-- Description: DDL definitions for the 5 dimension tables in the dw schema:
--              DimDate, DimCustomer, DimProduct, DimSeller, DimLocation.
--              Includes surrogate keys (IDENTITY), natural key UNIQUE constraints,
--              and deterministic key = -1 'Unknown' seed rows for orphan integrity.
-- Author: NexusMart Data Engineering Team
-- Idempotency: Safe to re-run multiple times (CREATE TABLE IF NOT EXISTS and
--              INSERT ... ON CONFLICT DO NOTHING for seed records).
-- =============================================================================

CREATE SCHEMA IF NOT EXISTS dw;

-- -----------------------------------------------------------------------------
-- 1. Table: dw.dim_date
-- Purpose: Conformed calendar dimension supporting chronological analysis,
--          seasonality, Pakistan gazetted public holidays, Ramadan, and Eid periods.
-- Grain: One row per calendar day from 2024-01-01 to 2025-12-31 (+ key -1 Unknown).
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS dw.dim_date (
    date_key          INTEGER PRIMARY KEY,                 -- Formatted integer YYYYMMDD (e.g. 20240315; -1 = Unknown)
    full_date         DATE UNIQUE NOT NULL,                -- True calendar date
    year              INTEGER NOT NULL,                    -- Year number (e.g. 2024)
    quarter           INTEGER NOT NULL,                    -- Calendar quarter (1-4)
    month             INTEGER NOT NULL,                    -- Month number (1-12)
    month_name        VARCHAR(16) NOT NULL,                -- Month name (e.g. 'March')
    year_month        VARCHAR(7) NOT NULL,                 -- Display format (e.g. '2024-03')
    week              INTEGER NOT NULL,                    -- ISO week number (1-53)
    day_of_month      INTEGER NOT NULL,                    -- Day of the month (1-31)
    day_name          VARCHAR(16) NOT NULL,                -- Day name (e.g. 'Friday')
    is_weekend        BOOLEAN NOT NULL,                    -- TRUE for Saturday and Sunday
    is_holiday        BOOLEAN NOT NULL,                    -- TRUE for official Pakistani public holidays
    holiday_name      VARCHAR(64),                         -- Official gazetted holiday title or NULL
    is_ramadan        BOOLEAN NOT NULL DEFAULT FALSE,      -- TRUE during the Islamic holy month of Ramadan
    is_pre_eid_week   BOOLEAN NOT NULL DEFAULT FALSE,      -- TRUE during the 7 days preceding Eid-ul-Fitr / Eid-ul-Adha
    shopping_event    VARCHAR(32) NOT NULL DEFAULT 'None'  -- Major campaign tag: '11.11', '12.12', 'Blessed Friday'
);

COMMENT ON TABLE dw.dim_date IS 'Conformed date dimension with Pakistani national and religious shopping calendars.';
COMMENT ON COLUMN dw.dim_date.date_key IS 'Surrogate key formatted as YYYYMMDD; -1 represents Unknown/Not Applicable.';

-- -----------------------------------------------------------------------------
-- 2. Table: dw.dim_customer
-- Purpose: Conformed customer dimension containing deduplicated, golden customer
--          profiles. Natural key is golden customer_id.
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS dw.dim_customer (
    customer_key      INTEGER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY, -- Surrogate key managed by DW
    customer_id       VARCHAR(64) UNIQUE NOT NULL,         -- Golden master customer identifier
    full_name         VARCHAR(128) NOT NULL,               -- Clean title-cased name
    email             VARCHAR(128),                        -- Standardized lowercase email
    phone             VARCHAR(32),                         -- Standardized Pakistani mobile (03XXXXXXXXX)
    gender            VARCHAR(16) NOT NULL,                -- Standardized: 'M', 'F', or 'Unknown'
    age_band          VARCHAR(16) NOT NULL DEFAULT 'Unknown', -- '<18', '18-24', '25-34', '35-49', '50+', 'Unknown'
    registration_date DATE,                                -- Account sign-up date
    home_city         VARCHAR(128),                        -- City text attribute (avoids snowflake join)
    home_province     VARCHAR(128),                        -- Province text attribute (avoids snowflake join)
    home_region       VARCHAR(64),                         -- Region text attribute (North, Central, South)
    rfm_segment       VARCHAR(64) NOT NULL DEFAULT 'New'   -- Customer behavioral segment
);

COMMENT ON TABLE dw.dim_customer IS 'Deduplicated master customer dimension.';
COMMENT ON COLUMN dw.dim_customer.customer_key IS 'Surrogate primary key; -1 represents Unknown Customer.';

-- -----------------------------------------------------------------------------
-- 3. Table: dw.dim_product
-- Purpose: Conformed catalog dimension holding standardized SKU attributes,
--          master resolved product IDs, canonical categories, and cost prices.
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS dw.dim_product (
    product_key       INTEGER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY, -- Surrogate key managed by DW
    product_id        VARCHAR(64) UNIQUE NOT NULL,         -- Source SKU listing identifier
    master_product_id VARCHAR(64),                         -- Clean deduplicated master product identity
    product_name      VARCHAR(256) NOT NULL,               -- Standardized product title
    category          VARCHAR(64) NOT NULL,                -- 1 of 12 standard retail categories
    sub_category      VARCHAR(64),                         -- Detailed category classification
    brand             VARCHAR(64),                         -- Manufacturer brand
    list_price        NUMERIC(14, 2) NOT NULL DEFAULT 0.00,-- Baseline catalog retail price in PKR
    cost_price        NUMERIC(14, 2) NOT NULL DEFAULT 0.00,-- Wholesale acquisition cost in PKR
    weight_kg         NUMERIC(8, 2)                        -- Package shipping weight in kg
);

COMMENT ON TABLE dw.dim_product IS 'Conformed product catalog dimension.';
COMMENT ON COLUMN dw.dim_product.product_key IS 'Surrogate primary key; -1 represents Unknown Product.';

-- -----------------------------------------------------------------------------
-- 4. Table: dw.dim_seller
-- Purpose: Merchant dimension representing marketplace sellers, tier classifications,
--          reputation scores, and base operating locations.
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS dw.dim_seller (
    seller_key        INTEGER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY, -- Surrogate key managed by DW
    seller_id         VARCHAR(64) UNIQUE NOT NULL,         -- Natural merchant identifier
    seller_name       VARCHAR(128) NOT NULL,               -- Commercial merchant business name
    seller_tier       VARCHAR(32) NOT NULL DEFAULT 'Unspecified', -- Gold, Silver, Bronze, or Unspecified
    join_date         DATE,                                -- Onboarding partnership date
    rating            NUMERIC(3, 2),                       -- Clean rating (1.00 to 5.00)
    rating_band       VARCHAR(32) NOT NULL DEFAULT 'Unrated', -- 'Top Rated', 'Good', 'Average', 'Unrated'
    seller_city       VARCHAR(128),                        -- Operating city text attribute
    seller_province   VARCHAR(128),                        -- Operating province text attribute
    seller_region     VARCHAR(64)                          -- Operating geographic region text attribute
);

COMMENT ON TABLE dw.dim_seller IS 'Merchant partner dimension with operational and tier attributes.';
COMMENT ON COLUMN dw.dim_seller.seller_key IS 'Surrogate primary key; -1 represents Unknown Seller.';

-- -----------------------------------------------------------------------------
-- 5. Table: dw.dim_location
-- Purpose: Ship-to delivery destination dimension representing Pakistani cities,
--          provinces, geographic macro-regions, and courier delivery SLA tiers.
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS dw.dim_location (
    location_key      INTEGER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY, -- Surrogate key managed by DW
    city_id           VARCHAR(64) UNIQUE NOT NULL,         -- Natural city identifier (e.g. 'CIT-001')
    city              VARCHAR(128) NOT NULL,               -- Standardized title-cased city name
    province          VARCHAR(128) NOT NULL,               -- Standardized province (Punjab, Sindh, KPK, etc.)
    region            VARCHAR(64) NOT NULL,                -- Macro region (North, Central, South)
    tier              VARCHAR(32) NOT NULL DEFAULT 'Tier-3', -- Population SLA tier: Metro, Tier-2, Tier-3
    latitude          NUMERIC(9, 6),                       -- Geographic coordinate
    longitude         NUMERIC(9, 6)                        -- Geographic coordinate
);

COMMENT ON TABLE dw.dim_location IS 'Ship-to destination location dimension for delivery logistics and regional sales.';
COMMENT ON COLUMN dw.dim_location.location_key IS 'Surrogate primary key; -1 represents Unknown Location.';

-- -----------------------------------------------------------------------------
-- 6. Seed Deterministic 'Unknown' Member Rows (key = -1)
-- Purpose: Ensures referential integrity. FactSales rows referencing orphaned or
--          missing foreign keys link to key -1 instead of dropping revenue or violating FKs.
-- -----------------------------------------------------------------------------

-- DimDate Unknown Member (-1)
INSERT INTO dw.dim_date (
    date_key, full_date, year, quarter, month, month_name, year_month,
    week, day_of_month, day_name, is_weekend, is_holiday, holiday_name,
    is_ramadan, is_pre_eid_week, shopping_event
) VALUES (
    -1, '1900-01-01'::DATE, 1900, 1, 1, 'Unknown', '1900-01',
    1, 1, 'Unknown', FALSE, FALSE, NULL,
    FALSE, FALSE, 'None'
)
ON CONFLICT (date_key) DO NOTHING;

-- DimCustomer Unknown Member (-1)
INSERT INTO dw.dim_customer (
    customer_key, customer_id, full_name, email, phone, gender,
    age_band, registration_date, home_city, home_province, home_region, rfm_segment
) VALUES (
    -1, 'UNKNOWN', 'Unknown Customer', NULL, NULL, 'Unknown',
    'Unknown', NULL, 'Unknown', 'Unknown', 'Unknown', 'Unknown'
)
ON CONFLICT (customer_key) DO NOTHING;

-- DimProduct Unknown Member (-1)
INSERT INTO dw.dim_product (
    product_key, product_id, master_product_id, product_name, category,
    sub_category, brand, list_price, cost_price, weight_kg
) VALUES (
    -1, 'UNKNOWN', 'UNKNOWN', 'Unknown Product', 'Unknown',
    'Unknown', 'Unknown', 0.00, 0.00, NULL
)
ON CONFLICT (product_key) DO NOTHING;

-- DimSeller Unknown Member (-1)
INSERT INTO dw.dim_seller (
    seller_key, seller_id, seller_name, seller_tier, join_date,
    rating, rating_band, seller_city, seller_province, seller_region
) VALUES (
    -1, 'UNKNOWN', 'Unknown Seller', 'Unspecified', NULL,
    NULL, 'Unrated', 'Unknown', 'Unknown', 'Unknown'
)
ON CONFLICT (seller_key) DO NOTHING;

-- DimLocation Unknown Member (-1)
INSERT INTO dw.dim_location (
    location_key, city_id, city, province, region, tier, latitude, longitude
) VALUES (
    -1, 'UNKNOWN', 'Unknown City', 'Unknown', 'Unknown', 'Tier-3', NULL, NULL
)
ON CONFLICT (location_key) DO NOTHING;

```

### 9.2 `sql/03_fact_sales.sql`

```sql
-- =============================================================================
-- Script: sql/03_fact_sales.sql
-- Description: DDL definition for the central FactSales table in the dw schema.
--              Grain: Exactly ONE row per purchased order line (order_item_id).
--              Implements a pure star schema with conformed dimension foreign keys,
--              integrated return metrics, degenerate order identifiers, and
--              strict data integrity check constraints.
-- Author: NexusMart Data Engineering Team
-- Idempotency: Safe to re-run multiple times (CREATE TABLE IF NOT EXISTS,
--              CREATE INDEX IF NOT EXISTS).
-- =============================================================================

CREATE SCHEMA IF NOT EXISTS dw;

-- -----------------------------------------------------------------------------
-- 1. Table: dw.fact_sales
-- Purpose: Central fact table storing sales transactions at the item line grain.
-- Integrity: Enforces NOT NULL on all core foreign keys (using -1 Unknown key for orphans).
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS dw.fact_sales (
    -- Surrogate Primary Key
    sales_key               BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,

    -- Degenerate Dimensions & Lineage Identifiers
    order_item_id           VARCHAR(64) NOT NULL UNIQUE,       -- Natural line item ID (enforces grain uniqueness)
    order_id                VARCHAR(64) NOT NULL,              -- Degenerate dimension (enables order counting & grouping)

    -- Conformed Dimension Foreign Keys (Strictly NOT NULL, using -1 for unknown)
    date_key                INTEGER NOT NULL REFERENCES dw.dim_date(date_key),         -- Order placement date
    customer_key            INTEGER NOT NULL REFERENCES dw.dim_customer(customer_key), -- Customer surrogate key (-1 = unknown)
    product_key             INTEGER NOT NULL REFERENCES dw.dim_product(product_key),   -- Catalog product surrogate key (-1 = unknown)
    seller_key              INTEGER NOT NULL REFERENCES dw.dim_seller(seller_key),     -- Merchant surrogate key (-1 = unknown)
    location_key            INTEGER NOT NULL REFERENCES dw.dim_location(location_key), -- Destination city surrogate key (-1 = unknown)

    -- Role-Playing Date Foreign Keys
    return_date_key         INTEGER NOT NULL DEFAULT -1 REFERENCES dw.dim_date(date_key), -- Return request date (-1 if not returned)
    delivered_date_key      INTEGER REFERENCES dw.dim_date(date_key),                      -- Actual delivery date (nullable)

    -- Sales Monetary & Quantitative Measures
    quantity                INTEGER NOT NULL,                  -- Purchased item quantity
    unit_price              NUMERIC(14, 2) NOT NULL,           -- Price per single unit in PKR
    gross_amount            NUMERIC(14, 2) NOT NULL,           -- Line total before discounts (quantity * unit_price)
    discount_amount         NUMERIC(14, 2) NOT NULL DEFAULT 0.00, -- Line discount deduction in PKR
    net_amount              NUMERIC(14, 2) NOT NULL,           -- Line net value in PKR (gross_amount - discount_amount)
    cost_amount             NUMERIC(14, 2) NOT NULL DEFAULT 0.00, -- Wholesale goods cost in PKR (quantity * product cost)
    shipping_fee_alloc      NUMERIC(14, 2) NOT NULL DEFAULT 0.00, -- Line's proportional share of order shipping fee

    -- Return Measures (Aggregated from valid, non-Rejected returns per order line)
    return_count            INTEGER NOT NULL DEFAULT 0,        -- Number of approved returns on this line (0 or 1)
    returned_amount         NUMERIC(14, 2) NOT NULL DEFAULT 0.00, -- Refunded amount in PKR (capped at line net_amount)
    returned_amount_capped  BOOLEAN NOT NULL DEFAULT FALSE,    -- Flag set to TRUE if raw refund exceeded line net_amount
    is_returned             BOOLEAN NOT NULL DEFAULT FALSE,    -- TRUE if line had an approved return and order != Cancelled
    return_reason           VARCHAR(64),                       -- Canonical return reason (e.g. 'Damaged product')
    return_status           VARCHAR(32),                       -- Canonical return status (e.g. 'Refunded', 'Approved')
    days_to_return          INTEGER,                           -- Days between order date and return request date

    -- Logistics & Delivery Status Attributes
    is_delivered            BOOLEAN NOT NULL DEFAULT FALSE,    -- TRUE if shipment status is Delivered
    is_cancelled            BOOLEAN NOT NULL DEFAULT FALSE,    -- TRUE if order status is Cancelled
    is_in_transit           BOOLEAN NOT NULL DEFAULT FALSE,    -- TRUE if shipment is actively In Transit
    is_on_time              BOOLEAN,                           -- TRUE if shipping_days <= SLA for destination tier
    shipping_days           INTEGER,                           -- Days from dispatch to delivery (delivered_date - shipped_date)

    -- Pricing & Discount Attributes
    discount_pct            INTEGER NOT NULL DEFAULT 0,        -- Percentage discount (e.g. 10, 20)
    discount_band           VARCHAR(16) NOT NULL DEFAULT '0%', -- Categorical bracket: '0%', '1-10%', '11-20%', '21-30%', '>30%'

    -- Order Channel & Transaction Attributes
    order_status            VARCHAR(32) NOT NULL,              -- Canonical status: Delivered, Cancelled, In Transit, Returned
    payment_method          VARCHAR(32) NOT NULL,              -- Canonical method: COD, Card, JazzCash, EasyPaisa, Bank Transfer
    channel                 VARCHAR(32) NOT NULL,              -- Canonical channel: App, Web, Mobile Web

    -- Pipeline Ingestion Metadata
    _loaded_at              TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,

    -- Business Integrity CHECK Constraints
    CONSTRAINT chk_sales_quantity_pos       CHECK (quantity > 0),
    CONSTRAINT chk_sales_unit_price_nonneg  CHECK (unit_price >= 0),
    CONSTRAINT chk_sales_net_amount_nonneg  CHECK (net_amount >= 0),
    CONSTRAINT chk_sales_ret_amount_nonneg  CHECK (returned_amount >= 0)
);

COMMENT ON TABLE dw.fact_sales IS 'Central transaction fact table. Grain: 1 row per order line item (order_item_id).';
COMMENT ON COLUMN dw.fact_sales.sales_key IS 'Surrogate primary key generated by the data warehouse.';
COMMENT ON COLUMN dw.fact_sales.order_item_id IS 'Unique natural line identifier ensuring atomic grain integrity.';
COMMENT ON COLUMN dw.fact_sales.order_id IS 'Degenerate dimension for distinct order count calculations.';
COMMENT ON COLUMN dw.fact_sales.shipping_fee_alloc IS 'Proportionally allocated shipping fee (order_fee * line_net / order_net) preventing double-count.';
COMMENT ON COLUMN dw.fact_sales.returned_amount IS 'Refund amount in PKR from valid returns, strictly capped at line net_amount.';
COMMENT ON COLUMN dw.fact_sales.return_date_key IS 'Role-playing foreign key referencing dw.dim_date; -1 when not returned.';

-- -----------------------------------------------------------------------------
-- 2. Foreign Key & Query Performance Indexes
-- Purpose: Accelerates star join performance for analytical queries, slicing,
--          dicing, and Power BI visual filtering.
-- -----------------------------------------------------------------------------
CREATE INDEX IF NOT EXISTS idx_fact_sales_date_key           ON dw.fact_sales(date_key);
CREATE INDEX IF NOT EXISTS idx_fact_sales_customer_key       ON dw.fact_sales(customer_key);
CREATE INDEX IF NOT EXISTS idx_fact_sales_product_key        ON dw.fact_sales(product_key);
CREATE INDEX IF NOT EXISTS idx_fact_sales_seller_key         ON dw.fact_sales(seller_key);
CREATE INDEX IF NOT EXISTS idx_fact_sales_location_key       ON dw.fact_sales(location_key);
CREATE INDEX IF NOT EXISTS idx_fact_sales_return_date_key    ON dw.fact_sales(return_date_key);
CREATE INDEX IF NOT EXISTS idx_fact_sales_delivered_date_key ON dw.fact_sales(delivered_date_key);
CREATE INDEX IF NOT EXISTS idx_fact_sales_order_id           ON dw.fact_sales(order_id);

```

### 9.3 `sql/08_marts.sql`

```sql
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

```


---

