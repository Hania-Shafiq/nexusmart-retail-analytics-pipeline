-- =============================================================================
-- Script: sql/01_staging.sql
-- Description: DDL definitions for the staging schema tables.
--              Each table holds cleaned and typed source data before transformation
--              and loading into the data warehouse dimensional model (dw schema).
-- Author: NexusMart Data Engineering Team
-- Idempotency: Safe to re-run multiple times (uses CREATE TABLE IF NOT EXISTS).
-- =============================================================================

-- Ensure staging schema exists before creating tables
CREATE SCHEMA IF NOT EXISTS staging;

-- -----------------------------------------------------------------------------
-- 1. Table: staging.stg_locations
-- Source: data/input/batch_01_main/locations.csv (650 rows)
-- Purpose: Holds geographical master data for Pakistani cities. Cleaned to resolve
--          whitespace issues, case inconsistencies, and swapped lat/long coordinates.
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS staging.stg_locations (
    city_id         VARCHAR(64) PRIMARY KEY,       -- Unique identifier for the city (e.g. 'CIT-001')
    city            VARCHAR(128) NOT NULL,         -- Standardized city name (title-cased)
    province        VARCHAR(128) NOT NULL,         -- Standardized province (Punjab, Sindh, KPK, etc.)
    region          VARCHAR(64) NOT NULL,          -- Macro region (North, Central, South)
    population_tier VARCHAR(32) NOT NULL,          -- Tier classification (Metro, Tier-2, Tier-3)
    latitude        NUMERIC(9, 6),                 -- Latitude coordinate (swapped if mistakenly inverted)
    longitude       NUMERIC(9, 6),                 -- Longitude coordinate (swapped if mistakenly inverted)
    _loaded_at      TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP, -- Lineage ingestion timestamp
    _source_file    VARCHAR(255) DEFAULT 'locations.csv'                 -- Lineage source tracking
);

COMMENT ON TABLE staging.stg_locations IS 'Cleaned geographical master data for cities in Pakistan.';
COMMENT ON COLUMN staging.stg_locations.city_id IS 'Natural primary key of the city location.';
COMMENT ON COLUMN staging.stg_locations.population_tier IS 'Metro (Tier-1), Tier-2, or Tier-3 classification used for logistics SLA calculation.';

-- -----------------------------------------------------------------------------
-- 2. Table: staging.stg_sellers
-- Source: data/input/batch_01_main/sellers.csv (420 rows)
-- Purpose: Holds marketplace merchant profiles. Ratings outside 1.0-5.0 are
--          nulled out in accordance with cleaning rules, and dates standardized.
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS staging.stg_sellers (
    seller_id       VARCHAR(64) PRIMARY KEY,       -- Unique merchant ID (e.g. 'SEL-001')
    seller_name     VARCHAR(128) NOT NULL,         -- Clean merchant business name
    seller_tier     VARCHAR(32) NOT NULL,          -- Gold, Silver, Bronze, or Unspecified
    join_date       DATE,                          -- Onboarding date (ISO format YYYY-MM-DD)
    rating          NUMERIC(3, 2),                 -- Merchant rating (strictly between 1.00 and 5.00, or NULL)
    city_id         VARCHAR(64),                   -- Seller base city referencing locations.city_id
    _loaded_at      TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    _source_file    VARCHAR(255) DEFAULT 'sellers.csv'
);

COMMENT ON TABLE staging.stg_sellers IS 'Cleaned merchant master profiles selling on NexusMart.';

-- -----------------------------------------------------------------------------
-- 3. Table: staging.stg_customers
-- Source: data/input/batch_01_main/customers.csv (~45,000 rows)
-- Purpose: Holds cleaned individual customer profiles. Phone numbers standardized
--          to 11-digit Pakistani format (03XXXXXXXXX), emails lowercased, and dates cleaned.
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS staging.stg_customers (
    customer_id       VARCHAR(64) PRIMARY KEY,     -- Source customer ID (golden customer master assigned in DW)
    full_name         VARCHAR(128) NOT NULL,       -- Standardized title-cased customer name
    email             VARCHAR(128),                -- Lowercased email address (NULL if invalid/absent)
    phone             VARCHAR(32),                 -- Validated 11-digit phone number starting with '03'
    gender            VARCHAR(16) NOT NULL,        -- Standardized label: 'M', 'F', or 'Unknown'
    birth_year        INTEGER,                     -- Cleaned plausible birth year (1940-2010), else NULL
    registration_date DATE,                        -- Account creation date (ISO format YYYY-MM-DD)
    city_id           VARCHAR(64),                 -- Home city ID (nullable, maps to DimLocation)
    _loaded_at        TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    _source_file      VARCHAR(255) DEFAULT 'customers.csv'
);

COMMENT ON TABLE staging.stg_customers IS 'Cleaned customer profile data prior to identity resolution / deduplication.';

-- -----------------------------------------------------------------------------
-- 4. Table: staging.stg_products
-- Source: data/input/batch_01_main/products.csv (3,200 rows)
-- Purpose: Holds catalog product listings. Standardizes category labels into
--          the 12 canonical retail categories and cleans monetary pricing.
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS staging.stg_products (
    product_id        VARCHAR(64) PRIMARY KEY,     -- Listing SKU identifier
    product_name      VARCHAR(256) NOT NULL,       -- Clean product title
    category          VARCHAR(64) NOT NULL,        -- Canonical retail category (1 of 12 standard categories)
    sub_category      VARCHAR(64),                 -- Secondary product taxonomy
    brand             VARCHAR(64),                 -- Manufacturer / brand name
    list_price        NUMERIC(14, 2) NOT NULL,     -- Catalog selling price in PKR
    cost_price        NUMERIC(14, 2) NOT NULL,     -- Cost of goods in PKR (estimated/repaired if missing)
    weight_kg         NUMERIC(8, 2),               -- Product package weight in kilograms
    _loaded_at        TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    _source_file      VARCHAR(255) DEFAULT 'products.csv'
);

COMMENT ON TABLE staging.stg_products IS 'Cleaned product catalog items with standardized categories and prices.';

-- -----------------------------------------------------------------------------
-- 5. Table: staging.stg_orders
-- Source: data/input/batch_01_main/orders.csv (~100,000 rows)
-- Purpose: Header-level transaction records. Exact duplicate orders removed,
--          dates standardized, status mapped to canonical values.
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS staging.stg_orders (
    order_id          VARCHAR(64) PRIMARY KEY,     -- Unique order transaction identifier
    customer_id       VARCHAR(64) NOT NULL,        -- Referencing customer
    order_date        DATE NOT NULL,               -- Placement date in YYYY-MM-DD
    order_status      VARCHAR(32) NOT NULL,        -- Canonical status: Delivered, Cancelled, In Transit, Returned
    order_total       NUMERIC(14, 2) NOT NULL,     -- Header total amount in PKR
    payment_method    VARCHAR(32) NOT NULL,        -- COD, Card, JazzCash, EasyPaisa, Bank Transfer
    channel           VARCHAR(32) NOT NULL,        -- App, Web, Mobile Web
    discount_code     VARCHAR(64),                 -- Applied promo voucher code
    discount_pct      INTEGER DEFAULT 0,           -- Extracted discount percentage from code (e.g. 10, 20)
    ship_city_id      VARCHAR(64),                 -- Destination city ID
    _loaded_at        TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    _source_file      VARCHAR(255) DEFAULT 'orders.csv'
);

COMMENT ON TABLE staging.stg_orders IS 'Cleaned order headers with deduplicated order IDs and canonical statuses.';

-- -----------------------------------------------------------------------------
-- 6. Table: staging.stg_order_items
-- Source: data/input/batch_01_main/order_items.csv (~150,000 rows)
-- Purpose: Line-item level details representing individual products in an order.
--          Form the basis of the grain for FactSales.
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS staging.stg_order_items (
    order_item_id     VARCHAR(64) PRIMARY KEY,     -- Natural key for each purchased line item
    order_id          VARCHAR(64) NOT NULL,        -- Header order reference
    product_id        VARCHAR(64) NOT NULL,        -- Catalog product reference
    seller_id         VARCHAR(64) NOT NULL,        -- Fulfilling merchant reference
    quantity          INTEGER NOT NULL,            -- Validated positive purchase quantity
    unit_price        NUMERIC(14, 2) NOT NULL,     -- Parsed numerical price per unit in PKR
    discount_amount   NUMERIC(14, 2) NOT NULL DEFAULT 0.00, -- Line discount amount in PKR
    _loaded_at        TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    _source_file      VARCHAR(255) DEFAULT 'order_items.csv'
);

COMMENT ON TABLE staging.stg_order_items IS 'Line item transaction details matching the atomic grain of FactSales.';

-- -----------------------------------------------------------------------------
-- 7. Table: staging.stg_payments
-- Source: data/input/batch_01_main/payments.csv (~100,000 rows)
-- Purpose: Payment transaction logs. Cleaned for exact duplicate payment_ids
--          and standardized payment methods and statuses.
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS staging.stg_payments (
    payment_id        VARCHAR(64) PRIMARY KEY,     -- Unique payment transaction ID
    order_id          VARCHAR(64) NOT NULL,        -- Paid order reference
    payment_date      DATE,                        -- Settlement date
    payment_method    VARCHAR(32) NOT NULL,        -- Canonical method
    payment_status    VARCHAR(32) NOT NULL,        -- Paid, Pending, Refunded, Cancelled, Failed
    amount            NUMERIC(14, 2) NOT NULL,     -- Settled amount in PKR
    _loaded_at        TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    _source_file      VARCHAR(255) DEFAULT 'payments.csv'
);

COMMENT ON TABLE staging.stg_payments IS 'Cleaned payment receipts and settlement statuses.';

-- -----------------------------------------------------------------------------
-- 8. Table: staging.stg_shipping
-- Source: data/input/batch_01_main/shipping.csv (~100,000 rows)
-- Purpose: Logistics fulfillment tracking. Standardizes courier names (TCS,
--          Leopards, M&P, Trax, etc.) and delivery timelines.
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS staging.stg_shipping (
    shipping_id       VARCHAR(64) PRIMARY KEY,     -- Unique tracking parcel ID
    order_id          VARCHAR(64) NOT NULL,        -- Associated order ID
    courier           VARCHAR(64) NOT NULL,        -- Canonical courier service name
    shipped_date      DATE,                        -- Carrier dispatch date
    delivered_date    DATE,                        -- Customer receipt date
    delivery_status   VARCHAR(32) NOT NULL,        -- Delivered, In Transit, Returned to Seller
    shipping_fee      NUMERIC(14, 2) NOT NULL,     -- Courier shipping charge in PKR
    _loaded_at        TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    _source_file      VARCHAR(255) DEFAULT 'shipping.csv'
);

COMMENT ON TABLE staging.stg_shipping IS 'Cleaned courier logistics and shipment tracking details.';

-- -----------------------------------------------------------------------------
-- 9. Table: staging.stg_returns
-- Source: data/input/batch_01_main/returns.csv (~10,000 rows)
-- Purpose: Return and RMA requests. Validates return dates against order dates
--          and standardizes return reasons and status codes.
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS staging.stg_returns (
    return_id         VARCHAR(64) PRIMARY KEY,     -- Unique RMA request ID
    order_id          VARCHAR(64) NOT NULL,        -- Associated order reference
    order_item_id     VARCHAR(64) NOT NULL,        -- Specific purchased item line being returned
    return_date       DATE NOT NULL,               -- Date return request was logged
    return_reason     VARCHAR(64) NOT NULL,        -- 1 of 9 standardized return reasons
    return_status     VARCHAR(32) NOT NULL,        -- Canonical status: Refunded, Approved, Rejected
    refund_amount     NUMERIC(14, 2) NOT NULL,     -- Customer refund amount requested in PKR
    _loaded_at        TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    _source_file      VARCHAR(255) DEFAULT 'returns.csv'
);

COMMENT ON TABLE staging.stg_returns IS 'Cleaned return and refund requests staged prior to FactSales aggregation.';
