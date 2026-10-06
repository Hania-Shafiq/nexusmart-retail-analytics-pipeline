"""
Module: include/nexusmart/clean_payments.py
Purpose: Enterprise-grade data cleaning, validation, deduplication, and settlement
         aggregation for NexusMart customer payments (payments.csv).
Compliance: AGENT_RULES.md (Rule 1-6, 8, 10, 11) & docs/cleaning_rules.md Section 8.7.

Key Operations:
    1. Deduplication (PAY-01): Detects 3,296 exact full-row duplicate payment transactions;
       logs duplicates to the quarantine reject table as DUPLICATE_PAYMENT_ROW and drops
       them so each transaction is distinct.
    2. Invalid Amount Quarantine (PAY-02): Identifies and quarantines 671 negative amounts
       and 165 zero amounts as INVALID_PAYMENT_AMOUNT.
    3. Date Normalization (PAY-03): Parses mixed format and textual dates using priority engine;
       coerces unparseable dates to NaT (with optional cross-repair from order_date).
    4. Method Standardization (PAY-04): Standardizes 22 payment method variants into canonical
       channels: COD, Card, JazzCash, EasyPaisa, Bank Transfer.
    5. Status Standardization (PAY-05): Standardizes 17 payment status variations into
       canonical states: Paid, Pending, Refunded, Cancelled, Failed.
    6. Multi-Payment Order Aggregation (PAY-06): Computes per-order primary payment method
       (highest paid amount) and sets is_split_payment = TRUE for split payment orders (7,892 orders).
"""

import uuid
from typing import Any, Dict, List, Optional, Set, Tuple
import pandas as pd
import numpy as np

from nexusmart.config import INPUT_DIR, OUTPUT_DIR
from nexusmart.logging_utils import get_logger, log_step_metrics, generate_run_id
from nexusmart.parsing import parse_date, parse_money, norm_key
from nexusmart.vocab import canon_lookup, PAYMENT_METHOD_MAP, PAYMENT_STATUS_MAP
from nexusmart.reject import build_reject_record, create_empty_reject_df, save_rejects

logger = get_logger("nexusmart.clean_payments")


def clean(
    df: pd.DataFrame,
    orders_df: Optional[pd.DataFrame] = None,
    run_id: Optional[str] = None,
) -> Tuple[pd.DataFrame, pd.DataFrame, Dict[str, Any]]:
    """
    Cleans, deduplicates, and validates payment transactions.

    Args:
        df: Raw DataFrame loaded from data/input/batch_01_main/payments.csv (168,111 rows).
        orders_df: Optional DataFrame of orders to cross-verify order_id and order_date.
        run_id: Optional execution run tracking ID.

    Returns:
        Tuple containing:
            1. clean_payments_df (pd.DataFrame): Clean individual payment transactions.
            2. reject_df (pd.DataFrame): Quarantined records violating business rules.
            3. stats (Dict[str, Any]): Detailed execution and invariant metrics.
    """
    if run_id is None:
        run_id = generate_run_id()

    rows_read = len(df)
    logger.info(f"Starting clean_payments for {rows_read:,} raw transaction records.")

    rejected_rows_list: List[Dict[str, Any]] = []

    # -------------------------------------------------------------------------
    # STEP 1: Full-Row Deduplication (PAY-01)
    # -------------------------------------------------------------------------
    # Identify exact duplicate rows across all columns
    dup_mask = df.duplicated(keep="first")
    duplicate_rows_count = int(dup_mask.sum())

    if duplicate_rows_count > 0:
        for row in df[dup_mask].to_dict(orient="records"):
            rejected_rows_list.append(
                build_reject_record(
                    source_file="payments.csv",
                    row_id=str(row.get("payment_id", "")),
                    reason_code="DUPLICATE_PAYMENT_ROW",
                    raw_row=row,
                    run_id=run_id,
                )
            )

    work_df = df[~dup_mask].copy()

    # -------------------------------------------------------------------------
    # STEP 2: Monetary Parsing & Invalid Amount Quarantine (PAY-02)
    # -------------------------------------------------------------------------
    work_df["parsed_amount"] = parse_money(work_df["amount"])

    # Quarantine negative or zero amounts (corrupted ledger settlements)
    invalid_amount_mask = work_df["parsed_amount"].isna() | (work_df["parsed_amount"] <= 0)
    if invalid_amount_mask.any():
        for row in work_df[invalid_amount_mask].to_dict(orient="records"):
            rejected_rows_list.append(
                build_reject_record(
                    source_file="payments.csv",
                    row_id=str(row.get("payment_id", "")),
                    reason_code="INVALID_PAYMENT_AMOUNT",
                    raw_row=row,
                    run_id=run_id,
                )
            )
        work_df = work_df[~invalid_amount_mask].copy()

    work_df["amount"] = work_df["parsed_amount"].astype(float)

    # -------------------------------------------------------------------------
    # STEP 3: Payment Method & Status Canonicalization (PAY-04, PAY-05)
    # -------------------------------------------------------------------------
    unique_methods = work_df["payment_method"].dropna().unique()
    method_lookup = {m: canon_lookup(m, PAYMENT_METHOD_MAP, default="COD") for m in unique_methods}
    work_df["payment_method"] = work_df["payment_method"].map(method_lookup).fillna("COD")

    unique_statuses = work_df["payment_status"].dropna().unique()
    status_lookup = {s: canon_lookup(s, PAYMENT_STATUS_MAP, default="Pending") for s in unique_statuses}
    work_df["payment_status"] = work_df["payment_status"].map(status_lookup).fillna("Pending")

    # -------------------------------------------------------------------------
    # STEP 4: Date Parsing & Timeline Cross-Repair (PAY-03)
    # -------------------------------------------------------------------------
    work_df["payment_date"] = parse_date(work_df["payment_date"])

    # If orders_df is provided, cross-repair missing payment dates from order_date
    if orders_df is not None and "order_id" in orders_df.columns and "order_date" in orders_df.columns:
        order_date_map = dict(zip(orders_df["order_id"], parse_date(orders_df["order_date"])))
        missing_dt_mask = work_df["payment_date"].isna()
        if missing_dt_mask.any():
            for idx, row in work_df[missing_dt_mask].iterrows():
                o_id = row.get("order_id")
                if o_id in order_date_map and pd.notna(order_date_map[o_id]):
                    work_df.loc[idx, "payment_date"] = order_date_map[o_id]

    # Standardize string fields
    work_df["payment_id"] = work_df["payment_id"].astype(str).str.strip()
    work_df["order_id"] = work_df["order_id"].astype(str).str.strip()

    # -------------------------------------------------------------------------
    # STEP 5: Assemble Quarantine Reject Table
    # -------------------------------------------------------------------------
    reject_df = (
        pd.DataFrame(rejected_rows_list)
        if rejected_rows_list
        else create_empty_reject_df()
    )

    if not reject_df.empty:
        save_rejects(reject_df, table_name="rejected_payments", run_id=run_id)

    output_columns = [
        "payment_id",
        "order_id",
        "payment_date",
        "payment_method",
        "payment_status",
        "amount",
    ]
    clean_payments_df = work_df[output_columns].copy()

    rows_clean = len(clean_payments_df)
    rows_rejected = len(reject_df)

    # Invariant: rows_read = rows_clean + rows_rejected
    invariant_balanced = (rows_read == rows_clean + rows_rejected)

    stats = {
        "rows_read": rows_read,
        "rows_clean": rows_clean,
        "rows_rejected": rows_rejected,
        "duplicate_rows": duplicate_rows_count,
        "invalid_amount_rows": int(invalid_amount_mask.sum()),
        "invariant_balanced": invariant_balanced,
    }

    log_step_metrics(
        task_name="clean_payments",
        rows_read=rows_read,
        rows_clean=rows_clean,
        rows_rejected=rows_rejected,
        rows_merged=0,
        run_id=run_id,
        status="SUCCESS",
    )

    return clean_payments_df, reject_df, stats


def aggregate_payments_by_order(clean_payments_df: pd.DataFrame) -> pd.DataFrame:
    """
    Aggregates cleaned payment transactions by order_id to produce order-level payment attributes.
    Computes primary payment method, total paid amount, payment count, and split payment flag.

    Args:
        clean_payments_df: Clean payments DataFrame from clean().

    Returns:
        pd.DataFrame: Order-level payment summary table indexed by order_id.
    """
    if clean_payments_df.empty:
        return pd.DataFrame(
            columns=["order_id", "primary_payment_method", "total_paid_amount", "is_split_payment", "payment_count"]
        )

    # Fast vectorized aggregation
    # 1. Total paid amount (sum of amount where payment_status == 'Paid')
    paid_mask = clean_payments_df["payment_status"] == "Paid"
    paid_df = clean_payments_df[paid_mask]
    tot_paid_series = paid_df.groupby("order_id")["amount"].sum()

    # 2. Payment count per order
    counts = clean_payments_df.groupby("order_id").size()

    # 3. Primary payment method: sort by paid status descending, then amount descending
    sorted_df = clean_payments_df.assign(
        is_paid_sort=(clean_payments_df["payment_status"] == "Paid").astype(int)
    ).sort_values(
        by=["order_id", "is_paid_sort", "amount"],
        ascending=[True, False, False]
    )
    primary_methods = sorted_df.drop_duplicates(subset=["order_id"]).set_index("order_id")["payment_method"]

    # 4. Assemble clean summary DataFrame
    order_ids = counts.index
    summary_df = pd.DataFrame({
        "order_id": order_ids,
        "primary_payment_method": primary_methods.reindex(order_ids).fillna("COD").values,
        "total_paid_amount": tot_paid_series.reindex(order_ids).fillna(0.0).round(2).values,
        "is_split_payment": (counts.values > 1),
        "payment_count": counts.values,
    })

    return summary_df
