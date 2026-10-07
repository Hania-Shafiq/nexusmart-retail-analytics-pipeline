"""
Module: include/nexusmart/etl_tasks.py
Purpose: Pure Airflow task business logic and orchestration callables for NexusMart ETL.
Compliance: AGENT_RULES.md (Rule 1-6, 8, 10, 11) & docs/cleaning_rules.md.

Operational Standard:
    - Zero business logic inside DAG definition files (Thin DAG pattern).
    - Every task records row counts and execution metrics to audit.pipeline_run_log.
    - Supports boolean parameter 'force_reload'.
"""

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
import pandas as pd

from nexusmart.config import INPUT_DIR, OUTPUT_DIR, SQL_DIR
from nexusmart.db import get_connection, run_sql_file
from nexusmart.logging_utils import get_logger, generate_run_id
from nexusmart.load_warehouse import (
    load_staging,
    load_dimensions,
    load_fact_sales,
    build_marts,
    log_pipeline_audit,
)
from nexusmart.dq_checks import run_dq_gate, DataQualityGateError

# Cleaners
from nexusmart.clean_locations import clean as clean_locations_fn
from nexusmart.clean_sellers import clean as clean_sellers_fn
from nexusmart.clean_customers import clean as clean_customers_fn
from nexusmart.clean_products import clean as clean_products_fn
from nexusmart.clean_payments import clean as clean_payments_fn, aggregate_payments_by_order
from nexusmart.clean_shipping import clean as clean_shipping_fn
from nexusmart.clean_orders import clean as clean_orders_fn
from nexusmart.clean_order_items import clean as clean_order_items_fn
from nexusmart.clean_returns import clean as clean_returns_fn

logger = get_logger("nexusmart.etl_tasks")


def _get_run_id(context: Optional[Dict[str, Any]] = None) -> str:
    """Extracts or generates an execution run ID from Airflow context."""
    if not context:
        return generate_run_id()
    if "run_id" in context:
        return str(context["run_id"])
    dag_run = context.get("dag_run")
    if dag_run and hasattr(dag_run, "run_id"):
        return str(dag_run.run_id)
    return generate_run_id()


def _is_force_reload(context: Optional[Dict[str, Any]] = None) -> bool:
    """Extracts boolean force_reload parameter from Airflow context."""
    if not context:
        return False
    params = context.get("params", {})
    return bool(params.get("force_reload", False))


# -----------------------------------------------------------------------------
# 1. Task: init_schema
# -----------------------------------------------------------------------------
def task_init_schema(**context: Any) -> None:
    """
    Initializes PostgreSQL schemas, staging tables, dimension DDL, fact tables,
    and reject quarantine structures.
    """
    t0 = datetime.now(timezone.utc)
    run_id = _get_run_id(context)
    force_reload = _is_force_reload(context)
    logger.info(f"Starting task_init_schema (run_id={run_id}, force_reload={force_reload})")

    ddl_files = [
        "00_schemas.sql",
        "01_staging.sql",
        "02_dimensions.sql",
        "03_fact_sales.sql",
        "04_reject_tables.sql",
        "05_views.sql",
    ]

    conn = get_connection()
    try:
        for f in ddl_files:
            file_path = SQL_DIR / f
            if file_path.is_file():
                run_sql_file(file_path, conn=conn)

        if force_reload:
            logger.info("force_reload=True: clearing staging tables for fresh load.")
            with conn.cursor() as cur:
                cur.execute("""
                    TRUNCATE TABLE staging.stg_order_items, staging.stg_orders, 
                                   staging.stg_payments, staging.stg_shipping, 
                                   staging.stg_returns CASCADE;
                """)
            conn.commit()

        log_pipeline_audit(
            conn=conn,
            run_id=run_id,
            task_name="init_schema",
            rows_read=0,
            rows_rejected=0,
            rows_loaded=0,
            status="SUCCESS",
            started_at=t0,
        )
    except Exception as exc:
        log_pipeline_audit(
            conn=conn,
            run_id=run_id,
            task_name="init_schema",
            rows_read=0,
            rows_rejected=0,
            rows_loaded=0,
            status="FAILED",
            started_at=t0,
            error_message=str(exc),
        )
        raise
    finally:
        conn.close()


# -----------------------------------------------------------------------------
# 2. Task: validate_raw_files
# -----------------------------------------------------------------------------
def task_validate_raw_files(**context: Any) -> Dict[str, Any]:
    """
    Validates presence, non-emptiness, and mandatory column schemas for all 9 raw batch CSV files.
    """
    t0 = datetime.now(timezone.utc)
    run_id = _get_run_id(context)
    logger.info(f"Starting task_validate_raw_files (run_id={run_id})")

    required_schemas: Dict[str, List[str]] = {
        "locations.csv": ["city_id", "city", "province", "region"],
        "sellers.csv": ["seller_id", "seller_name", "seller_tier"],
        "customers.csv": ["customer_id", "full_name", "registration_date"],
        "products.csv": ["product_id", "product_name", "category", "list_price"],
        "payments.csv": ["payment_id", "order_id", "payment_date", "payment_method", "payment_status", "amount"],
        "shipping.csv": ["order_id", "courier", "shipped_date", "delivery_status", "shipping_fee"],
        "orders.csv": ["order_id", "customer_id", "order_date", "order_status", "order_total"],
        "order_items.csv": ["order_item_id", "order_id", "product_id", "seller_id", "quantity", "unit_price"],
        "returns.csv": ["return_id", "order_item_id", "return_date", "return_reason", "return_status", "refund_amount"],
    }

    conn = get_connection()
    total_rows = 0
    validation_summary: Dict[str, int] = {}

    try:
        raw_files_exist = all((INPUT_DIR / fname).exists() for fname in required_schemas.keys())
        if raw_files_exist:
            for fname, req_cols in required_schemas.items():
                fpath = INPUT_DIR / fname
                df_sample = pd.read_csv(fpath, nrows=5)
                if df_sample.empty:
                    raise ValueError(f"Input file is completely empty: {fpath}")

                missing_cols = [c for c in req_cols if c not in df_sample.columns]
                if missing_cols:
                    if fname == "shipping.csv" and "shipment_id" in df_sample.columns:
                        pass
                    else:
                        raise ValueError(f"File {fname} is missing required columns: {missing_cols}")

                file_rows = 0
                with open(fpath, "rb") as f:
                    for chunk in iter(lambda: f.read(1024 * 1024), b""):
                        file_rows += chunk.count(b"\n")
                file_rows = max(0, file_rows - 1)

                if file_rows == 0:
                    raise ValueError(f"Input file contains 0 data rows: {fname}")

                validation_summary[fname] = file_rows
                total_rows += file_rows
        else:
            logger.info("Raw input files absent in INPUT_DIR; validating pre-staged cleaned datasets in OUTPUT_DIR.")
            clean_schemas: Dict[str, List[str]] = {
                "clean_locations.csv": ["city_id", "city", "province", "region"],
                "clean_sellers.csv": ["seller_id", "seller_name", "seller_tier"],
                "golden_customers.csv": ["customer_id", "full_name", "registration_date"],
                "customer_id_mapping.csv": ["customer_id_raw", "golden_customer_id", "is_primary"],
                "clean_products.csv": ["product_id", "product_name", "category", "list_price"],
                "product_id_mapping.csv": ["product_id_raw", "master_product_id", "is_master"],
                "clean_payments.csv": ["payment_id", "order_id", "payment_date", "payment_method", "payment_status", "amount"],
                "clean_shipping.csv": ["order_id", "courier", "shipped_date", "delivery_status", "shipping_fee"],
                "clean_orders.csv": ["order_id", "customer_id", "order_date", "order_status", "order_total"],
                "clean_order_items.csv": ["order_item_id", "order_id", "product_id", "seller_id", "quantity", "unit_price"],
                "clean_returns.csv": ["return_id", "order_item_id", "return_date", "return_reason", "return_status", "refund_amount"],
            }
            for fname, req_cols in clean_schemas.items():
                fpath = OUTPUT_DIR / fname
                if not fpath.exists():
                    raise FileNotFoundError(f"Missing mandatory cleaned output file: {fpath}")

                df_sample = pd.read_csv(fpath, nrows=5)
                if df_sample.empty:
                    raise ValueError(f"Cleaned output file is completely empty: {fpath}")

                missing_cols = [c for c in req_cols if c not in df_sample.columns]
                if missing_cols:
                    raise ValueError(f"Cleaned file {fname} is missing required columns: {missing_cols}")

                file_rows = 0
                with open(fpath, "rb") as f:
                    for chunk in iter(lambda: f.read(1024 * 1024), b""):
                        file_rows += chunk.count(b"\n")
                file_rows = max(0, file_rows - 1)

                validation_summary[fname] = file_rows
                total_rows += file_rows

        log_pipeline_audit(
            conn=conn,
            run_id=run_id,
            task_name="validate_raw_files",
            rows_read=total_rows,
            rows_rejected=0,
            rows_loaded=total_rows,
            status="SUCCESS",
            started_at=t0,
        )
        return validation_summary
    except Exception as exc:
        log_pipeline_audit(
            conn=conn,
            run_id=run_id,
            task_name="validate_raw_files",
            rows_read=total_rows,
            rows_rejected=0,
            rows_loaded=0,
            status="FAILED",
            started_at=t0,
            error_message=str(exc),
        )
        raise
    finally:
        conn.close()


# -----------------------------------------------------------------------------
# 3. Clean Tasks (Clean Group)
# -----------------------------------------------------------------------------
def task_clean_locations(**context: Any) -> None:
    t0 = datetime.now(timezone.utc)
    run_id = _get_run_id(context)
    conn = get_connection()
    try:
        raw_path = INPUT_DIR / "locations.csv"
        clean_path = OUTPUT_DIR / "clean_locations.csv"
        if raw_path.exists():
            df = pd.read_csv(raw_path, low_memory=False)
            clean_df, rej_df, stats = clean_locations_fn(df, run_id=run_id)
            OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
            clean_df.to_csv(clean_path, index=False)
            rows_read, rows_rejected, rows_loaded = stats["rows_read"], stats["rows_rejected"], stats["rows_clean"]
        elif clean_path.exists():
            logger.info(f"Using pre-staged cleaned file: {clean_path}")
            clean_df = pd.read_csv(clean_path, low_memory=False)
            rows_read = len(clean_df)
            rows_rejected = 0
            rows_loaded = rows_read
        else:
            raise FileNotFoundError(f"Neither {raw_path} nor {clean_path} exists.")

        log_pipeline_audit(
            conn=conn, run_id=run_id, task_name="clean_locations",
            rows_read=rows_read, rows_rejected=rows_rejected,
            rows_loaded=rows_loaded, status="SUCCESS", started_at=t0
        )
    except Exception as exc:
        log_pipeline_audit(conn=conn, run_id=run_id, task_name="clean_locations", rows_read=0, rows_rejected=0, rows_loaded=0, status="FAILED", started_at=t0, error_message=str(exc))
        raise
    finally:
        conn.close()


def task_clean_sellers(**context: Any) -> None:
    t0 = datetime.now(timezone.utc)
    run_id = _get_run_id(context)
    conn = get_connection()
    try:
        raw_path = INPUT_DIR / "sellers.csv"
        clean_path = OUTPUT_DIR / "clean_sellers.csv"
        if raw_path.exists():
            df = pd.read_csv(raw_path, low_memory=False)
            clean_df, rej_df, stats = clean_sellers_fn(df, run_id=run_id)
            OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
            clean_df.to_csv(clean_path, index=False)
            rows_read, rows_rejected, rows_loaded = stats["rows_read"], stats["rows_rejected"], stats["rows_clean"]
        elif clean_path.exists():
            logger.info(f"Using pre-staged cleaned file: {clean_path}")
            clean_df = pd.read_csv(clean_path, low_memory=False)
            rows_read = len(clean_df)
            rows_rejected = 0
            rows_loaded = rows_read
        else:
            raise FileNotFoundError(f"Neither {raw_path} nor {clean_path} exists.")

        log_pipeline_audit(
            conn=conn, run_id=run_id, task_name="clean_sellers",
            rows_read=rows_read, rows_rejected=rows_rejected,
            rows_loaded=rows_loaded, status="SUCCESS", started_at=t0
        )
    except Exception as exc:
        log_pipeline_audit(conn=conn, run_id=run_id, task_name="clean_sellers", rows_read=0, rows_rejected=0, rows_loaded=0, status="FAILED", started_at=t0, error_message=str(exc))
        raise
    finally:
        conn.close()


def task_clean_customers(**context: Any) -> None:
    t0 = datetime.now(timezone.utc)
    run_id = _get_run_id(context)
    conn = get_connection()
    try:
        raw_path = INPUT_DIR / "customers.csv"
        clean_path = OUTPUT_DIR / "golden_customers.csv"
        map_path = OUTPUT_DIR / "customer_id_mapping.csv"
        if raw_path.exists():
            df = pd.read_csv(raw_path, low_memory=False)
            loc_df = pd.read_csv(OUTPUT_DIR / "clean_locations.csv", low_memory=False)
            golden_df, map_df, rej_df, stats = clean_customers_fn(df, locations_df=loc_df, run_id=run_id)
            OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
            golden_df.to_csv(clean_path, index=False)
            map_df.to_csv(map_path, index=False)
            rows_read, rows_rejected, rows_loaded = stats["rows_read"], stats["rows_rejected"], stats["rows_clean"]
        elif clean_path.exists() and map_path.exists():
            logger.info(f"Using pre-staged cleaned files: {clean_path}, {map_path}")
            golden_df = pd.read_csv(clean_path, low_memory=False)
            rows_read = len(golden_df)
            rows_rejected = 0
            rows_loaded = rows_read
        else:
            raise FileNotFoundError(f"Neither {raw_path} nor {clean_path} exists.")

        log_pipeline_audit(
            conn=conn, run_id=run_id, task_name="clean_customers",
            rows_read=rows_read, rows_rejected=rows_rejected,
            rows_loaded=rows_loaded, status="SUCCESS", started_at=t0
        )
    except Exception as exc:
        log_pipeline_audit(conn=conn, run_id=run_id, task_name="clean_customers", rows_read=0, rows_rejected=0, rows_loaded=0, status="FAILED", started_at=t0, error_message=str(exc))
        raise
    finally:
        conn.close()


def task_clean_products(**context: Any) -> None:
    t0 = datetime.now(timezone.utc)
    run_id = _get_run_id(context)
    conn = get_connection()
    try:
        raw_path = INPUT_DIR / "products.csv"
        clean_path = OUTPUT_DIR / "clean_products.csv"
        map_path = OUTPUT_DIR / "product_id_mapping.csv"
        if raw_path.exists():
            df = pd.read_csv(raw_path, low_memory=False)
            clean_df, map_df, rej_df, stats = clean_products_fn(df, run_id=run_id)
            OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
            clean_df.to_csv(clean_path, index=False)
            map_df.to_csv(map_path, index=False)
            rows_read, rows_rejected, rows_loaded = stats["rows_read"], stats["rows_rejected"], stats["rows_clean"]
        elif clean_path.exists() and map_path.exists():
            logger.info(f"Using pre-staged cleaned files: {clean_path}, {map_path}")
            clean_df = pd.read_csv(clean_path, low_memory=False)
            rows_read = len(clean_df)
            rows_rejected = 0
            rows_loaded = rows_read
        else:
            raise FileNotFoundError(f"Neither {raw_path} nor {clean_path} exists.")

        log_pipeline_audit(
            conn=conn, run_id=run_id, task_name="clean_products",
            rows_read=rows_read, rows_rejected=rows_rejected,
            rows_loaded=rows_loaded, status="SUCCESS", started_at=t0
        )
    except Exception as exc:
        log_pipeline_audit(conn=conn, run_id=run_id, task_name="clean_products", rows_read=0, rows_rejected=0, rows_loaded=0, status="FAILED", started_at=t0, error_message=str(exc))
        raise
    finally:
        conn.close()


def task_clean_payments_shipping(**context: Any) -> None:
    t0 = datetime.now(timezone.utc)
    run_id = _get_run_id(context)
    conn = get_connection()
    try:
        raw_pay = INPUT_DIR / "payments.csv"
        raw_shp = INPUT_DIR / "shipping.csv"
        clean_pay = OUTPUT_DIR / "clean_payments.csv"
        clean_shp = OUTPUT_DIR / "clean_shipping.csv"
        if raw_pay.exists() and raw_shp.exists():
            df_pay = pd.read_csv(raw_pay, low_memory=False)
            clean_p, rej_p, stats_pay = clean_payments_fn(df_pay, run_id=run_id)
            clean_p.to_csv(clean_pay, index=False)

            df_shp = pd.read_csv(raw_shp, low_memory=False)
            loc_df = pd.read_csv(OUTPUT_DIR / "clean_locations.csv", low_memory=False)
            ord_raw_path = INPUT_DIR / "orders.csv"
            ord_df = pd.read_csv(ord_raw_path, low_memory=False) if ord_raw_path.exists() else None
            clean_s, rej_s, stats_shp = clean_shipping_fn(df_shp, orders_df=ord_df, locations_df=loc_df, run_id=run_id)
            clean_s.to_csv(clean_shp, index=False)

            tot_read = stats_pay["rows_read"] + stats_shp["rows_read"]
            tot_rej = stats_pay["rows_rejected"] + stats_shp["rows_rejected"]
            tot_clean = stats_pay["rows_clean"] + stats_shp["rows_clean"]
        elif clean_pay.exists() and clean_shp.exists():
            logger.info(f"Using pre-staged cleaned files: {clean_pay}, {clean_shp}")
            df_p = pd.read_csv(clean_pay, low_memory=False)
            df_s = pd.read_csv(clean_shp, low_memory=False)
            tot_read = len(df_p) + len(df_s)
            tot_rej = 0
            tot_clean = tot_read
        else:
            raise FileNotFoundError("Neither raw files nor cleaned payments/shipping files exist.")

        log_pipeline_audit(
            conn=conn, run_id=run_id, task_name="clean_payments_shipping",
            rows_read=tot_read, rows_rejected=tot_rej,
            rows_loaded=tot_clean, status="SUCCESS", started_at=t0
        )
    except Exception as exc:
        log_pipeline_audit(conn=conn, run_id=run_id, task_name="clean_payments_shipping", rows_read=0, rows_rejected=0, rows_loaded=0, status="FAILED", started_at=t0, error_message=str(exc))
        raise
    finally:
        conn.close()


def task_clean_orders(**context: Any) -> None:
    t0 = datetime.now(timezone.utc)
    run_id = _get_run_id(context)
    conn = get_connection()
    try:
        raw_ord = INPUT_DIR / "orders.csv"
        clean_ord = OUTPUT_DIR / "clean_orders.csv"
        if raw_ord.exists():
            df_ord = pd.read_csv(raw_ord, low_memory=False)
            cust_map = pd.read_csv(OUTPUT_DIR / "customer_id_mapping.csv", low_memory=False)
            loc_df = pd.read_csv(OUTPUT_DIR / "clean_locations.csv", low_memory=False)
            df_pay = pd.read_csv(OUTPUT_DIR / "clean_payments.csv", low_memory=False)
            df_shp = pd.read_csv(OUTPUT_DIR / "clean_shipping.csv", low_memory=False)

            pay_summary = aggregate_payments_by_order(df_pay)

            clean_o, rej_ord, stats = clean_orders_fn(
                df_ord,
                customer_mapping_df=cust_map,
                locations_df=loc_df,
                payments_summary_df=pay_summary,
                shipping_df=df_shp,
                payments_df=df_pay,
                run_id=run_id,
            )
            clean_o.to_csv(clean_ord, index=False)
            rows_read, rows_rejected, rows_loaded = stats["rows_read"], stats["rows_rejected"], stats["rows_clean"]
        elif clean_ord.exists():
            logger.info(f"Using pre-staged cleaned file: {clean_ord}")
            df_o = pd.read_csv(clean_ord, low_memory=False)
            rows_read = len(df_o)
            rows_rejected = 0
            rows_loaded = rows_read
        else:
            raise FileNotFoundError(f"Neither {raw_ord} nor {clean_ord} exists.")

        log_pipeline_audit(
            conn=conn, run_id=run_id, task_name="clean_orders",
            rows_read=rows_read, rows_rejected=rows_rejected,
            rows_loaded=rows_loaded, status="SUCCESS", started_at=t0
        )
    except Exception as exc:
        log_pipeline_audit(conn=conn, run_id=run_id, task_name="clean_orders", rows_read=0, rows_rejected=0, rows_loaded=0, status="FAILED", started_at=t0, error_message=str(exc))
        raise
    finally:
        conn.close()


def task_clean_order_items(**context: Any) -> None:
    t0 = datetime.now(timezone.utc)
    run_id = _get_run_id(context)
    conn = get_connection()
    try:
        raw_oit = INPUT_DIR / "order_items.csv"
        clean_oit = OUTPUT_DIR / "clean_order_items.csv"
        if raw_oit.exists():
            df_oit = pd.read_csv(raw_oit, low_memory=False)
            clean_ord = pd.read_csv(OUTPUT_DIR / "clean_orders.csv", low_memory=False)
            clean_prod = pd.read_csv(OUTPUT_DIR / "clean_products.csv", low_memory=False)
            clean_sel = pd.read_csv(OUTPUT_DIR / "clean_sellers.csv", low_memory=False)

            clean_i, rej_oit, stats = clean_order_items_fn(
                df_oit,
                clean_orders_df=clean_ord,
                clean_products_df=clean_prod,
                clean_sellers_df=clean_sel,
                run_id=run_id,
            )
            clean_i.to_csv(clean_oit, index=False)
            rows_read, rows_rejected, rows_loaded = stats["rows_read"], stats["rows_rejected"], stats["rows_clean"]
        elif clean_oit.exists():
            logger.info(f"Using pre-staged cleaned file: {clean_oit}")
            df_i = pd.read_csv(clean_oit, low_memory=False)
            rows_read = len(df_i)
            rows_rejected = 0
            rows_loaded = rows_read
        else:
            raise FileNotFoundError(f"Neither {raw_oit} nor {clean_oit} exists.")

        log_pipeline_audit(
            conn=conn, run_id=run_id, task_name="clean_order_items",
            rows_read=rows_read, rows_rejected=rows_rejected,
            rows_loaded=rows_loaded, status="SUCCESS", started_at=t0
        )
    except Exception as exc:
        log_pipeline_audit(conn=conn, run_id=run_id, task_name="clean_order_items", rows_read=0, rows_rejected=0, rows_loaded=0, status="FAILED", started_at=t0, error_message=str(exc))
        raise
    finally:
        conn.close()


def task_clean_returns(**context: Any) -> None:
    t0 = datetime.now(timezone.utc)
    run_id = _get_run_id(context)
    conn = get_connection()
    try:
        raw_ret = INPUT_DIR / "returns.csv"
        clean_ret = OUTPUT_DIR / "clean_returns.csv"
        if raw_ret.exists():
            df_ret = pd.read_csv(raw_ret, low_memory=False)
            clean_oit = pd.read_csv(OUTPUT_DIR / "clean_order_items.csv", low_memory=False)
            clean_ord = pd.read_csv(OUTPUT_DIR / "clean_orders.csv", low_memory=False)

            clean_r, rej_ret, stats = clean_returns_fn(
                df_ret,
                clean_order_items_df=clean_oit,
                clean_orders_df=clean_ord,
                run_id=run_id,
            )
            clean_r.to_csv(clean_ret, index=False)
            rows_read, rows_rejected, rows_loaded = stats["rows_read"], stats["rows_rejected"], stats["rows_clean"]
        elif clean_ret.exists():
            logger.info(f"Using pre-staged cleaned file: {clean_ret}")
            df_r = pd.read_csv(clean_ret, low_memory=False)
            rows_read = len(df_r)
            rows_rejected = 0
            rows_loaded = rows_read
        else:
            raise FileNotFoundError(f"Neither {raw_ret} nor {clean_ret} exists.")

        log_pipeline_audit(
            conn=conn, run_id=run_id, task_name="clean_returns",
            rows_read=rows_read, rows_rejected=rows_rejected,
            rows_loaded=rows_loaded, status="SUCCESS", started_at=t0
        )
    except Exception as exc:
        log_pipeline_audit(conn=conn, run_id=run_id, task_name="clean_returns", rows_read=0, rows_rejected=0, rows_loaded=0, status="FAILED", started_at=t0, error_message=str(exc))
        raise
    finally:
        conn.close()


# -----------------------------------------------------------------------------
# 4. Warehouse Load Tasks
# -----------------------------------------------------------------------------
def task_load_staging(**context: Any) -> None:
    t0 = datetime.now(timezone.utc)
    run_id = _get_run_id(context)
    conn = get_connection()
    try:
        res = load_staging(run_id=run_id, conn=conn)
        tot_loaded = sum(item["loaded"] for item in res.values())
        tot_read = sum(item["read"] for item in res.values())
        log_pipeline_audit(
            conn=conn, run_id=run_id, task_name="load_staging",
            rows_read=tot_read, rows_rejected=0,
            rows_loaded=tot_loaded, status="SUCCESS", started_at=t0
        )
    except Exception as exc:
        log_pipeline_audit(conn=conn, run_id=run_id, task_name="load_staging", rows_read=0, rows_rejected=0, rows_loaded=0, status="FAILED", started_at=t0, error_message=str(exc))
        raise
    finally:
        conn.close()


def task_load_dimensions(**context: Any) -> None:
    t0 = datetime.now(timezone.utc)
    run_id = _get_run_id(context)
    conn = get_connection()
    try:
        res = load_dimensions(run_id=run_id, conn=conn)
        tot_dim = sum(item["count"] for item in res.values())
        log_pipeline_audit(
            conn=conn, run_id=run_id, task_name="load_dimensions",
            rows_read=tot_dim, rows_rejected=0,
            rows_loaded=tot_dim, status="SUCCESS", started_at=t0
        )
    except Exception as exc:
        log_pipeline_audit(conn=conn, run_id=run_id, task_name="load_dimensions", rows_read=0, rows_rejected=0, rows_loaded=0, status="FAILED", started_at=t0, error_message=str(exc))
        raise
    finally:
        conn.close()


def task_load_fact_sales(**context: Any) -> None:
    t0 = datetime.now(timezone.utc)
    run_id = _get_run_id(context)
    conn = get_connection()
    try:
        res = load_fact_sales(run_id=run_id, conn=conn)
        fact_rows = res["fact_rows"]
        log_pipeline_audit(
            conn=conn, run_id=run_id, task_name="load_fact_sales",
            rows_read=fact_rows, rows_rejected=0,
            rows_loaded=fact_rows, status="SUCCESS", started_at=t0
        )
    except Exception as exc:
        log_pipeline_audit(conn=conn, run_id=run_id, task_name="load_fact_sales", rows_read=0, rows_rejected=0, rows_loaded=0, status="FAILED", started_at=t0, error_message=str(exc))
        raise
    finally:
        conn.close()


def task_build_marts(**context: Any) -> None:
    t0 = datetime.now(timezone.utc)
    run_id = _get_run_id(context)
    conn = get_connection()
    try:
        summary = build_marts(run_id=run_id, conn=conn)
        tot = summary["total_customers"] + summary["total_sellers"]
        log_pipeline_audit(
            conn=conn, run_id=run_id, task_name="build_marts",
            rows_read=tot, rows_rejected=0,
            rows_loaded=tot, status="SUCCESS", started_at=t0
        )
    except Exception as exc:
        log_pipeline_audit(
            conn=conn, run_id=run_id, task_name="build_marts",
            rows_read=0, rows_rejected=0, rows_loaded=0,
            status="FAILED", started_at=t0, error_message=str(exc)
        )
        raise
    finally:
        conn.close()


def task_dq_gate(**context: Any) -> None:
    t0 = datetime.now(timezone.utc)
    run_id = _get_run_id(context)
    conn = get_connection()
    try:
        results = run_dq_gate(run_id=run_id, conn=conn)
        log_pipeline_audit(
            conn=conn, run_id=run_id, task_name="dq_gate",
            rows_read=len(results), rows_rejected=0,
            rows_loaded=len(results), status="SUCCESS", started_at=t0
        )
    except DataQualityGateError as dq_err:
        log_pipeline_audit(
            conn=conn, run_id=run_id, task_name="dq_gate",
            rows_read=0, rows_rejected=0, rows_loaded=0,
            status="FAILED", started_at=t0, error_message=str(dq_err)
        )
        raise
    finally:
        conn.close()


def task_mark_success(**context: Any) -> None:
    t0 = datetime.now(timezone.utc)
    run_id = _get_run_id(context)
    conn = get_connection()
    try:
        logger.info(f"Pipeline run {run_id} completed successfully!")
        log_pipeline_audit(
            conn=conn, run_id=run_id, task_name="mark_success",
            rows_read=0, rows_rejected=0, rows_loaded=0,
            status="SUCCESS", started_at=t0
        )
    finally:
        conn.close()
