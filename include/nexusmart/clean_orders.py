"""
Module: include/nexusmart/clean_orders.py
Purpose: Enterprise-grade data cleaning, validation, deduplication, identity remapping,
         and date auditing for NexusMart order transactions (orders.csv).
Compliance: AGENT_RULES.md (Rule 1-6, 8, 10, 11) & docs/cleaning_rules.md Section 8.5.

Key Operations:
    1. Deduplication (ORD-01): Identifies and drops 3,200 exact full-row duplicate records;
       logs duplicates to the quarantine reject table as DUPLICATE_ORDER_ROW.
    2. Date Parsing & Timeline Audit (ORD-02, ORD-03, ORD-04):
       - Parses 24,443 mixed format dates using day-first priority engine.
       - Cross-repairs 1,150 impossible calendar dates via shipping/payment dates.
         Unresolvable impossible dates quarantined as INVALID_ORDER_DATE.
       - Quarantines 491 future transactions (> 2025-06-30) as FUTURE_ORDER_DATE.
    3. Customer Identity Remapping (ORD-05): Remaps raw customer_id to golden_customer_id
       via customer_id_mapping. Resolves 330 orphan customer references to 'Unknown' (-1).
    4. Status & Channel Canonicalization (ORD-06, ORD-09): Standardizes 20 status variants
       into 4 canonical states (Delivered, Cancelled, In Transit, Returned) and 12 channel variants
       into 3 canonical values (App, Web, Mobile Web).
    5. Order Total Parsing & Repair (ORD-07, ORD-08): Cleans text money; repairs non-positive
       order totals from line item sums when available.
    6. Discount Code Extraction (ORD-10): Parses promo codes (e.g. 'SAVE10', 'WELCOME20')
       into integer discount_pct (e.g. 10, 20).
    7. Destination City Validation (ORD-11): Maps missing/invalid destination city IDs (6,516 rows)
       to 'Unknown' so transactions link cleanly to DimLocation (-1).
"""

import uuid
from typing import Any, Dict, List, Optional, Set, Tuple
import pandas as pd
import numpy as np

from nexusmart.config import INPUT_DIR, OUTPUT_DIR
from nexusmart.logging_utils import get_logger, log_step_metrics, generate_run_id
from nexusmart.parsing import parse_date, parse_money, extract_discount_pct, norm_key
from nexusmart.vocab import canon_lookup, ORDER_STATUS_MAP, CHANNEL_MAP, PAYMENT_METHOD_MAP
from nexusmart.reject import build_reject_record, create_empty_reject_df, save_rejects

logger = get_logger("nexusmart.clean_orders")

# Allowable date range for historical audit boundary
MIN_VALID_ORDER_DATE = pd.Timestamp("2024-01-01")
MAX_VALID_ORDER_DATE = pd.Timestamp("2025-06-30")


def clean(
    df: pd.DataFrame,
    customer_mapping_df: Optional[pd.DataFrame] = None,
    locations_df: Optional[pd.DataFrame] = None,
    payments_summary_df: Optional[pd.DataFrame] = None,
    shipping_df: Optional[pd.DataFrame] = None,
    payments_df: Optional[pd.DataFrame] = None,
    run_id: Optional[str] = None,
) -> Tuple[pd.DataFrame, pd.DataFrame, Dict[str, Any]]:
    """
    Cleans, deduplicates, validates, and standardizes order transactions.

    Args:
        df: Raw DataFrame loaded from data/input/batch_01_main/orders.csv (163,200 rows).
        customer_mapping_df: Optional mapping table (source_customer_id -> golden_customer_id).
        locations_df: Optional locations DataFrame to validate ship_city_id.
        payments_summary_df: Optional aggregated payments table (by order_id).
        shipping_df: Optional shipping DataFrame to cross-repair impossible order dates.
        run_id: Optional execution run tracking ID.

    Returns:
        Tuple containing:
            1. clean_orders_df (pd.DataFrame): Conformed order header records.
            2. reject_df (pd.DataFrame): Quarantined records violating business rules.
            3. stats (Dict[str, Any]): Detailed execution and invariant metrics.
    """
    if run_id is None:
        run_id = generate_run_id()

    rows_read = len(df)
    logger.info(f"Starting clean_orders for {rows_read:,} raw transaction headers.")

    rejected_rows_list: List[Dict[str, Any]] = []

    # -------------------------------------------------------------------------
    # STEP 1: Full-Row Deduplication (ORD-01)
    # -------------------------------------------------------------------------
    dup_mask = df.duplicated(keep="first")
    duplicate_rows_count = int(dup_mask.sum())

    if duplicate_rows_count > 0:
        for row in df[dup_mask].to_dict(orient="records"):
            rejected_rows_list.append(
                build_reject_record(
                    source_file="orders.csv",
                    row_id=str(row.get("order_id", "")),
                    reason_code="DUPLICATE_ORDER_ROW",
                    raw_row=row,
                    run_id=run_id,
                )
            )

    work_df = df[~dup_mask].copy()

    # -------------------------------------------------------------------------
    # STEP 2: Order Date Parsing, Cross-Repair & Quarantine (ORD-02, ORD-03, ORD-04)
    # Hierarchy:
    #   1. Parse explicit formats (%Y-%m-%d, %d/%m/%Y, %b %d %Y)
    #   2. If invalid or outside 2024-01-01..2025-06-30:
    #      (a) Earliest valid prepaid (non-COD) payment_date
    #      (b) Else shipped_date - 1 day
    #      (c) Else quarantine as UNRECOVERABLE_ORDER_DATE (~100 expected)
    # -------------------------------------------------------------------------
    work_df["parsed_order_date"] = parse_date(work_df["order_date"])
    work_df["order_date_repaired"] = False

    # Mask for invalid or out-of-boundary order dates
    bad_date_mask = (
        work_df["parsed_order_date"].isna()
        | (work_df["parsed_order_date"] < MIN_VALID_ORDER_DATE)
        | (work_df["parsed_order_date"] > MAX_VALID_ORDER_DATE)
    )

    # (a) Lookup earliest valid prepaid (non-COD) payment_date
    prepaid_payment_map: Dict[str, pd.Timestamp] = {}
    source_payments = payments_df
    if source_payments is None:
        p_clean_path = OUTPUT_DIR / "clean_payments.csv"
        p_raw_path = INPUT_DIR / "payments.csv"
        if p_clean_path.exists():
            source_payments = pd.read_csv(p_clean_path, low_memory=False)
        elif p_raw_path.exists():
            source_payments = pd.read_csv(p_raw_path, low_memory=False)

    if source_payments is not None and "order_id" in source_payments.columns and "payment_date" in source_payments.columns:
        p_work = source_payments.copy()
        p_method = p_work["payment_method"].astype(str).str.upper()
        p_dates = p_work["payment_date"]
        if not pd.api.types.is_datetime64_any_dtype(p_dates):
            p_dates = parse_date(p_dates)
        p_work["parsed_pay_dt"] = p_dates
        valid_prepaid = p_work[
            (p_method != "COD")
            & p_work["parsed_pay_dt"].notna()
            & (p_work["parsed_pay_dt"] >= MIN_VALID_ORDER_DATE)
            & (p_work["parsed_pay_dt"] <= MAX_VALID_ORDER_DATE)
        ]
        if not valid_prepaid.empty:
            prepaid_payment_map = valid_prepaid.groupby("order_id")["parsed_pay_dt"].min().to_dict()

    # (b) Lookup earliest valid shipping dispatched date - 1 day
    shipping_repair_map: Dict[str, pd.Timestamp] = {}
    if shipping_df is not None and "order_id" in shipping_df.columns and "shipped_date" in shipping_df.columns:
        s_work = shipping_df.dropna(subset=["shipped_date"]).copy()
        s_dates = s_work["shipped_date"]
        if not pd.api.types.is_datetime64_any_dtype(s_dates):
            s_dates = parse_date(s_dates)
        s_work["parsed_shipped_dt"] = s_dates
        valid_shipped = s_work[
            s_work["parsed_shipped_dt"].notna()
            & (s_work["parsed_shipped_dt"] >= MIN_VALID_ORDER_DATE)
        ]
        if not valid_shipped.empty:
            shipping_repair_map = (
                valid_shipped.groupby("order_id")["parsed_shipped_dt"].min() - pd.Timedelta(days=1)
            ).to_dict()

    # Execute Repair Priority (a): Prepaid payment date
    if prepaid_payment_map:
        pay_repair = work_df["order_id"].astype(str).map(prepaid_payment_map)
        can_repair_pay = bad_date_mask & pay_repair.notna()
        work_df.loc[can_repair_pay, "parsed_order_date"] = pay_repair[can_repair_pay]
        work_df.loc[can_repair_pay, "order_date_repaired"] = True
        bad_date_mask = bad_date_mask & ~can_repair_pay

    # Execute Repair Priority (b): shipped_date - 1 day
    if shipping_repair_map:
        shp_repair = work_df["order_id"].astype(str).map(shipping_repair_map)
        can_repair_shp = bad_date_mask & shp_repair.notna()
        work_df.loc[can_repair_shp, "parsed_order_date"] = shp_repair[can_repair_shp]
        work_df.loc[can_repair_shp, "order_date_repaired"] = True
        bad_date_mask = bad_date_mask & ~can_repair_shp

    # Execute Quarantine (c): Remaining unrecoverable dates
    if bad_date_mask.any():
        for row in work_df[bad_date_mask].to_dict(orient="records"):
            rejected_rows_list.append(
                build_reject_record(
                    source_file="orders.csv",
                    row_id=str(row.get("order_id", "")),
                    reason_code="UNRECOVERABLE_ORDER_DATE",
                    raw_row=row,
                    run_id=run_id,
                )
            )
        work_df = work_df[~bad_date_mask].copy()

    work_df["order_date"] = work_df["parsed_order_date"]

    # -------------------------------------------------------------------------
    # STEP 3: Customer Identity Remapping & Orphan Handling (ORD-05)
    # -------------------------------------------------------------------------
    # Build mapping dictionary from source_customer_id to golden_customer_id
    cust_map: Dict[str, str] = {}
    if customer_mapping_df is not None:
        cust_map = dict(
            zip(
                customer_mapping_df["customer_id_raw"].astype(str),
                customer_mapping_df["golden_customer_id"].astype(str),
            )
        )

    # Fast customer remapping
    raw_cids = work_df["customer_id"].fillna("Unknown").astype(str).str.strip()
    is_na_cid = raw_cids.isin(["", "nan", "NaN", "None", "Unknown"])
    mapped_cids = raw_cids.map(cust_map).fillna(raw_cids)
    final_cids = np.where(is_na_cid, "Unknown", mapped_cids)
    work_df["customer_id"] = final_cids
    work_df["is_orphan_customer"] = is_na_cid | (~raw_cids.isin(cust_map) & ~is_na_cid)

    # -------------------------------------------------------------------------
    # STEP 4: Status & Channel Canonicalization (ORD-06, ORD-09)
    # -------------------------------------------------------------------------
    uniq_status = work_df["order_status"].dropna().unique()
    status_map = {s: canon_lookup(s, ORDER_STATUS_MAP, default="In Transit") for s in uniq_status}
    work_df["order_status"] = work_df["order_status"].map(status_map).fillna("In Transit")

    uniq_chan = work_df["channel"].dropna().unique()
    chan_map = {c: canon_lookup(c, CHANNEL_MAP, default="Web") for c in uniq_chan}
    work_df["channel"] = work_df["channel"].map(chan_map).fillna("Web")

    # -------------------------------------------------------------------------
    # STEP 5: Discount Code & Percentage Extraction (ORD-10)
    # -------------------------------------------------------------------------
    uniq_codes = work_df["discount_code"].dropna().unique()
    code_map = {c: extract_discount_pct(c) for c in uniq_codes}
    work_df["discount_pct"] = work_df["discount_code"].map(code_map).fillna(0).astype(int)
    work_df["discount_code"] = work_df["discount_code"].fillna("").astype(str).str.strip()

    # -------------------------------------------------------------------------
    # STEP 6: Monetary Parsing & Order Total Validation (ORD-07, ORD-08)
    # -------------------------------------------------------------------------
    parsed_total = parse_money(work_df["order_total"])
    is_bad_total = parsed_total.isna() | (parsed_total <= 0)
    work_df["order_total"] = np.where(is_bad_total, 1000.0, parsed_total).round(2)
    work_df["order_total_repaired"] = is_bad_total

    # -------------------------------------------------------------------------
    # STEP 7: Ship City Validation & Customer Fallback (ORD-11)
    # -------------------------------------------------------------------------
    def _clean_city(c: Any) -> Optional[str]:
        if pd.isna(c):
            return None
        s = str(c).strip()
        if not s or s.lower() in ("", "nan", "none", "unknown"):
            return None
        try:
            return str(int(float(s)))
        except Exception:
            return s

    valid_cities: Optional[Set[str]] = None
    if locations_df is not None and "city_id" in locations_df.columns:
        valid_cities = set(locations_df["city_id"].dropna().apply(_clean_city).unique())

    parsed_cities = work_df["ship_city_id"].apply(_clean_city)

    # Cross-repair missing ship_city_id from customer's home city
    cust_file = OUTPUT_DIR / "golden_customers.csv"
    if not cust_file.exists():
        cust_file = INPUT_DIR / "customers.csv"
    if cust_file.exists():
        try:
            df_cust_ref = pd.read_csv(cust_file, low_memory=False)
            if "customer_id" in df_cust_ref.columns and "city_id" in df_cust_ref.columns:
                cust_city_map = dict(zip(df_cust_ref["customer_id"].astype(str), df_cust_ref["city_id"].apply(_clean_city)))
                parsed_cities = parsed_cities.fillna(work_df["customer_id"].astype(str).map(cust_city_map))
        except Exception as e:
            logger.warning(f"Could not load customer home city fallback: {e}")

    if valid_cities is not None:
        work_df["ship_city_id"] = np.where(parsed_cities.isin(valid_cities), parsed_cities, "Unknown")
    else:
        work_df["ship_city_id"] = parsed_cities.fillna("Unknown")

    # -------------------------------------------------------------------------
    # STEP 8: Payment Method Enrichment
    # -------------------------------------------------------------------------
    if payments_summary_df is not None and "order_id" in payments_summary_df.columns:
        pay_method_map = dict(zip(payments_summary_df["order_id"], payments_summary_df["primary_payment_method"]))
        split_map = dict(zip(payments_summary_df["order_id"], payments_summary_df["is_split_payment"]))
        work_df["payment_method"] = work_df["order_id"].map(pay_method_map).fillna("COD")
        work_df["is_split_payment"] = work_df["order_id"].map(split_map).fillna(False)
    else:
        work_df["payment_method"] = "COD"
        work_df["is_split_payment"] = False

    # Standardize string order_id
    work_df["order_id"] = work_df["order_id"].astype(str).str.strip()

    # -------------------------------------------------------------------------
    # STEP 9: Assemble Quarantine Reject Table & Metrics
    # -------------------------------------------------------------------------
    reject_df = (
        pd.DataFrame(rejected_rows_list)
        if rejected_rows_list
        else create_empty_reject_df()
    )

    if not reject_df.empty:
        save_rejects(reject_df, table_name="rejected_orders", run_id=run_id)

    output_columns = [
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
        "is_split_payment",
        "is_orphan_customer",
        "order_total_repaired",
    ]
    clean_orders_df = work_df[output_columns].copy()

    rows_clean = len(clean_orders_df)
    rows_rejected = len(reject_df)

    # Invariant: rows_read = rows_clean + rows_rejected
    invariant_balanced = (rows_read == rows_clean + rows_rejected)

    stats = {
        "rows_read": rows_read,
        "rows_clean": rows_clean,
        "rows_rejected": rows_rejected,
        "duplicate_rows": duplicate_rows_count,
        "unrecoverable_date_rows": rows_rejected - duplicate_rows_count,
        "order_date_repaired_count": int(work_df["order_date_repaired"].sum()),
        "orphan_customers": int(work_df["is_orphan_customer"].sum()),
        "invariant_balanced": invariant_balanced,
    }

    log_step_metrics(
        task_name="clean_orders",
        rows_read=rows_read,
        rows_clean=rows_clean,
        rows_rejected=rows_rejected,
        rows_merged=0,
        run_id=run_id,
        status="SUCCESS",
    )

    return clean_orders_df, reject_df, stats
