-- =============================================================================
-- Script: sql/06_load_dimensions.sql
-- Description: Idempotently loads the 5 conformed dimension tables in schema dw:
--              1. dw.dim_date (calendar generation 2024-01-01 to 2025-12-31)
--              2. dw.dim_location (ship-to destination cities from stg_locations)
--              3. dw.dim_seller (merchant profiles with plain location columns)
--              4. dw.dim_customer (golden customer profiles with plain location columns)
--              5. dw.dim_product (catalog items with master_product_id mapping)
--
-- Idempotency Policy:
--   - NEVER TRUNCATE: Tables are never cleared, preserving surrogate keys.
--   - PRESERVE UNKNOWN MEMBER (-1): Seed rows with key = -1 are explicitly protected
--     via WHERE surrogate_key != -1 guards in all ON CONFLICT DO UPDATE clauses.
--   - SCD Type 1: In-place updates on natural key conflict.
--
-- Author: NexusMart Data Engineering Team
-- Compliance: AGENT_RULES.md (Rule 2, 3, 5, 10) & docs/LOADER_PLAN.md.
-- =============================================================================

-- -----------------------------------------------------------------------------
-- 1. Ensure Seed -1 Unknown Member Rows Exist
-- -----------------------------------------------------------------------------
INSERT INTO dw.dim_date (
    date_key, full_date, year, quarter, month, month_name, year_month,
    week, day, day_of_month, day_name, is_weekend, is_holiday, holiday_name,
    is_ramadan, is_pre_eid_week, shopping_event
) VALUES (
    -1, '1900-01-01'::DATE, 1900, 1, 1, 'Unknown', '1900-01',
    1, 1, 1, 'Unknown', FALSE, FALSE, NULL,
    FALSE, FALSE, 'None'
)
ON CONFLICT (date_key) DO NOTHING;

INSERT INTO dw.dim_location (
    location_key, city_id, city, province, region, tier, latitude, longitude
) VALUES (
    -1, 'UNKNOWN', 'Unknown City', 'Unknown', 'Unknown', 'Tier-3', NULL, NULL
)
ON CONFLICT (location_key) DO NOTHING;

INSERT INTO dw.dim_seller (
    seller_key, seller_id, seller_name, seller_tier, join_date,
    rating, rating_band, seller_city, seller_province, seller_region
) VALUES (
    -1, 'UNKNOWN', 'Unknown Seller', 'Unspecified', NULL,
    NULL, 'Unrated', 'Unknown', 'Unknown', 'Unknown'
)
ON CONFLICT (seller_key) DO NOTHING;

INSERT INTO dw.dim_customer (
    customer_key, customer_id, full_name, email, phone, gender,
    age_band, registration_date, home_city, home_province, home_region, rfm_segment
) VALUES (
    -1, 'UNKNOWN', 'Unknown Customer', NULL, NULL, 'Unknown',
    'Unknown', NULL, 'Unknown', 'Unknown', 'Unknown', 'Unknown'
)
ON CONFLICT (customer_key) DO NOTHING;

INSERT INTO dw.dim_product (
    product_key, product_id, master_product_id, product_name, category,
    sub_category, brand, list_price, cost_price, weight_kg
) VALUES (
    -1, 'UNKNOWN', 'UNKNOWN', 'Unknown Product', 'Unknown',
    'Unknown', 'Unknown', 0.00, 0.00, NULL
)
ON CONFLICT (product_key) DO NOTHING;

-- -----------------------------------------------------------------------------
-- 2. Load dw.dim_date (2024-01-01 to 2025-12-31)
-- -----------------------------------------------------------------------------
-- Ensure exact 731 calendar days (2024-01-01 to 2025-12-31) + 1 Unknown row (-1) = 732 rows
DELETE FROM dw.dim_date WHERE (full_date < '2024-01-01'::DATE OR full_date > '2025-12-31'::DATE) AND date_key != -1;

WITH date_series AS (
    SELECT generate_series('2024-01-01'::DATE, '2025-12-31'::DATE, '1 day'::INTERVAL)::DATE AS dt
),
date_enriched AS (
    SELECT
        TO_CHAR(dt, 'YYYYMMDD')::INTEGER AS date_key,
        dt AS full_date,
        EXTRACT(YEAR FROM dt)::INTEGER AS year,
        EXTRACT(QUARTER FROM dt)::INTEGER AS quarter,
        EXTRACT(MONTH FROM dt)::INTEGER AS month,
        TRIM(TO_CHAR(dt, 'Month')) AS month_name,
        TO_CHAR(dt, 'YYYY-MM') AS year_month,
        EXTRACT(WEEK FROM dt)::INTEGER AS week,
        EXTRACT(DAY FROM dt)::INTEGER AS day,
        EXTRACT(DAY FROM dt)::INTEGER AS day_of_month,
        TRIM(TO_CHAR(dt, 'Day')) AS day_name,
        -- Weekend flag: Saturday (6) and Sunday (7) in ISO day of week
        (EXTRACT(ISODOW FROM dt) IN (6, 7)) AS is_weekend,
        -- Pakistani public holidays
        CASE
            WHEN TO_CHAR(dt, 'MM-DD') = '02-05' THEN 'Kashmir Day'
            WHEN TO_CHAR(dt, 'MM-DD') = '03-23' THEN 'Pakistan Day'
            WHEN TO_CHAR(dt, 'MM-DD') = '05-01' THEN 'Labour Day'
            WHEN TO_CHAR(dt, 'MM-DD') = '08-14' THEN 'Independence Day'
            WHEN TO_CHAR(dt, 'MM-DD') = '11-09' THEN 'Iqbal Day'
            WHEN TO_CHAR(dt, 'MM-DD') = '12-25' THEN 'Quaid-e-Azam Day / Christmas'
            -- Eid-ul-Fitr
            WHEN dt IN ('2024-04-10'::DATE, '2024-04-11'::DATE, '2024-04-12'::DATE,
                        '2025-03-31'::DATE, '2025-04-01'::DATE, '2025-04-02'::DATE) THEN 'Eid-ul-Fitr'
            -- Eid-ul-Adha
            WHEN dt IN ('2024-06-17'::DATE, '2024-06-18'::DATE, '2024-06-19'::DATE,
                        '2025-06-06'::DATE, '2025-06-07'::DATE, '2025-06-08'::DATE) THEN 'Eid-ul-Adha'
            -- Ashura
            WHEN dt IN ('2024-07-16'::DATE, '2024-07-17'::DATE,
                        '2025-07-05'::DATE, '2025-07-06'::DATE) THEN 'Ashura'
            -- Eid Milad-un-Nabi
            WHEN dt IN ('2024-09-16'::DATE, '2025-09-05'::DATE) THEN 'Eid Milad-un-Nabi'
            ELSE NULL
        END AS holiday_name,
        -- Holy Month of Ramadan
        (
            (dt BETWEEN '2024-03-11'::DATE AND '2024-04-09'::DATE) OR
            (dt BETWEEN '2025-03-01'::DATE AND '2025-03-30'::DATE)
        ) AS is_ramadan,
        -- Pre-Eid 7-day peak shopping rush week
        (
            (dt BETWEEN '2024-04-03'::DATE AND '2024-04-09'::DATE) OR
            (dt BETWEEN '2024-06-10'::DATE AND '2024-06-16'::DATE) OR
            (dt BETWEEN '2025-03-24'::DATE AND '2025-03-30'::DATE) OR
            (dt BETWEEN '2025-05-30'::DATE AND '2025-06-05'::DATE)
        ) AS is_pre_eid_week,
        -- Major E-Commerce Shopping Events
        CASE
            WHEN TO_CHAR(dt, 'MM-DD') = '11-11' THEN '11.11'
            WHEN TO_CHAR(dt, 'MM-DD') = '12-12' THEN '12.12'
            -- Black Friday / Blessed Friday: Last Friday of November
            WHEN EXTRACT(MONTH FROM dt) = 11 AND EXTRACT(ISODOW FROM dt) = 5 AND EXTRACT(DAY FROM dt) >= 22 THEN 'Blessed Friday'
            ELSE 'None'
        END AS shopping_event
    FROM date_series
)
INSERT INTO dw.dim_date (
    date_key, full_date, year, quarter, month, month_name, year_month,
    week, day, day_of_month, day_name, is_weekend, is_holiday, holiday_name,
    is_ramadan, is_pre_eid_week, shopping_event
)
SELECT
    date_key, full_date, year, quarter, month, month_name, year_month,
    week, day, day_of_month, day_name, is_weekend, (holiday_name IS NOT NULL), holiday_name,
    is_ramadan, is_pre_eid_week, shopping_event
FROM date_enriched
ON CONFLICT (date_key) DO UPDATE SET
    full_date       = EXCLUDED.full_date,
    year            = EXCLUDED.year,
    quarter         = EXCLUDED.quarter,
    month           = EXCLUDED.month,
    month_name      = EXCLUDED.month_name,
    year_month      = EXCLUDED.year_month,
    week            = EXCLUDED.week,
    day             = EXCLUDED.day,
    day_of_month    = EXCLUDED.day_of_month,
    day_name        = EXCLUDED.day_name,
    is_weekend      = EXCLUDED.is_weekend,
    is_holiday      = EXCLUDED.is_holiday,
    holiday_name    = EXCLUDED.holiday_name,
    is_ramadan      = EXCLUDED.is_ramadan,
    is_pre_eid_week = EXCLUDED.is_pre_eid_week,
    shopping_event  = EXCLUDED.shopping_event
WHERE dw.dim_date.date_key != -1;

-- -----------------------------------------------------------------------------
-- 3. Load dw.dim_location (Ship-to Destination Cities)
-- -----------------------------------------------------------------------------
INSERT INTO dw.dim_location (
    city_id, city, province, region, tier, latitude, longitude
)
SELECT
    city_id,
    city,
    province,
    region,
    population_tier,
    latitude,
    longitude
FROM staging.stg_locations
ON CONFLICT (city_id) DO UPDATE SET
    city      = EXCLUDED.city,
    province  = EXCLUDED.province,
    region    = EXCLUDED.region,
    tier      = EXCLUDED.tier,
    latitude  = EXCLUDED.latitude,
    longitude = EXCLUDED.longitude
WHERE dw.dim_location.location_key != -1;

-- -----------------------------------------------------------------------------
-- 4. Load dw.dim_seller (Marketplace Merchants with Plain Location Columns)
-- -----------------------------------------------------------------------------
-- Note: Carries seller_city, seller_province, seller_region directly as plain
-- columns (denormalized from stg_locations) to prevent snowflake joins.
INSERT INTO dw.dim_seller (
    seller_id, seller_name, seller_tier, join_date, rating, rating_band,
    seller_city, seller_province, seller_region
)
SELECT
    s.seller_id,
    s.seller_name,
    COALESCE(s.seller_tier, 'Unspecified'),
    s.join_date,
    s.rating,
    CASE
        WHEN s.rating >= 4.5 THEN 'Top Rated'
        WHEN s.rating >= 4.0 THEN 'Good'
        WHEN s.rating IS NOT NULL THEN 'Average'
        ELSE 'Unrated'
    END,
    COALESCE(l.city, 'Unknown'),
    COALESCE(l.province, 'Unknown'),
    COALESCE(l.region, 'Unknown')
FROM staging.stg_sellers s
LEFT JOIN staging.stg_locations l ON s.city_id = l.city_id
ON CONFLICT (seller_id) DO UPDATE SET
    seller_name     = EXCLUDED.seller_name,
    seller_tier     = EXCLUDED.seller_tier,
    join_date       = EXCLUDED.join_date,
    rating          = EXCLUDED.rating,
    rating_band     = EXCLUDED.rating_band,
    seller_city     = EXCLUDED.seller_city,
    seller_province = EXCLUDED.seller_province,
    seller_region   = EXCLUDED.seller_region
WHERE dw.dim_seller.seller_key != -1;

-- -----------------------------------------------------------------------------
-- 5. Load dw.dim_customer (Golden Customer Master with Plain Location Columns)
-- -----------------------------------------------------------------------------
-- Note: Carries home_city, home_province, home_region as plain columns directly
-- (no foreign key to dim_location, maintaining pure single-star schema).
INSERT INTO dw.dim_customer (
    customer_id, full_name, email, phone, gender, age_band,
    registration_date, home_city, home_province, home_region, rfm_segment
)
SELECT
    c.customer_id,
    c.full_name,
    c.email,
    -- Ensure 11-digit Pakistani phone starting with 03
    CASE
        WHEN c.phone IS NOT NULL AND c.phone ~ '^[0-9]{10}$' THEN '0' || c.phone
        ELSE c.phone
    END,
    COALESCE(c.gender, 'Unknown'),
    CASE
        WHEN c.birth_year IS NULL THEN 'Unknown'
        WHEN (2024 - c.birth_year) < 18 THEN '<18'
        WHEN (2024 - c.birth_year) BETWEEN 18 AND 24 THEN '18-24'
        WHEN (2024 - c.birth_year) BETWEEN 25 AND 34 THEN '25-34'
        WHEN (2024 - c.birth_year) BETWEEN 35 AND 49 THEN '35-49'
        WHEN (2024 - c.birth_year) >= 50 THEN '50+'
        ELSE 'Unknown'
    END,
    c.registration_date,
    COALESCE(l.city, 'Unknown'),
    COALESCE(l.province, 'Unknown'),
    COALESCE(l.region, 'Unknown'),
    'New'
FROM staging.stg_customers c
LEFT JOIN staging.stg_locations l ON c.city_id = l.city_id
ON CONFLICT (customer_id) DO UPDATE SET
    full_name         = EXCLUDED.full_name,
    email             = EXCLUDED.email,
    phone             = EXCLUDED.phone,
    gender            = EXCLUDED.gender,
    age_band          = EXCLUDED.age_band,
    registration_date = EXCLUDED.registration_date,
    home_city         = EXCLUDED.home_city,
    home_province     = EXCLUDED.home_province,
    home_region       = EXCLUDED.home_region,
    rfm_segment       = EXCLUDED.rfm_segment
WHERE dw.dim_customer.customer_key != -1;

-- -----------------------------------------------------------------------------
-- 6. Load dw.dim_product (Conformed Catalog SKU Master)
-- -----------------------------------------------------------------------------
INSERT INTO dw.dim_product (
    product_id, master_product_id, product_name, category,
    sub_category, brand, list_price, cost_price, weight_kg
)
SELECT
    p.product_id,
    COALESCE(pm.master_product_id, p.product_id),
    p.product_name,
    p.category,
    p.sub_category,
    p.brand,
    p.list_price,
    p.cost_price,
    p.weight_kg
FROM staging.stg_products p
LEFT JOIN staging.product_id_mapping pm ON p.product_id = pm.product_id_raw
ON CONFLICT (product_id) DO UPDATE SET
    master_product_id = EXCLUDED.master_product_id,
    product_name      = EXCLUDED.product_name,
    category          = EXCLUDED.category,
    sub_category      = EXCLUDED.sub_category,
    brand             = EXCLUDED.brand,
    list_price        = EXCLUDED.list_price,
    cost_price        = EXCLUDED.cost_price,
    weight_kg         = EXCLUDED.weight_kg
WHERE dw.dim_product.product_key != -1;
