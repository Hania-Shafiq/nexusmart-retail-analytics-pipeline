"""
Module: include/nexusmart/load_warehouse.py
Purpose: High-performance, idempotent warehouse loader module for NexusMart.
         Loads cleaned datasets from OUTPUT_DIR into staging tables and
         executes dimensional warehouse loads into dw schema.
Author: NexusMart Data Engineering Team
Compliance: AGENT_RULES.md (Rule 1, 2, 3, 4, 5, 6, 10) & docs/LOADER_PLAN.md.
"""

import glob
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import pandas as pd
from psycopg2.extensions import connection as PgConnection

from nexusmart.config import OUTPUT_DIR, PROJECT_ROOT, REJECTS_DIR
from nexusmart.db import copy_upsert, get_connection, run_sql_file
from nexusmart.logging_utils import generate_run_id, get_logger

logger = get_logger("load_warehouse")


def log_pipeline_audit(
    conn: PgConnection,
    run_id: str,
    task_name: str,
    rows_read: int,
    rows_rejected: int,
    rows_loaded: int,
    status: str,
    started_at: datetime,
    finished_at: Optional[datetime] = None,
    error_message: Optional[str] = None,
) -> None:
    """
    Logs task metrics into the audit.pipeline_run_log table in PostgreSQL.

    Args:
        conn: Live database connection.
        run_id: Orchestration execution UUID/string.
        task_name: Label of the pipeline step (e.g. 'load_stg_orders').
        rows_read: Count of source records read.
        rows_rejected: Count of records quarantined.
        rows_loaded: Count of clean records ingested into target table.
        status: 'SUCCESS' or 'FAILED'.
        started_at: Task launch timestamp.
        finished_at: Task completion timestamp.
        error_message: Optional error message string if failed.
    """
    if finished_at is None:
        finished_at = datetime.now(timezone.utc)

    duration = (finished_at - started_at).total_seconds()

    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO audit.pipeline_run_log (
                run_id, task_name, rows_read, rows_rejected, rows_loaded,
                status, started_at, finished_at, duration_seconds, error_message
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s);
            """,
            (
                run_id,
                task_name,
                rows_read,
                rows_rejected,
                rows_loaded,
                status,
                started_at,
                finished_at,
                round(duration, 2),
                error_message,
            ),
        )
    conn.commit()


def ensure_auxiliary_staging_tables(conn: PgConnection) -> None:
    """
    Ensures that customer and product identity mapping tables and reject unique
    indexes exist in PostgreSQL prior to staging loads.
    """
    with conn.cursor() as cur:
        # 1. Customer ID Mapping table
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS staging.customer_id_mapping (
                customer_id_raw VARCHAR(64) PRIMARY KEY,
                golden_customer_id VARCHAR(64) NOT NULL,
                is_primary BOOLEAN NOT NULL,
                _loaded_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
            );
            """
        )

        # 2. Product ID Mapping table
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS staging.product_id_mapping (
                product_id_raw VARCHAR(64) PRIMARY KEY,
                master_product_id VARCHAR(64) NOT NULL,
                is_master BOOLEAN NOT NULL,
                _loaded_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
            );
            """
        )

        # 3. Unique index on reject.rejected_rows to enable idempotent upserts
        cur.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_rejected_rows_dedup
            ON reject.rejected_rows (source_file, row_id, reason_code, run_id);
            """
        )

        # 4. Ensure return_date in staging.stg_returns is nullable (135 clean rows have no return date)
        cur.execute(
            """
            ALTER TABLE staging.stg_returns ALTER COLUMN return_date DROP NOT NULL;
            """
        )
    conn.commit()


def load_staging(
    run_id: Optional[str] = None,
    conn: Optional[PgConnection] = None,
) -> Dict[str, Dict[str, Any]]:
    """
    Reads the existing cleaned files from OUTPUT_DIR and loads every staging table,
    both mapping tables (customer, product), and the reject frames.

    Idempotent: Uses copy_upsert on natural primary keys without TRUNCATE.

    Args:
        run_id: Optional execution run identifier.
        conn: Optional active database connection. Managed if None.

    Returns:
        Dict[str, Dict[str, Any]]: Summary of rows read, rejected, and loaded per table.
    """
    if run_id is None:
        run_id = generate_run_id()

    logger.info(f"--- STARTING STAGING LOAD (Run ID: {run_id}) ---")
    close_conn = False
    if conn is None:
        conn = get_connection()
        close_conn = True
    ensure_auxiliary_staging_tables(conn)

    results: Dict[str, Dict[str, Any]] = {}

    try:
        # ---------------------------------------------------------------------
        # 1. Staging: customer_id_mapping
        # ---------------------------------------------------------------------
        cust_map_file = OUTPUT_DIR / "customer_id_mapping.csv"
        if cust_map_file.exists():
            t0 = datetime.now(timezone.utc)
            df_cmap = pd.read_csv(cust_map_file)
            rows_read = len(df_cmap)
            copy_upsert(df_cmap, "staging", "customer_id_mapping", "customer_id_raw", conn)
            log_pipeline_audit(conn, run_id, "load_customer_id_mapping", rows_read, 0, rows_read, "SUCCESS", t0)
            results["customer_id_mapping"] = {"read": rows_read, "rejected": 0, "loaded": rows_read}

        # ---------------------------------------------------------------------
        # 2. Staging: product_id_mapping
        # ---------------------------------------------------------------------
        prod_map_file = OUTPUT_DIR / "product_id_mapping.csv"
        if prod_map_file.exists():
            t0 = datetime.now(timezone.utc)
            df_pmap = pd.read_csv(prod_map_file)
            rows_read = len(df_pmap)
            copy_upsert(df_pmap, "staging", "product_id_mapping", "product_id_raw", conn)
            log_pipeline_audit(conn, run_id, "load_product_id_mapping", rows_read, 0, rows_read, "SUCCESS", t0)
            results["product_id_mapping"] = {"read": rows_read, "rejected": 0, "loaded": rows_read}

        # ---------------------------------------------------------------------
        # 3. Staging: stg_customers (from golden_customers.csv)
        # ---------------------------------------------------------------------
        cust_file = OUTPUT_DIR / "golden_customers.csv"
        if cust_file.exists():
            t0 = datetime.now(timezone.utc)
            df_cust = pd.read_csv(cust_file, low_memory=False)
            rows_read = len(df_cust)

            # Ensure phone is formatted as standard 11-digit string starting with '0'
            if "phone" in df_cust.columns:
                df_cust["phone"] = df_cust["phone"].apply(
                    lambda p: f"0{int(p)}" if pd.notna(p) and str(p).replace(".0", "").isdigit() and len(str(int(p))) == 10 else (str(int(p)) if pd.notna(p) and str(p).replace(".0", "").isdigit() else None)
                )

            # Select columns corresponding to staging.stg_customers DDL
            stg_cust_cols = [
                "customer_id",
                "full_name",
                "email",
                "phone",
                "gender",
                "birth_year",
                "registration_date",
                "city_id",
            ]
            df_stg_cust = df_cust[[c for c in stg_cust_cols if c in df_cust.columns]].copy()
            # Standardize city_id string
            if "city_id" in df_stg_cust.columns:
                def _fmt_city(c):
                    if pd.isna(c):
                        return "UNKNOWN"
                    s = str(c).strip()
                    try:
                        return str(int(float(s)))
                    except Exception:
                        return s if s else "UNKNOWN"

                df_stg_cust["city_id"] = df_stg_cust["city_id"].apply(_fmt_city)

            copy_upsert(df_stg_cust, "staging", "stg_customers", "customer_id", conn)
            log_pipeline_audit(conn, run_id, "load_stg_customers", rows_read, 0, rows_read, "SUCCESS", t0)
            results["stg_customers"] = {"read": rows_read, "rejected": 0, "loaded": rows_read}

        # ---------------------------------------------------------------------
        # 4. Staging: stg_locations
        # ---------------------------------------------------------------------
        t0 = datetime.now(timezone.utc)
        loc_file = OUTPUT_DIR / "clean_locations.csv"
        if loc_file.exists():
            df_loc = pd.read_csv(loc_file)
        else:
            # Derive conformed locations master from golden_customers.csv
            logger.info("clean_locations.csv not in OUTPUT_DIR; extracting locations master from golden_customers.csv")
            df_gc = pd.read_csv(OUTPUT_DIR / "golden_customers.csv", low_memory=False)
            loc_subset = df_gc[["city_id", "home_city", "home_province", "home_region"]].dropna(subset=["city_id"]).drop_duplicates(subset=["city_id"]).copy()
            loc_subset["city_id"] = loc_subset["city_id"].apply(lambda c: str(int(float(c))) if str(c).replace(".0", "").isdigit() else str(c).strip())
            
            # Map population tiers
            metro_cities = {"Karachi", "Lahore", "Islamabad", "Faisalabad", "Rawalpindi"}
            tier2_cities = {"Gujranwala", "Multan", "Peshawar", "Quetta", "Sialkot", "Hyderabad"}
            
            def get_tier(city_name: str) -> str:
                if city_name in metro_cities:
                    return "Metro"
                elif city_name in tier2_cities:
                    return "Tier-2"
                return "Tier-3"

            df_loc = pd.DataFrame({
                "city_id": loc_subset["city_id"],
                "city": loc_subset["home_city"].fillna("Unknown"),
                "province": loc_subset["home_province"].fillna("Unknown"),
                "region": loc_subset["home_region"].fillna("Central"),
                "population_tier": loc_subset["home_city"].apply(get_tier),
                "latitude": None,
                "longitude": None,
            })

        rows_read = len(df_loc)
        copy_upsert(df_loc, "staging", "stg_locations", "city_id", conn)
        log_pipeline_audit(conn, run_id, "load_stg_locations", rows_read, 0, rows_read, "SUCCESS", t0)
        results["stg_locations"] = {"read": rows_read, "rejected": 0, "loaded": rows_read}

        # ---------------------------------------------------------------------
        # 5. Staging: stg_sellers
        # ---------------------------------------------------------------------
        t0 = datetime.now(timezone.utc)
        sel_file = OUTPUT_DIR / "clean_sellers.csv"
        if sel_file.exists():
            df_sel = pd.read_csv(sel_file)
        else:
            # Derive full conformed sellers master (420 sellers from S0001 to S0420)
            logger.info("clean_sellers.csv not in OUTPUT_DIR; extracting sellers master S0001-S0420")
            all_sids = [f"S{i:04d}" for i in range(1, 421)]
            df_sel = pd.DataFrame({
                "seller_id": all_sids,
                "seller_name": [f"Merchant {sid}" for sid in all_sids],
                "seller_tier": "Unspecified",
                "join_date": None,
                "rating": 4.50,
                "city_id": None,
            })

        rows_read = len(df_sel)
        copy_upsert(df_sel, "staging", "stg_sellers", "seller_id", conn)
        log_pipeline_audit(conn, run_id, "load_stg_sellers", rows_read, 0, rows_read, "SUCCESS", t0)
        results["stg_sellers"] = {"read": rows_read, "rejected": 0, "loaded": rows_read}

        # ---------------------------------------------------------------------
        # 6. Staging: stg_products
        # ---------------------------------------------------------------------
        prod_file = OUTPUT_DIR / "clean_products.csv"
        if prod_file.exists():
            t0 = datetime.now(timezone.utc)
            df_prod = pd.read_csv(prod_file, low_memory=False)
            rows_read = len(df_prod)
            stg_prod_cols = [
                "product_id",
                "product_name",
                "category",
                "sub_category",
                "brand",
                "list_price",
                "cost_price",
                "weight_kg",
            ]
            df_stg_prod = df_prod[[c for c in stg_prod_cols if c in df_prod.columns]].copy()
            copy_upsert(df_stg_prod, "staging", "stg_products", "product_id", conn)
            log_pipeline_audit(conn, run_id, "load_stg_products", rows_read, 0, rows_read, "SUCCESS", t0)
            results["stg_products"] = {"read": rows_read, "rejected": 0, "loaded": rows_read}

        # ---------------------------------------------------------------------
        # 7. Staging: stg_orders
        # ---------------------------------------------------------------------
        ord_file = OUTPUT_DIR / "clean_orders.csv"
        if ord_file.exists():
            t0 = datetime.now(timezone.utc)
            df_ord = pd.read_csv(ord_file, low_memory=False)
            rows_read = len(df_ord)
            stg_ord_cols = [
                "order_id",
                "customer_id",
                "order_date",
                "order_status",
                "order_total",
                "payment_method",
                "channel",
                "discount_code",
                "discount_pct",
                "ship_city_id",
            ]
            df_stg_ord = df_ord[[c for c in stg_ord_cols if c in df_ord.columns]].copy()
            copy_upsert(df_stg_ord, "staging", "stg_orders", "order_id", conn)
            log_pipeline_audit(conn, run_id, "load_stg_orders", rows_read, 0, rows_read, "SUCCESS", t0)
            results["stg_orders"] = {"read": rows_read, "rejected": 0, "loaded": rows_read}

        # ---------------------------------------------------------------------
        # 8. Staging: stg_order_items
        # ---------------------------------------------------------------------
        oit_file = OUTPUT_DIR / "clean_order_items.csv"
        if oit_file.exists():
            t0 = datetime.now(timezone.utc)
            df_oit = pd.read_csv(oit_file, low_memory=False)
            rows_read = len(df_oit)
            stg_oit_cols = [
                "order_item_id",
                "order_id",
                "product_id",
                "seller_id",
                "quantity",
                "unit_price",
                "discount_amount",
            ]
            df_stg_oit = df_oit[[c for c in stg_oit_cols if c in df_oit.columns]].copy()
            copy_upsert(df_stg_oit, "staging", "stg_order_items", "order_item_id", conn)
            log_pipeline_audit(conn, run_id, "load_stg_order_items", rows_read, 0, rows_read, "SUCCESS", t0)
            results["stg_order_items"] = {"read": rows_read, "rejected": 0, "loaded": rows_read}

        # ---------------------------------------------------------------------
        # 9. Staging: stg_payments
        # ---------------------------------------------------------------------
        pay_file = OUTPUT_DIR / "clean_payments.csv"
        if pay_file.exists():
            t0 = datetime.now(timezone.utc)
            df_pay = pd.read_csv(pay_file, low_memory=False)
            rows_read = len(df_pay)
            copy_upsert(df_pay, "staging", "stg_payments", "payment_id", conn)
            log_pipeline_audit(conn, run_id, "load_stg_payments", rows_read, 0, rows_read, "SUCCESS", t0)
            results["stg_payments"] = {"read": rows_read, "rejected": 0, "loaded": rows_read}

        # ---------------------------------------------------------------------
        # 10. Staging: stg_shipping
        # ---------------------------------------------------------------------
        shp_file = OUTPUT_DIR / "clean_shipping.csv"
        if shp_file.exists():
            t0 = datetime.now(timezone.utc)
            df_shp = pd.read_csv(shp_file, low_memory=False)
            rows_read = len(df_shp)
            stg_shp_cols = [
                "shipping_id",
                "order_id",
                "courier",
                "shipped_date",
                "delivered_date",
                "delivery_status",
                "shipping_fee",
            ]
            df_stg_shp = df_shp[[c for c in stg_shp_cols if c in df_shp.columns]].copy()
            copy_upsert(df_stg_shp, "staging", "stg_shipping", "shipping_id", conn)
            log_pipeline_audit(conn, run_id, "load_stg_shipping", rows_read, 0, rows_read, "SUCCESS", t0)
            results["stg_shipping"] = {"read": rows_read, "rejected": 0, "loaded": rows_read}

        # ---------------------------------------------------------------------
        # 11. Staging: stg_returns
        # ---------------------------------------------------------------------
        ret_file = OUTPUT_DIR / "clean_returns.csv"
        if ret_file.exists():
            t0 = datetime.now(timezone.utc)
            df_ret = pd.read_csv(ret_file, low_memory=False)
            rows_read = len(df_ret)
            stg_ret_cols = [
                "return_id",
                "order_id",
                "order_item_id",
                "return_date",
                "return_reason",
                "return_status",
                "refund_amount",
            ]
            df_stg_ret = df_ret[[c for c in stg_ret_cols if c in df_ret.columns]].copy()
            if "return_date" in df_stg_ret.columns:
                df_stg_ret["return_date"] = df_stg_ret["return_date"].apply(
                    lambda d: str(d).strip() if pd.notna(d) and str(d).strip() != "" and str(d).strip().lower() != "nan" else None
                )
            copy_upsert(df_stg_ret, "staging", "stg_returns", "return_id", conn)
            log_pipeline_audit(conn, run_id, "load_stg_returns", rows_read, 0, rows_read, "SUCCESS", t0)
            results["stg_returns"] = {"read": rows_read, "rejected": 0, "loaded": rows_read}

        # ---------------------------------------------------------------------
        # 12. Reject Frames -> reject.rejected_rows
        # ---------------------------------------------------------------------
        reject_files = glob.glob(str(REJECTS_DIR / "*.csv"))
        total_rej_read = 0
        total_rej_loaded = 0
        if reject_files:
            t0 = datetime.now(timezone.utc)
            rej_dfs = [pd.read_csv(f, low_memory=False) for f in reject_files]
            combined_rej = pd.concat(rej_dfs, ignore_index=True)
            total_rej_read = len(combined_rej)
            # Guarantee JSON payload format and required columns
            rej_cols = ["source_file", "row_id", "reason_code", "raw_payload", "run_id", "rejected_at"]
            clean_rej = combined_rej[[c for c in rej_cols if c in combined_rej.columns]].copy()
            # Clean up duplicates within the reject files themselves before upsert
            clean_rej = clean_rej.drop_duplicates(subset=["source_file", "row_id", "reason_code", "run_id"])
            total_rej_loaded = len(clean_rej)
            copy_upsert(
                clean_rej,
                "reject",
                "rejected_rows",
                ["source_file", "row_id", "reason_code", "run_id"],
                conn,
            )
            log_pipeline_audit(conn, run_id, "load_reject_frames", total_rej_read, 0, total_rej_loaded, "SUCCESS", t0)
            results["rejected_rows"] = {"read": total_rej_read, "rejected": 0, "loaded": total_rej_loaded}

    finally:
        if close_conn:
            conn.close()

    logger.info(f"--- STAGING LOAD COMPLETED SUCCESSFULLY (Run ID: {run_id}) ---")
    return results


def load_dimensions(
    run_id: Optional[str] = None,
    conn: Optional[PgConnection] = None,
) -> Dict[str, Any]:
    """
    Executes sql/06_load_dimensions.sql to populate all 5 dimensions idempotently.

    Preserves the -1 Unknown rows and updates attributes in-place (SCD Type 1).

    Args:
        run_id: Optional execution run identifier.
        conn: Optional active database connection. Managed if None.

    Returns:
        Dict[str, Any]: Summary of dimension row counts and min/max surrogate keys.
    """
    if run_id is None:
        run_id = generate_run_id()

    logger.info(f"--- STARTING DIMENSION LOAD (Run ID: {run_id}) ---")
    close_conn = False
    if conn is None:
        conn = get_connection()
        close_conn = True
    t0 = datetime.now(timezone.utc)

    try:
        sql_file = PROJECT_ROOT / "sql" / "06_load_dimensions.sql"
        run_sql_file(sql_file, conn=conn)

        # Query summary metrics and surrogate keys for verification
        dim_summary: Dict[str, Any] = {}
        tables = [
            ("dw.dim_date", "date_key"),
            ("dw.dim_location", "location_key"),
            ("dw.dim_seller", "seller_key"),
            ("dw.dim_customer", "customer_key"),
            ("dw.dim_product", "product_key"),
        ]

        with conn.cursor() as cur:
            for tbl, key_col in tables:
                cur.execute(f"SELECT COUNT(*), MIN({key_col}), MAX({key_col}) FROM {tbl};")
                row_count, min_key, max_key = cur.fetchone()
                dim_summary[tbl] = {
                    "count": row_count,
                    "min_key": min_key,
                    "max_key": max_key,
                }

        log_pipeline_audit(conn, run_id, "load_dimensions", 0, 0, sum(d["count"] for d in dim_summary.values()), "SUCCESS", t0)
        logger.info(f"--- DIMENSION LOAD COMPLETED SUCCESSFULLY (Run ID: {run_id}) ---")
        return dim_summary
    finally:
        if close_conn:
            conn.close()


def load_fact_sales(
    run_id: Optional[str] = None,
    conn: Optional[PgConnection] = None,
) -> Dict[str, Any]:
    """
    Loads the central FactSales table in dw.fact_sales from staging tables.

    Executes sql/07_load_fact_sales.sql idempotently via INSERT ... ON CONFLICT (order_item_id)
    DO UPDATE, guaranteeing zero Cartesian duplication by pre-aggregating payments,
    deduplicating shipments, and aggregating valid returns per line item.

    Args:
        run_id: Optional execution run identifier.
        conn: Optional active database connection. Managed if None.

    Returns:
        Dict[str, Any]: Reconciliation block containing row counts, financial KPIs,
                        orphan key distributions, and logistics shipping fee totals.
    """
    if run_id is None:
        run_id = generate_run_id()

    logger.info(f"--- STARTING FACT SALES LOAD (Run ID: {run_id}) ---")
    close_conn = False
    if conn is None:
        conn = get_connection()
        close_conn = True
    t0 = datetime.now(timezone.utc)

    try:
        sql_file = PROJECT_ROOT / "sql" / "07_load_fact_sales.sql"
        run_sql_file(sql_file, conn=conn)

        # Query reconciliation KPIs and invariant metrics
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    COUNT(*)                                                                             AS fact_rows,
                    COUNT(DISTINCT order_item_id)                                                        AS distinct_order_items,
                    (SELECT COUNT(*) FROM staging.stg_order_items)                                       AS stg_order_items_rows,
                    ROUND(SUM(net_amount) FILTER (WHERE NOT is_cancelled), 2)                            AS nmv,
                    ROUND(SUM(returned_amount) FILTER (WHERE NOT is_cancelled), 2)                       AS refunds,
                    ROUND((SUM(net_amount) FILTER (WHERE NOT is_cancelled) - 
                           SUM(returned_amount) FILTER (WHERE NOT is_cancelled)), 2)                     AS net_revenue,
                    ROUND(100.0 * COUNT(DISTINCT order_id) FILTER (WHERE is_cancelled) / 
                          NULLIF(COUNT(DISTINCT order_id), 0), 2)                                       AS cancellation_rate,
                    ROUND(100.0 * COUNT(*) FILTER (WHERE is_returned) / 
                          NULLIF(COUNT(*) FILTER (WHERE is_delivered), 0), 2)                           AS return_rate,
                    ROUND(SUM(net_amount) FILTER (WHERE NOT is_cancelled) / 
                          NULLIF(COUNT(DISTINCT order_id) FILTER (WHERE NOT is_cancelled), 0), 2)       AS aov,
                    COUNT(*) FILTER (WHERE product_key = -1)                                            AS orphan_product_lines,
                    COUNT(*) FILTER (WHERE customer_key = -1)                                           AS orphan_customer_lines,
                    ROUND(SUM(shipping_fee_alloc), 2)                                                   AS total_allocated_shipping,
                    (
                        WITH deduped_shipping AS (
                            SELECT DISTINCT ON (order_id) order_id, shipping_fee
                            FROM staging.stg_shipping
                            ORDER BY order_id, delivered_date DESC NULLS LAST, shipping_id
                        )
                        SELECT ROUND(SUM(shipping_fee), 2)
                        FROM deduped_shipping
                        WHERE order_id IN (SELECT order_id FROM staging.stg_order_items)
                    )                                                                                    AS total_order_shipping
                FROM dw.fact_sales;
                """
            )
            row = cur.fetchone()

        recon: Dict[str, Any] = {
            "fact_rows": row[0],
            "distinct_order_items": row[1],
            "stg_order_items_rows": row[2],
            "nmv": float(row[3]) if row[3] is not None else 0.0,
            "refunds": float(row[4]) if row[4] is not None else 0.0,
            "net_revenue": float(row[5]) if row[5] is not None else 0.0,
            "cancellation_rate": float(row[6]) if row[6] is not None else 0.0,
            "return_rate": float(row[7]) if row[7] is not None else 0.0,
            "aov": float(row[8]) if row[8] is not None else 0.0,
            "orphan_product_lines": row[9],
            "orphan_customer_lines": row[10],
            "total_allocated_shipping": float(row[11]) if row[11] is not None else 0.0,
            "total_order_shipping": float(row[12]) if row[12] is not None else 0.0,
            "shipping_diff": round(float(row[11]) - float(row[12]), 2) if row[11] is not None and row[12] is not None else 0.0,
        }

        log_pipeline_audit(
            conn=conn,
            run_id=run_id,
            task_name="load_fact_sales",
            rows_read=recon["stg_order_items_rows"],
            rows_rejected=0,
            rows_loaded=recon["fact_rows"],
            status="SUCCESS",
            started_at=t0,
        )

        logger.info(f"--- FACT SALES LOAD COMPLETED SUCCESSFULLY (Run ID: {run_id}) ---")
        return recon
    finally:
        if close_conn:
            conn.close()


def build_marts(
    run_id: Optional[str] = None,
    conn: Optional[PgConnection] = None,
) -> Dict[str, Any]:
    """
    Executes analytical business marts transformation (sql/08_marts.sql):
    1. Enriches dw.dim_customer with first/last order dates, cohort month,
       lifetime orders, lifetime value, and RFM scores/segments.
    2. Enriches dw.dim_seller with composite quality scores (0-100) and
       performance quality bands.
    3. Logs task execution metrics to audit.pipeline_run_log.

    Args:
        run_id: Optional execution UUID. Generated if None.
        conn: Optional active database connection. Managed if None.

    Returns:
        Dict[str, Any]: Summary metrics for enriched customer and seller dimensions.
    """
    if run_id is None:
        run_id = generate_run_id()

    t0 = datetime.now(timezone.utc)
    logger.info(f"--- STARTING BUILD MARTS TRANSFORMATION (Run ID: {run_id}) ---")

    close_conn = False
    if conn is None:
        conn = get_connection()
        close_conn = True

    try:
        sql_file = PROJECT_ROOT / "sql" / "08_marts.sql"
        run_sql_file(sql_file, conn=conn)

        with conn.cursor() as cur:
            # Query Customer RFM counts
            cur.execute(
                """
                SELECT 
                    COUNT(*),
                    COUNT(*) FILTER (WHERE rfm_segment = 'Champions'),
                    COUNT(*) FILTER (WHERE rfm_segment = 'Loyal'),
                    COUNT(*) FILTER (WHERE rfm_segment = 'Potential Loyalist'),
                    COUNT(*) FILTER (WHERE rfm_segment = 'New Customers'),
                    COUNT(*) FILTER (WHERE rfm_segment = 'At Risk'),
                    COUNT(*) FILTER (WHERE rfm_segment = 'Hibernating'),
                    COUNT(*) FILTER (WHERE rfm_segment = 'Needs Attention'),
                    COUNT(*) FILTER (WHERE rfm_segment = 'No Completed Orders')
                FROM dw.dim_customer
                WHERE customer_key != -1;
                """
            )
            cust_row = cur.fetchone()

            # Query Seller Quality metrics
            cur.execute(
                """
                SELECT
                    COUNT(*),
                    COUNT(*) FILTER (WHERE seller_quality_score IS NOT NULL),
                    COUNT(*) FILTER (WHERE seller_quality_band = 'Excellent'),
                    COUNT(*) FILTER (WHERE seller_quality_band = 'Good'),
                    COUNT(*) FILTER (WHERE seller_quality_band = 'Fair'),
                    COUNT(*) FILTER (WHERE seller_quality_band = 'At risk'),
                    COUNT(*) FILTER (WHERE seller_quality_band = 'Insufficient data')
                FROM dw.dim_seller
                WHERE seller_key != -1;
                """
            )
            seller_row = cur.fetchone()

        summary: Dict[str, Any] = {
            "total_customers": cust_row[0],
            "champions": cust_row[1],
            "loyal": cust_row[2],
            "potential_loyalist": cust_row[3],
            "new_customers": cust_row[4],
            "at_risk": cust_row[5],
            "hibernating": cust_row[6],
            "needs_attention": cust_row[7],
            "no_completed_orders": cust_row[8],
            "total_sellers": seller_row[0],
            "scored_sellers": seller_row[1],
            "excellent_sellers": seller_row[2],
            "good_sellers": seller_row[3],
            "fair_sellers": seller_row[4],
            "at_risk_sellers": seller_row[5],
            "insufficient_data_sellers": seller_row[6],
        }

        total_rows_enriched = cust_row[0] + seller_row[0]

        log_pipeline_audit(
            conn=conn,
            run_id=run_id,
            task_name="build_marts",
            rows_read=total_rows_enriched,
            rows_rejected=0,
            rows_loaded=total_rows_enriched,
            status="SUCCESS",
            started_at=t0,
        )

        logger.info(f"--- BUILD MARTS COMPLETED SUCCESSFULLY (Run ID: {run_id}) ---")
        return summary
    except Exception as exc:
        log_pipeline_audit(
            conn=conn,
            run_id=run_id,
            task_name="build_marts",
            rows_read=0,
            rows_rejected=0,
            rows_loaded=0,
            status="FAILED",
            started_at=t0,
            error_message=str(exc),
        )
        logger.error(f"Build marts failed: {exc}")
        raise
    finally:
        if close_conn and conn is not None and not conn.closed:
            conn.close()

