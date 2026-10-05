-- =============================================================================
-- Script: sql/00_schemas.sql
-- Description: Creates the foundational PostgreSQL database schemas for NexusMart.
--              Each schema serves an isolated architectural boundary in our ETL/DW.
-- Author: NexusMart Data Engineering Team
-- Idempotency: Safe to re-run multiple times (uses CREATE SCHEMA IF NOT EXISTS).
-- =============================================================================

-- -----------------------------------------------------------------------------
-- 1. Schema: staging
-- Purpose: Landing zone for cleaned and typed source data extracted from the
--          batch CSV files. Tables here mirror source business entities before
--          dimensional modeling and surrogate key assignment.
-- -----------------------------------------------------------------------------
CREATE SCHEMA IF NOT EXISTS staging;

-- -----------------------------------------------------------------------------
-- 2. Schema: reject
-- Purpose: Quarantine area for any record violating validation rules that cannot
--          be deterministically repaired. Satisfies Rule 4: "Never silently drop rows".
--          Rows here preserve raw JSON payloads and error reason codes for audits.
-- -----------------------------------------------------------------------------
CREATE SCHEMA IF NOT EXISTS reject;

-- -----------------------------------------------------------------------------
-- 3. Schema: dw
-- Purpose: Production Data Warehouse housing the pure Star Schema (FactSales and
--          the 5 dimensional tables). Optimized for business intelligence, Power BI,
--          and high-performance analytical queries.
-- -----------------------------------------------------------------------------
CREATE SCHEMA IF NOT EXISTS dw;

-- -----------------------------------------------------------------------------
-- 4. Schema: audit
-- Purpose: Operational observability, pipeline execution logging, and data
--          quality metrics tracking. Logs execution runtimes, row count
--          invariants (read = clean + rejected + duplicates), and task status.
-- -----------------------------------------------------------------------------
CREATE SCHEMA IF NOT EXISTS audit;
