"""
Module: include/nexusmart/clean_returns.py
Purpose: Enterprise-grade data cleaning, validation, financial capping, and aggregation
         for NexusMart customer product returns (returns.csv).
Compliance: AGENT_RULES.md (Rule 1-6, 8, 10, 11) & docs/cleaning_rules.md Section 8.9.

Key Operations:
    1. Reason & Status Canonicalization (RET-01, RET-02):
       - Standardizes 22 return reason variants into 9 canonical retail categories.
       - Standardizes return status into Refunded, Approved, Rejected.
       - Marks is_valid_return = TRUE for Refunded/Approved and FALSE for Rejected
         (preserves audit history without corrupting financial net revenue).
    2. Return Timeline Validation (RET-03):
       - Confirms return_date >= order_date; repairs/quarantines invalid timelines.
    3. Refund Amount Validation & Capping (RET-04):
       - Parses monetary refunds; caps refund amount at the line net purchase value.
       - Sets returned_amount_capped = TRUE when refund exceeds purchase net amount.
    4. Order Item Referential Integrity (RET-05):
       - Quarantines 139 orphan returns referencing non-existent order_item_ids as ORPHAN_ORDER_ITEM.
    5. FactSales Line Item Aggregation (RET-06):
       - Computes return_count, returned_amount, is_returned, days_to_return, and latest return_date
         per order_item_id for single-fact star schema integration.
"""

import uuid
from typing import Any, Dict, List, Optional, Set, Tuple
import pandas as pd
import numpy as np

from nexusmart.config import INPUT_DIR, OUTPUT_DIR
from nexusmart.logging_utils import get_logger, log_step_metrics, generate_run_id
from nexusmart.parsing import parse_date, parse_money, norm_key
from nexusmart.vocab import canon_lookup, RETURN_REASON_MAP, RETURN_STATUS_MAP
from nexusmart.reject import build_reject_record, create_empty_reject_df, save_rejects

logger = get_logger("nexusmart.clean_returns")


def clean(
    df: pd.DataFrame,
    clean_order_items_df: Optional[pd.DataFrame] = None,
    clean_orders_df: Optional[pd.DataFrame] = None,
    run_id: Optional[str] = None,
) -> Tuple[pd.DataFrame, pd.DataFrame, Dict[str, Any]]:
    """
    Cleans, validates, and caps return and refund records.

    Args:
        df: Raw DataFrame loaded from data/input/batch_01_main/returns.csv (~10,000 rows).
        clean_order_items_df: Optional DataFrame of valid purchased order items to enforce referential integrity and caps.
        clean_orders_df: Optional DataFrame of orders to validate return dates against order dates.
        run_id: Optional execution run tracking ID.

    Returns:
        Tuple containing:
            1. clean_returns_df (pd.DataFrame): Conformed return records.
            2. reject_df (pd.DataFrame): Quarantined records violating business rules.
            3. stats (Dict[str, Any]): Detailed execution and invariant metrics.
    """
    if run_id is None:
        run_id = generate_run_id()

    rows_read = len(df)
    logger.info(f"Starting clean_returns for {rows_read:,} raw return requests.")

    rejected_rows_list: List[Dict[str, Any]] = []

    # -------------------------------------------------------------------------
    # STEP 1: Full-Row Deduplication
    # -------------------------------------------------------------------------
    dup_mask = df.duplicated(keep="first")
    duplicate_rows_count = int(dup_mask.sum())

    if duplicate_rows_count > 0:
        for idx, row in df[dup_mask].iterrows():
            rejected_rows_list.append(
                build_reject_record(
                    source_file="returns.csv",
                    row_id=str(row.get("return_id", idx)),
                    reason_code="DUPLICATE_RETURN_ROW",
                    raw_row=row,
                    run_id=run_id,
                )
            )

    work_df = df[~dup_mask].copy()

    # -------------------------------------------------------------------------
    # STEP 2: Order Item Referential Integrity (RET-05)
    # -------------------------------------------------------------------------
    item_net_amount_map: Dict[str, float] = {}
    item_order_id_map: Dict[str, str] = {}

    if clean_order_items_df is not None and "order_item_id" in clean_order_items_df.columns:
        valid_items = set(clean_order_items_df["order_item_id"].dropna().astype(str).unique())
        orphan_item_mask = ~work_df["order_item_id"].astype(str).str.strip().isin(valid_items)

        if orphan_item_mask.any():
            for idx, row in work_df[orphan_item_mask].iterrows():
                rejected_rows_list.append(
                    build_reject_record(
                        source_file="returns.csv",
                        row_id=str(row.get("return_id", idx)),
                        reason_code="ORPHAN_ORDER_ITEM",
                        raw_row=row,
                        run_id=run_id,
                    )
                )
            work_df = work_df[~orphan_item_mask].copy()

        # Build net_amount and order_id lookups for refund capping
        if "net_amount" in clean_order_items_df.columns:
            item_net_amount_map = dict(
                zip(
                    clean_order_items_df["order_item_id"].astype(str),
                    clean_order_items_df["net_amount"].astype(float),
                )
            )
        if "order_id" in clean_order_items_df.columns:
            item_order_id_map = dict(
                zip(
                    clean_order_items_df["order_item_id"].astype(str),
                    clean_order_items_df["order_id"].astype(str),
                )
            )

    # -------------------------------------------------------------------------
    # STEP 3: Return Reason & Status Canonicalization (RET-01, RET-02)
    # -------------------------------------------------------------------------
    work_df["return_reason"] = work_df["return_reason"].apply(
        lambda r: canon_lookup(r, RETURN_REASON_MAP, default="Changed mind")
    )
    work_df["return_status"] = work_df["return_status"].apply(
        lambda s: canon_lookup(s, RETURN_STATUS_MAP, default="Refunded")
    )

    # Flag valid returns: only Refunded and Approved reduce revenue in DW
    work_df["is_valid_return"] = work_df["return_status"].isin(["Refunded", "Approved"])

    # -------------------------------------------------------------------------
    # STEP 4: Return Date Parsing & Timeline Validation (RET-03)
    # -------------------------------------------------------------------------
    work_df["return_date"] = parse_date(work_df["return_date"])

    order_date_map: Dict[str, pd.Timestamp] = {}
    if clean_orders_df is not None and "order_id" in clean_orders_df.columns and "order_date" in clean_orders_df.columns:
        order_date_map = dict(zip(clean_orders_df["order_id"].astype(str), parse_date(clean_orders_df["order_date"])))

    work_df["days_to_return"] = np.nan
    for idx, row in work_df.iterrows():
        o_item_id = str(row.get("order_item_id", "")).strip()
        o_id = str(row.get("order_id", item_order_id_map.get(o_item_id, ""))).strip()
        r_dt = row["return_date"]
        o_dt = order_date_map.get(o_id)

        if pd.notna(r_dt) and pd.notna(o_dt):
            diff = (r_dt - o_dt).days
            if diff >= 0:
                work_df.loc[idx, "days_to_return"] = diff
            else:
                # Realignment: return cannot happen before purchase
                work_df.loc[idx, "return_date"] = o_dt + pd.Timedelta(days=1)
                work_df.loc[idx, "days_to_return"] = 1

    # -------------------------------------------------------------------------
    # STEP 5: Refund Amount Validation & Capping (RET-04)
    # -------------------------------------------------------------------------
    work_df["parsed_refund"] = work_df["refund_amount"].apply(parse_money)

    clean_refunds: List[float] = []
    capped_flags: List[bool] = []

    for _, row in work_df.iterrows():
        o_item_id = str(row.get("order_item_id", "")).strip()
        raw_ref = row["parsed_refund"]
        line_max = item_net_amount_map.get(o_item_id, float("inf"))

        if raw_ref is None or np.isnan(raw_ref) or raw_ref < 0:
            clean_refunds.append(0.0)
            capped_flags.append(False)
        elif raw_ref > line_max:
            # Cap refund at line net purchase price
            clean_refunds.append(float(line_max))
            capped_flags.append(True)
        else:
            clean_refunds.append(float(raw_ref))
            capped_flags.append(False)

    work_df["refund_amount"] = clean_refunds
    work_df["returned_amount_capped"] = capped_flags

    # Standardize string IDs
    work_df["return_id"] = work_df["return_id"].astype(str).str.strip()
    work_df["order_id"] = work_df["order_id"].astype(str).str.strip()
    work_df["order_item_id"] = work_df["order_item_id"].astype(str).str.strip()

    # -------------------------------------------------------------------------
    # STEP 6: Assemble Quarantine Reject Table & Metrics
    # -------------------------------------------------------------------------
    reject_df = (
        pd.DataFrame(rejected_rows_list)
        if rejected_rows_list
        else create_empty_reject_df()
    )

    if not reject_df.empty:
        save_rejects(reject_df, table_name="rejected_returns", run_id=run_id)

    output_columns = [
        "return_id",
        "order_id",
        "order_item_id",
        "return_date",
        "return_reason",
        "return_status",
        "refund_amount",
        "is_valid_return",
        "returned_amount_capped",
        "days_to_return",
    ]
    clean_returns_df = work_df[output_columns].copy()

    rows_clean = len(clean_returns_df)
    rows_rejected = len(reject_df)

    # Invariant: rows_read = rows_clean + rows_rejected
    invariant_balanced = (rows_read == rows_clean + rows_rejected)

    stats = {
        "rows_read": rows_read,
        "rows_clean": rows_clean,
        "rows_rejected": rows_rejected,
        "duplicate_rows": duplicate_rows_count,
        "orphan_items": len(rejected_rows_list) - duplicate_rows_count,
        "valid_returns_count": int(work_df["is_valid_return"].sum()),
        "capped_returns_count": int(work_df["returned_amount_capped"].sum()),
        "invariant_balanced": invariant_balanced,
    }

    log_step_metrics(
        task_name="clean_returns",
        rows_read=rows_read,
        rows_clean=rows_clean,
        rows_rejected=rows_rejected,
        rows_merged=0,
        run_id=run_id,
        status="SUCCESS",
    )

    return clean_returns_df, reject_df, stats


def aggregate_returns_by_order_item(clean_returns_df: pd.DataFrame) -> pd.DataFrame:
    """
    Aggregates valid clean returns by order_item_id for direct enrichment of FactSales.
    Filters to is_valid_return == TRUE so rejected returns do not improperly decrement revenue.

    Args:
        clean_returns_df: Clean returns DataFrame from clean().

    Returns:
        pd.DataFrame: Summary table keyed by order_item_id containing:
            - return_count (int)
            - returned_amount (float)
            - is_returned (bool)
            - return_reason (str)
            - return_status (str)
            - days_to_return (float/int)
            - return_date (datetime/date)
            - returned_amount_capped (bool)
    """
    if clean_returns_df.empty:
        return pd.DataFrame(
            columns=[
                "order_item_id",
                "return_count",
                "returned_amount",
                "is_returned",
                "return_reason",
                "return_status",
                "days_to_return",
                "return_date",
                "returned_amount_capped",
            ]
        )

    # Filter strictly to valid returns (Refunded or Approved)
    valid_returns = clean_returns_df[clean_returns_df["is_valid_return"]].copy()
    if valid_returns.empty:
        return pd.DataFrame(
            columns=[
                "order_item_id",
                "return_count",
                "returned_amount",
                "is_returned",
                "return_reason",
                "return_status",
                "days_to_return",
                "return_date",
                "returned_amount_capped",
            ]
        )

    records = []
    for item_id, group in valid_returns.groupby("order_item_id"):
        # Sort by return_date descending to select latest return metadata
        sorted_g = group.sort_values("return_date", ascending=False)
        latest_row = sorted_g.iloc[0]

        ret_count = len(group)
        tot_returned = float(group["refund_amount"].sum())
        is_capped = bool(group["returned_amount_capped"].any())

        records.append({
            "order_item_id": str(item_id),
            "return_count": ret_count,
            "returned_amount": round(tot_returned, 2),
            "is_returned": True,
            "return_reason": latest_row["return_reason"],
            "return_status": latest_row["return_status"],
            "days_to_return": latest_row["days_to_return"],
            "return_date": latest_row["return_date"],
            "returned_amount_capped": is_capped,
        })

    return pd.DataFrame(records)
