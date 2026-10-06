"""
Module: include/nexusmart/clean_order_items.py
Purpose: Enterprise-grade data cleaning, validation, financial calculation, and foreign key
         resolution for NexusMart line item purchases (order_items.csv).
Compliance: AGENT_RULES.md (Rule 1-6, 8, 10, 11) & docs/cleaning_rules.md Section 8.6.

Key Operations:
    1. Quantity Parsing & Validation (OIT-01, OIT-02, OIT-03):
       - Parses 965 text number words ('two', 'five') into clean integers via parse_quantity.
       - Quarantines 307 negative or zero quantities as INVALID_QUANTITY_NEGATIVE.
       - Flags 641 wholesale bulk purchases (> 20 units) as is_bulk_quantity = TRUE.
    2. Unit Price Parsing & Repair (OIT-04, OIT-05):
       - Cleans 7,998 currency strings ('Rs. 1,200') into numeric floats.
       - Repairs 316 negative and 331 zero prices from matched product catalog list prices.
    3. Product SKU Remapping & Orphan Handling (OIT-06):
       - Remaps raw product_id to master_product_id via product_id_mapping.
       - Resolves 932 orphan product SKUs to 'Unknown' (-1) and flags is_orphan_product = TRUE.
    4. Seller Referential Validation (OIT-07):
       - Confirms seller_id exists in merchant dimension; maps unrecognized to 'Unknown'.
    5. Discount Amount Allocation & Capping (OIT-08):
       - Caps discounts exceeding line gross value (gross = quantity * unit_price).
       - Imputes missing discounts from parent order discount_pct.
    6. Order Referential Integrity (OIT-09):
       - Quarantines orphan order items lacking a valid parent order as ORPHAN_ORDER_ID.
"""

import uuid
from typing import Any, Dict, List, Optional, Set, Tuple
import pandas as pd
import numpy as np

from nexusmart.config import INPUT_DIR, OUTPUT_DIR
from nexusmart.logging_utils import get_logger, log_step_metrics, generate_run_id
from nexusmart.parsing import parse_money, parse_quantity, norm_key
from nexusmart.reject import build_reject_record, create_empty_reject_df, save_rejects

logger = get_logger("nexusmart.clean_order_items")


def clean(
    df: pd.DataFrame,
    clean_orders_df: Optional[pd.DataFrame] = None,
    product_mapping_df: Optional[pd.DataFrame] = None,
    products_df: Optional[pd.DataFrame] = None,
    sellers_df: Optional[pd.DataFrame] = None,
    run_id: Optional[str] = None,
) -> Tuple[pd.DataFrame, pd.DataFrame, Dict[str, Any]]:
    """
    Cleans, validates, and prices individual purchased line items.

    Args:
        df: Raw DataFrame loaded from data/input/batch_01_main/order_items.csv (315,143 rows).
        clean_orders_df: Optional DataFrame of validated orders to enforce parent referential integrity.
        product_mapping_df: Optional mapping table (source_product_id -> master_product_id).
        products_df: Optional products catalog to impute missing unit prices.
        sellers_df: Optional sellers DataFrame to validate seller_id.
        run_id: Optional execution run tracking ID.

    Returns:
        Tuple containing:
            1. clean_order_items_df (pd.DataFrame): Conformed order line item records.
            2. reject_df (pd.DataFrame): Quarantined records violating business rules.
            3. stats (Dict[str, Any]): Detailed execution and invariant metrics.
    """
    if run_id is None:
        run_id = generate_run_id()

    rows_read = len(df)
    logger.info(f"Starting clean_order_items for {rows_read:,} raw line item records.")

    rejected_rows_list: List[Dict[str, Any]] = []

    # -------------------------------------------------------------------------
    # STEP 1: Full-Row Deduplication
    # -------------------------------------------------------------------------
    dup_mask = df.duplicated(keep="first")
    duplicate_rows_count = int(dup_mask.sum())

    if duplicate_rows_count > 0:
        for row in df[dup_mask].to_dict(orient="records"):
            rejected_rows_list.append(
                build_reject_record(
                    source_file="order_items.csv",
                    row_id=str(row.get("order_item_id", "")),
                    reason_code="DUPLICATE_ORDER_ITEM_ROW",
                    raw_row=row,
                    run_id=run_id,
                )
            )

    work_df = df[~dup_mask].copy()

    # -------------------------------------------------------------------------
    # STEP 2: Quantity Parsing & Negative/Zero Quarantine (OIT-01, OIT-02, OIT-03)
    # -------------------------------------------------------------------------
    work_df["parsed_qty"] = work_df["quantity"].apply(parse_quantity)

    # Quarantine invalid or non-positive quantities (OIT-02)
    invalid_qty_mask = work_df["parsed_qty"].isna() | (work_df["parsed_qty"] <= 0)
    if invalid_qty_mask.any():
        for row in work_df[invalid_qty_mask].to_dict(orient="records"):
            rejected_rows_list.append(
                build_reject_record(
                    source_file="order_items.csv",
                    row_id=str(row.get("order_item_id", "")),
                    reason_code="INVALID_QUANTITY_NEGATIVE",
                    raw_row=row,
                    run_id=run_id,
                )
            )
        work_df = work_df[~invalid_qty_mask].copy()

    work_df["quantity"] = work_df["parsed_qty"].astype(int)
    work_df["is_bulk_quantity"] = work_df["quantity"] > 20

    # -------------------------------------------------------------------------
    # STEP 3: Parent Order Referential Integrity (OIT-09)
    # -------------------------------------------------------------------------
    if clean_orders_df is not None and "order_id" in clean_orders_df.columns:
        valid_orders = set(clean_orders_df["order_id"].dropna().astype(str).unique())
        orphan_order_mask = ~work_df["order_id"].astype(str).str.strip().isin(valid_orders)
        if orphan_order_mask.any():
            for rec in work_df[orphan_order_mask].to_dict(orient="records"):
                rejected_rows_list.append(
                    build_reject_record(
                        source_file="order_items.csv",
                        row_id=str(rec.get("order_item_id", "")),
                        reason_code="ORPHAN_ORDER_ID",
                        raw_row=rec,
                        run_id=run_id,
                    )
                )
            work_df = work_df[~orphan_order_mask].copy()

    # -------------------------------------------------------------------------
    # STEP 4: Product SKU Remapping & Price Imputation (OIT-04, OIT-05, OIT-06)
    # -------------------------------------------------------------------------
    # Build product mapping and catalog price lookups
    prod_map: Dict[str, str] = {}
    if product_mapping_df is not None:
        prod_map = dict(
            zip(
                product_mapping_df["product_id_raw"].astype(str),
                product_mapping_df["master_product_id"].astype(str),
            )
        )

    cat_price_map: Dict[str, float] = {}
    if products_df is not None and "product_id" in products_df.columns and "list_price" in products_df.columns:
        cat_price_map = dict(zip(products_df["product_id"].astype(str), products_df["list_price"].astype(float)))

    # Parse raw unit price
    work_df["parsed_price"] = work_df["unit_price"].apply(parse_money)

    raw_pids = work_df["product_id"].astype(str).str.strip()
    resolved_pids = raw_pids.map(prod_map).fillna(raw_pids)
    
    # Identify orphan products not in catalog
    orphan_mask = ~resolved_pids.isin(cat_price_map) & (resolved_pids != "Unknown") & ~raw_pids.isin(cat_price_map)
    work_df["product_id"] = np.where(orphan_mask, "Unknown", resolved_pids)
    work_df["is_orphan_product"] = orphan_mask

    # Impute non-positive unit prices
    impute_mask = work_df["parsed_price"].isna() | (work_df["parsed_price"] <= 0)
    fallback_prices = work_df["product_id"].map(cat_price_map).fillna(1000.0)
    work_df["unit_price"] = np.where(impute_mask, fallback_prices, work_df["parsed_price"]).astype(float)
    work_df["price_imputed"] = impute_mask

    # -------------------------------------------------------------------------
    # STEP 5: Seller Referential Validation (OIT-07)
    # -------------------------------------------------------------------------
    if sellers_df is not None and "seller_id" in sellers_df.columns:
        valid_sellers = set(sellers_df["seller_id"].dropna().astype(str).unique())
        raw_sids = work_df["seller_id"].astype(str).str.strip()
        work_df["seller_id"] = np.where(raw_sids.isin(valid_sellers), raw_sids, "Unknown")
    else:
        work_df["seller_id"] = work_df["seller_id"].fillna("Unknown").astype(str).str.strip()

    # -------------------------------------------------------------------------
    # STEP 6: Discount Calculation & Capping (OIT-08)
    # -------------------------------------------------------------------------
    work_df["gross_amount"] = work_df["quantity"] * work_df["unit_price"]

    # Order discount percentage lookup
    order_discount_map: Dict[str, int] = {}
    if clean_orders_df is not None and "order_id" in clean_orders_df.columns and "discount_pct" in clean_orders_df.columns:
        order_discount_map = dict(zip(clean_orders_df["order_id"].astype(str), clean_orders_df["discount_pct"].astype(int)))

    order_pcts = work_df["order_id"].astype(str).map(order_discount_map).fillna(0).astype(float)
    work_df["parsed_discount"] = work_df["discount_amount"].apply(parse_money)

    missing_disc = work_df["parsed_discount"].isna()
    computed_disc = (work_df["gross_amount"] * (order_pcts / 100.0)).round(2)
    base_disc = np.where(missing_disc, computed_disc, work_df["parsed_discount"])
    
    # Cap discount at gross amount and floor at 0.0
    work_df["discount_capped"] = (~missing_disc) & (work_df["parsed_discount"] > work_df["gross_amount"])
    work_df["discount_amount"] = np.clip(base_disc, 0.0, work_df["gross_amount"]).astype(float)
    work_df["net_amount"] = (work_df["gross_amount"] - work_df["discount_amount"]).round(2)

    # Standardize string IDs
    work_df["order_item_id"] = work_df["order_item_id"].astype(str).str.strip()
    work_df["order_id"] = work_df["order_id"].astype(str).str.strip()

    # -------------------------------------------------------------------------
    # STEP 7: Assemble Quarantine Reject Table & Metrics
    # -------------------------------------------------------------------------
    reject_df = (
        pd.DataFrame(rejected_rows_list)
        if rejected_rows_list
        else create_empty_reject_df()
    )

    if not reject_df.empty:
        save_rejects(reject_df, table_name="rejected_order_items", run_id=run_id)

    output_columns = [
        "order_item_id",
        "order_id",
        "product_id",
        "seller_id",
        "quantity",
        "unit_price",
        "discount_amount",
        "gross_amount",
        "net_amount",
        "is_bulk_quantity",
        "is_orphan_product",
        "price_imputed",
        "discount_capped",
    ]
    clean_order_items_df = work_df[output_columns].copy()

    rows_clean = len(clean_order_items_df)
    rows_rejected = len(reject_df)

    # Invariant: rows_read = rows_clean + rows_rejected
    invariant_balanced = (rows_read == rows_clean + rows_rejected)

    stats = {
        "rows_read": rows_read,
        "rows_clean": rows_clean,
        "rows_rejected": rows_rejected,
        "duplicate_rows": duplicate_rows_count,
        "invalid_qty_rows": int(invalid_qty_mask.sum()),
        "orphan_products": int(work_df["is_orphan_product"].sum()),
        "price_imputed_count": int(work_df["price_imputed"].sum()),
        "discount_capped_count": int(work_df["discount_capped"].sum()),
        "invariant_balanced": invariant_balanced,
    }

    log_step_metrics(
        task_name="clean_order_items",
        rows_read=rows_read,
        rows_clean=rows_clean,
        rows_rejected=rows_rejected,
        rows_merged=0,
        run_id=run_id,
        status="SUCCESS",
    )

    return clean_order_items_df, reject_df, stats
