"""
Script: run_load.py
Purpose: Orchestrates end-to-end warehouse loading:
         1. Loads all staging tables, mapping tables, and quarantine reject records.
         2. Loads all 5 conformed dimensions via sql/06_load_dimensions.sql.
         3. Executes the full process TWICE to rigorously verify idempotency.
         4. Prints a comprehensive comparison table confirming identical row counts
            and identical min/max surrogate keys across both runs.
Author: NexusMart Data Engineering Team
Compliance: AGENT_RULES.md (Rule 1, 2, 4, 5, 6, 8, 10).
"""

import sys
import time
from pathlib import Path
from typing import Any, Dict

# Ensure project root and include/ are in Python path
PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "include"))

from nexusmart.db import get_connection
from nexusmart.load_warehouse import load_dimensions, load_staging


def get_warehouse_metrics() -> Dict[str, Dict[str, Any]]:
    """
    Queries current row counts and min/max surrogate/primary keys across all
    staging, mapping, reject, and dimension tables in PostgreSQL.
    """
    tables_to_check = [
        # Schema, Table, Key Column
        ("staging", "customer_id_mapping", "customer_id_raw"),
        ("staging", "product_id_mapping", "product_id_raw"),
        ("staging", "stg_locations", "city_id"),
        ("staging", "stg_sellers", "seller_id"),
        ("staging", "stg_customers", "customer_id"),
        ("staging", "stg_products", "product_id"),
        ("staging", "stg_orders", "order_id"),
        ("staging", "stg_order_items", "order_item_id"),
        ("staging", "stg_payments", "payment_id"),
        ("staging", "stg_shipping", "shipping_id"),
        ("staging", "stg_returns", "return_id"),
        ("reject", "rejected_rows", "reject_id"),
        ("dw", "dim_date", "date_key"),
        ("dw", "dim_location", "location_key"),
        ("dw", "dim_seller", "seller_key"),
        ("dw", "dim_customer", "customer_key"),
        ("dw", "dim_product", "product_key"),
    ]

    metrics: Dict[str, Dict[str, Any]] = {}
    conn = get_connection()

    try:
        with conn.cursor() as cur:
            for schema, table, key_col in tables_to_check:
                full_name = f"{schema}.{table}"
                try:
                    cur.execute(
                        f'SELECT COUNT(*), MIN("{key_col}"), MAX("{key_col}") FROM "{schema}"."{table}";'
                    )
                    cnt, min_k, max_k = cur.fetchone()
                    metrics[full_name] = {
                        "count": cnt,
                        "min_key": str(min_k) if min_k is not None else "None",
                        "max_key": str(max_k) if max_k is not None else "None",
                    }
                except Exception as e:
                    metrics[full_name] = {
                        "count": "ERR",
                        "min_key": str(e),
                        "max_key": "ERR",
                    }
    finally:
        conn.close()

    return metrics


def main():
    print("=" * 115)
    print("NEXUSMART WAREHOUSE IDEMPOTENCY VERIFICATION RUN")
    print("=" * 115)

    # -------------------------------------------------------------------------
    # PASS 1: Initial Staging & Dimension Load
    # -------------------------------------------------------------------------
    run_1_id = f"run_load_pass_1_{int(time.time())}"
    print(f"\n>>> [PASS 1/2] Executing load_staging & load_dimensions (Run ID: {run_1_id})...")
    load_staging(run_id=run_1_id)
    load_dimensions(run_id=run_1_id)
    metrics_run_1 = get_warehouse_metrics()
    print(">>> [PASS 1/2] Completed successfully.")

    # -------------------------------------------------------------------------
    # PASS 2: Repeated Load to verify complete Idempotency (Zero Row Duplication)
    # -------------------------------------------------------------------------
    run_2_id = f"run_load_pass_2_{int(time.time())}"
    print(f"\n>>> [PASS 2/2] Re-executing load_staging & load_dimensions (Run ID: {run_2_id})...")
    load_staging(run_id=run_2_id)
    load_dimensions(run_id=run_2_id)
    metrics_run_2 = get_warehouse_metrics()
    print(">>> [PASS 2/2] Completed successfully.")

    # -------------------------------------------------------------------------
    # Comparison & Idempotency Audit Table
    # -------------------------------------------------------------------------
    print("\n" + "=" * 115)
    print("IDEMPOTENCY VERIFICATION AUDIT TABLE (PASS 1 vs PASS 2)")
    print("=" * 115)
    header = f"{'Table Name':<30} | {'Pass 1 Rows':>12} | {'Pass 2 Rows':>12} | {'Identical?':^10} | {'Min Key':^18} | {'Max Key':^18}"
    print(header)
    print("-" * 115)

    all_identical = True
    for tbl, r1 in metrics_run_1.items():
        r2 = metrics_run_2.get(tbl, {})
        c1 = r1.get("count", 0)
        c2 = r2.get("count", 0)
        min1 = r1.get("min_key", "None")
        min2 = r2.get("min_key", "None")
        max1 = r1.get("max_key", "None")
        max2 = r2.get("max_key", "None")

        is_same = (c1 == c2) and (min1 == min2) and (max1 == max2)
        if not is_same:
            all_identical = False

        status_str = "YES" if is_same else "MISMATCH"
        print(f"{tbl:<30} | {c1:>12,} | {c2:>12,} | {status_str:^10} | {min1:^18} | {max1:^18}")

    print("=" * 115)
    if all_identical:
        print(">> AUDIT RESULT: PERFECT IDEMPOTENCY CONFIRMED (Zero row count drift, identical surrogate keys).")
    else:
        print(">> AUDIT RESULT: WARNING - Row counts or keys drifted between runs!")
    print("=" * 115)

    # -------------------------------------------------------------------------
    # Query audit.pipeline_run_log to display execution records
    # -------------------------------------------------------------------------
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT run_id, task_name, rows_read, rows_loaded, status, duration_seconds 
                FROM audit.pipeline_run_log 
                ORDER BY log_id DESC 
                LIMIT 15;
                """
            )
            logs = cur.fetchall()
            print("\nRecent Pipeline Execution Audit Logs (audit.pipeline_run_log):")
            print(f"{'Run ID':<30} | {'Task Name':<28} | {'Read':>10} | {'Loaded':>10} | {'Status':<8} | {'Duration (s)':>12}")
            print("-" * 115)
            for row in reversed(logs):
                print(f"{row[0]:<30} | {row[1]:<28} | {row[2]:>10,} | {row[3]:>10,} | {row[4]:<8} | {float(row[5]):>12.2f}")
            print("-" * 115)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
