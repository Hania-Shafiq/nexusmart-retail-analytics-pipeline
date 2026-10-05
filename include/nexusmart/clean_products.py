"""
Module: include/nexusmart/clean_products.py
Purpose: Enterprise-grade data cleaning, validation, enrichment, and master identity
         resolution for NexusMart catalog products (products.csv).
Compliance: AGENT_RULES.md (Rule 1-6, 8, 10, 11) & docs/cleaning_rules.md Section 4.2 & 8.4.

Key Operations:
    1. Category Normalization (PRD-01): Collapses 74 raw category spelling/alias
       variants into the 12 canonical retail domains using vocab.CATEGORY_MAP.
    2. Sub-Category Standardization: Reconciles secondary taxonomy; borrows missing
       subcategories from duplicate listing siblings, and imputes remaining nulls to
       '<Category> Essentials'.
    3. Brand Extraction & Standardization: Cleans 16 known brands; recovers 100% of
       the 392 missing brands directly from product name prefixes.
    4. Monetary Parsing & Price Repair (PRD-02, PRD-03): Converts 'Rs. 1,200' strings
       to numeric decimals; repairs 4 negative and 4 zero prices via absolute value /
       referenced order_items unit prices / category median list prices.
    5. Cost Price Imputation & Margin Flagging (PRD-04, PRD-05): Imputes missing costs
       via category-specific median cost-to-list ratios; flags negative-margin products
       where cost >= list price without silently altering raw catalog acquisition costs.
    6. Package Weight Validation (PRD-06): Fixes negative weights by taking absolute
       value (or multiplying by -1); imputes missing weights from category medians;
       flags extreme physical shipping outliers (> 50 kg).
    7. Seller ID Referential Validation: Confirms seller IDs exist in sellers dimension.
    8. Master Product Resolution (PRD-07): Strips commercial listing suffixes ('- New',
       '(2024)', 'Pro', 'Original') to cluster near-identical listings across sellers;
       assigns the earliest alphanumeric product_id as master_product_id and generates
       the cross-reference mapping table.
"""

import re
import uuid
from typing import Any, Dict, List, Optional, Set, Tuple
import pandas as pd
import numpy as np

from nexusmart.config import INPUT_DIR, OUTPUT_DIR
from nexusmart.logging_utils import get_logger, log_step_metrics, generate_run_id
from nexusmart.parsing import parse_money, norm_key
from nexusmart.vocab import canon_lookup, CATEGORY_MAP
from nexusmart.reject import build_reject_record, create_empty_reject_df, save_rejects

logger = get_logger("nexusmart.clean_products")

# 16 standard commercial manufacturer brands active on NexusMart
KNOWN_BRANDS: List[str] = [
    "NexusChoice", "Generic", "Zeta", "Orion", "FashPro", "HomePro",
    "ElecPro", "MobiPro", "BeauPro", "FootPro", "SporPro", "GrocPro",
    "AutoPro", "HealPro", "ToysPro", "BookPro"
]

# Regex pattern to strip common marketplace marketing suffixes added by multiple sellers
SUFFIX_REGEX = re.compile(r"\s*(-\s*new|\(2024\)|pro|original)\s*$", re.IGNORECASE)


def normalize_product_title(title: Any) -> str:
    """
    Normalizes a product name for deduplication clustering.
    Strips trailing commercial marketing suffixes ('- New', '(2024)', 'Pro', 'Original'),
    collapses whitespace, and converts to lowercase.

    Args:
        title: Raw product title string.

    Returns:
        str: Cleaned, normalized title token.
    """
    if not isinstance(title, str) or not title.strip():
        return ""
    # Convert to lowercase and trim leading/trailing whitespace
    s = title.lower().strip()
    # Collapse multiple spaces or tabs into a single clean space
    s = re.sub(r"\s+", " ", s)
    # Strip marketing edition suffixes added by cross-listing sellers
    s = SUFFIX_REGEX.sub("", s)
    return s.strip()


def extract_brand_from_title(title: Any, existing_brand: Any) -> str:
    """
    Standardizes the product brand. If the brand is missing or null, extracts
    the brand name from the first word of the product title if it matches
    one of the 16 known platform brands.

    Args:
        title: Product title (e.g. 'MobiPro USB-C Cable L740').
        existing_brand: Current brand value (may be null/NaN or whitespace).

    Returns:
        str: Cleaned canonical brand name.
    """
    # If already populated and valid string, clean whitespace
    if pd.notna(existing_brand) and str(existing_brand).strip() and str(existing_brand).lower() != "nan":
        b_clean = str(existing_brand).strip()
        # Match case-insensitively with known brands
        for kb in KNOWN_BRANDS:
            if b_clean.lower() == kb.lower():
                return kb
        return b_clean.title()

    # If brand is missing, extract from the first word of the product name
    if isinstance(title, str) and title.strip():
        first_word = title.strip().split()[0]
        for kb in KNOWN_BRANDS:
            if first_word.lower() == kb.lower():
                return kb

    return "Generic"


def clean(
    df: pd.DataFrame,
    sellers_df: Optional[pd.DataFrame] = None,
    order_items_df: Optional[pd.DataFrame] = None,
    run_id: Optional[str] = None,
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, Dict[str, Any]]:
    """
    Executes the complete product cleaning, enrichment, validation, and master resolution pipeline.

    Args:
        df: Raw DataFrame loaded from data/input/batch_01_main/products.csv (3,200 rows).
        sellers_df: Optional DataFrame of valid sellers (to verify seller_id referential integrity).
        order_items_df: Optional DataFrame of order items (used to cross-repair zero/negative prices).
        run_id: Optional execution run tracking ID.

    Returns:
        Tuple containing:
            1. clean_products_df (pd.DataFrame): 3,200 conformed product rows with master_product_id and audit flags.
            2. product_mapping_df (pd.DataFrame): 3,200 mapping rows (product_id_raw -> master_product_id).
            3. reject_df (pd.DataFrame): Quarantined records violating unrecoverable rules.
            4. stats (Dict[str, Any]): Comprehensive audit metrics and before/after counts.
    """
    if run_id is None:
        run_id = f"run_{uuid.uuid4().hex[:8]}"

    rows_read = len(df)
    logger.info(f"Starting clean_products for {rows_read:,} raw catalog records.")

    # Track distinct category count prior to normalization
    raw_category_count = int(df["category"].nunique(dropna=False)) if "category" in df.columns else 0

    # Build reference set of valid seller IDs
    valid_seller_ids: Optional[Set[str]] = None
    if sellers_df is not None and "seller_id" in sellers_df.columns:
        valid_seller_ids = set(sellers_df["seller_id"].dropna().astype(str).unique())

    # Build fast targeted reference lookup of product prices from order items (for cross-repairing zero list prices)
    order_item_prices: Dict[str, float] = {}
    if order_items_df is not None and "product_id" in order_items_df.columns and "unit_price" in order_items_df.columns:
        # Identify candidate products needing price repair (zero or negative prices)
        target_pids = set(
            df[df["list_price"].apply(lambda p: parse_money(p) is None or parse_money(p) <= 0)]["product_id"].dropna().unique()
        )
        if target_pids:
            subset_items = order_items_df[order_items_df["product_id"].isin(target_pids)].copy()
            if not subset_items.empty:
                subset_items["parsed_unit"] = subset_items["unit_price"].apply(parse_money)
                pos_items = subset_items[subset_items["parsed_unit"] > 0]
                if not pos_items.empty:
                    order_item_prices = pos_items.groupby("product_id")["parsed_unit"].median().to_dict()

    # Initialize reject tracking list
    rejected_rows_list: List[Dict[str, Any]] = []

    # -------------------------------------------------------------------------
    # STEP 1: Core Field Validation & Schema Integrity
    # -------------------------------------------------------------------------
    # We copy the raw data to ensure we never mutate caller objects
    work_df = df.copy()

    # Identify rows with unrecoverable missing primary key
    missing_pk_mask = work_df["product_id"].isna() | (work_df["product_id"].astype(str).str.strip() == "")
    if missing_pk_mask.any():
        for idx, row in work_df[missing_pk_mask].iterrows():
            rejected_rows_list.append(
                build_reject_record(
                    source_file="products.csv",
                    row_id=str(idx),
                    reason_code="MISSING_PRODUCT_ID",
                    raw_row=row,
                    run_id=run_id,
                )
            )
        work_df = work_df[~missing_pk_mask].copy()

    # Standardize primary key product_id
    work_df["product_id"] = work_df["product_id"].astype(str).str.strip()

    # Standardize product_name
    work_df["product_name"] = work_df["product_name"].fillna("Unknown Product").astype(str).str.strip()

    # -------------------------------------------------------------------------
    # STEP 2: Category Standardization (PRD-01)
    # -------------------------------------------------------------------------
    # Map all 74 spelling variants into the 12 canonical retail categories
    work_df["category"] = work_df["category"].apply(lambda c: canon_lookup(c, CATEGORY_MAP, default="Unknown"))
    clean_category_count = int(work_df["category"].nunique())

    # -------------------------------------------------------------------------
    # STEP 3: Brand Cleanup & Imputation
    # -------------------------------------------------------------------------
    # 100% of the 392 null brands are recovered from the product title prefix
    cleaned_brands: List[str] = []
    brand_imputed_count = 0
    for _, row in work_df.iterrows():
        raw_b = row.get("brand")
        p_name = row.get("product_name", "")
        clean_b = extract_brand_from_title(p_name, raw_b)
        if pd.isna(raw_b) or str(raw_b).strip().lower() in ("nan", ""):
            brand_imputed_count += 1
        cleaned_brands.append(clean_b)
    work_df["brand"] = cleaned_brands

    # -------------------------------------------------------------------------
    # STEP 4: Monetary Parsing & Price Repair (PRD-02, PRD-03)
    # -------------------------------------------------------------------------
    # Parse text money ('Rs. 1,200' -> 1200.00)
    work_df["parsed_list_price"] = work_df["list_price"].apply(parse_money)
    work_df["parsed_cost_price"] = work_df["cost_price"].apply(parse_money)

    # Calculate baseline category median list prices for robust fallback imputation
    valid_list_prices = work_df[work_df["parsed_list_price"] > 0]
    cat_median_list: Dict[str, float] = {}
    if not valid_list_prices.empty:
        cat_median_list = valid_list_prices.groupby("category")["parsed_list_price"].median().to_dict()

    repaired_list_prices: List[float] = []
    list_price_imputed_flags: List[bool] = []
    price_imputed_count = 0

    for _, row in work_df.iterrows():
        p_id = row["product_id"]
        raw_p = row["parsed_list_price"]
        cat = row["category"]

        if raw_p is None or np.isnan(raw_p) or raw_p == 0.0:
            # Zero price: cross-repair from order items or category median
            price_imputed_count += 1
            list_price_imputed_flags.append(True)
            if p_id in order_item_prices:
                repaired_list_prices.append(float(order_item_prices[p_id]))
            else:
                repaired_list_prices.append(float(cat_median_list.get(cat, 1000.0)))
        elif raw_p < 0.0:
            # Negative price: take absolute value (corrupted minus sign in catalog export)
            price_imputed_count += 1
            list_price_imputed_flags.append(True)
            if p_id in order_item_prices:
                repaired_list_prices.append(float(order_item_prices[p_id]))
            else:
                repaired_list_prices.append(abs(float(raw_p)))
        else:
            repaired_list_prices.append(float(raw_p))
            list_price_imputed_flags.append(False)

    work_df["list_price"] = repaired_list_prices
    work_df["list_price_imputed"] = list_price_imputed_flags

    # -------------------------------------------------------------------------
    # STEP 5: Cost Price Imputation & Margin Flagging (PRD-04, PRD-05)
    # -------------------------------------------------------------------------
    # Compute median cost-to-list ratio per category using positive non-null pairs
    valid_pairs = work_df.dropna(subset=["list_price", "parsed_cost_price"]).copy()
    valid_pairs = valid_pairs[(valid_pairs["list_price"] > 0) & (valid_pairs["parsed_cost_price"] > 0)]
    valid_pairs["cost_ratio"] = valid_pairs["parsed_cost_price"] / valid_pairs["list_price"]

    cat_cost_ratios: Dict[str, float] = {}
    if not valid_pairs.empty:
        cat_cost_ratios = valid_pairs.groupby("category")["cost_ratio"].median().to_dict()
    overall_median_ratio = float(valid_pairs["cost_ratio"].median()) if not valid_pairs.empty else 0.65

    repaired_cost_prices: List[float] = []
    cost_imputed_flags: List[bool] = []
    cost_imputed_count = 0

    for _, row in work_df.iterrows():
        c_p = row["parsed_cost_price"]
        l_p = row["list_price"]
        cat = row["category"]

        if c_p is None or np.isnan(c_p) or c_p <= 0.0:
            # Missing cost price: impute using category median cost ratio
            ratio = cat_cost_ratios.get(cat, overall_median_ratio)
            imputed_cost = round(l_p * ratio, 2)
            repaired_cost_prices.append(imputed_cost)
            cost_imputed_flags.append(True)
            cost_imputed_count += 1
        else:
            repaired_cost_prices.append(float(c_p))
            cost_imputed_flags.append(False)

    work_df["cost_price"] = repaired_cost_prices
    work_df["cost_imputed"] = cost_imputed_flags

    # PRD-04: Flag negative margin products (cost_price >= list_price)
    # Retain raw catalog cost, but set boolean flag for analytical visibility
    work_df["is_negative_margin_product"] = work_df["cost_price"] >= work_df["list_price"]
    negative_margin_count = int(work_df["is_negative_margin_product"].sum())

    # Flag extreme price outliers (> 10x 99th percentile = ~228,675 PKR)
    p99_price = float(work_df["list_price"].quantile(0.99))
    extreme_price_threshold = max(228675.0, p99_price * 10.0)
    work_df["is_extreme_price"] = work_df["list_price"] > extreme_price_threshold

    # -------------------------------------------------------------------------
    # STEP 6: Package Weight Validation & Imputation (PRD-06)
    # -------------------------------------------------------------------------
    # Calculate median weight per category
    valid_weights = work_df.dropna(subset=["weight_kg"]).copy()
    valid_weights = valid_weights[valid_weights["weight_kg"] > 0]
    cat_median_weight: Dict[str, float] = {}
    if not valid_weights.empty:
        cat_median_weight = valid_weights.groupby("category")["weight_kg"].median().to_dict()

    clean_weights: List[float] = []
    weight_imputed_flags: List[bool] = []
    weight_outlier_flags: List[bool] = []
    weight_repaired_count = 0
    weight_imputed_count = 0

    for _, row in work_df.iterrows():
        w = row.get("weight_kg")
        cat = row["category"]

        if pd.isna(w) or w is None:
            # Impute missing weight from category median
            w_imp = round(float(cat_median_weight.get(cat, 1.0)), 2)
            clean_weights.append(w_imp)
            weight_imputed_flags.append(True)
            weight_outlier_flags.append(False)
            weight_imputed_count += 1
        elif float(w) < 0.0:
            # Fix negative weight by taking absolute value (-1.0 -> 1.0)
            clean_w = abs(float(w))
            clean_weights.append(clean_w)
            weight_imputed_flags.append(False)
            weight_outlier_flags.append(clean_w > 50.0)
            weight_repaired_count += 1
        else:
            w_val = float(w)
            clean_weights.append(w_val)
            weight_imputed_flags.append(False)
            # Flag extreme weight outliers (> 50 kg)
            weight_outlier_flags.append(w_val > 50.0)

    work_df["weight_kg"] = clean_weights
    work_df["weight_imputed"] = weight_imputed_flags
    work_df["is_weight_outlier"] = weight_outlier_flags
    weight_outliers_count = int(work_df["is_weight_outlier"].sum())

    # -------------------------------------------------------------------------
    # STEP 7: Seller Referential Integrity Verification
    # -------------------------------------------------------------------------
    # Check seller_id against known sellers; default missing to 'Unknown'
    work_df["seller_id"] = work_df["seller_id"].fillna("Unknown").astype(str).str.strip()
    if valid_seller_ids is not None:
        invalid_seller_mask = ~work_df["seller_id"].isin(valid_seller_ids) & (work_df["seller_id"] != "Unknown")
        if invalid_seller_mask.any():
            logger.warning(f"Found {invalid_seller_mask.sum()} products with unrecognized seller_id; mapped to 'Unknown'")
            work_df.loc[invalid_seller_mask, "seller_id"] = "Unknown"

    # -------------------------------------------------------------------------
    # STEP 8: Duplicate Product Detection & Master Resolution (PRD-07)
    # -------------------------------------------------------------------------
    # Match Key: Normalized product name (stripped of suffixes)
    work_df["normalized_title"] = work_df["product_name"].apply(normalize_product_title)

    # Group records by normalized title to discover multi-seller duplicate clusters
    groups = work_df.groupby("normalized_title")

    # Map each product_id to its deterministic master_product_id (smallest alphanumeric product_id)
    raw_to_master: Dict[str, str] = {}
    master_subcategories: Dict[str, str] = {}
    duplicate_cluster_count = 0
    duplicate_extra_rows = 0

    for norm_title, group in groups:
        if not norm_title:
            for pid in group["product_id"]:
                raw_to_master[pid] = pid
            continue

        # Sort group by product_id ascending to deterministically pick canonical winner
        sorted_pids = sorted(group["product_id"].tolist())
        master_id = sorted_pids[0]

        if len(group) > 1:
            duplicate_cluster_count += 1
            duplicate_extra_rows += len(group) - 1

        for pid in group["product_id"]:
            raw_to_master[pid] = master_id

        # Sibling attribute borrowing: if any sibling in the cluster has a valid sub_category, adopt it
        populated_subs = group["sub_category"].dropna()
        if not populated_subs.empty:
            master_subcategories[master_id] = str(populated_subs.iloc[0]).strip()

    # Assign master_product_id
    work_df["master_product_id"] = work_df["product_id"].map(raw_to_master)

    # Standardize sub_category:
    # 1. Borrow from cluster master_subcategories if available
    # 2. If still missing, default to '<Category Prefix> Essentials'
    clean_subcategories: List[str] = []
    for _, row in work_df.iterrows():
        raw_sub = row.get("sub_category")
        m_id = row["master_product_id"]
        cat = row["category"]

        if pd.notna(raw_sub) and str(raw_sub).strip() and str(raw_sub).lower() != "nan":
            clean_subcategories.append(str(raw_sub).strip())
        elif m_id in master_subcategories:
            clean_subcategories.append(master_subcategories[m_id])
        else:
            # Deterministic default fallback per retail taxonomy
            prefix = cat.split("&")[0].strip()
            clean_subcategories.append(f"{prefix} Essentials")

    work_df["sub_category"] = clean_subcategories

    # Build product mapping table (product_id_raw -> master_product_id)
    mapping_records = []
    for pid, mid in raw_to_master.items():
        mapping_records.append({
            "product_id_raw": pid,
            "master_product_id": mid,
            "is_master": (pid == mid),
        })
    product_mapping_df = pd.DataFrame(mapping_records)

    # -------------------------------------------------------------------------
    # STEP 9: Reject Table Assembly & Invariant Verification
    # -------------------------------------------------------------------------
    reject_df = (
        pd.DataFrame(rejected_rows_list)
        if rejected_rows_list
        else create_empty_reject_df()
    )

    if not reject_df.empty:
        save_rejects(reject_df, table_name="rejected_products", run_id=run_id)

    # Reorder columns to align with dw.dim_product and staging.stg_products
    output_columns = [
        "product_id",
        "master_product_id",
        "product_name",
        "category",
        "sub_category",
        "brand",
        "list_price",
        "cost_price",
        "weight_kg",
        "seller_id",
        "is_negative_margin_product",
        "is_extreme_price",
        "list_price_imputed",
        "cost_imputed",
        "weight_imputed",
        "is_weight_outlier",
    ]
    clean_products_df = work_df[output_columns].copy()

    rows_clean = len(clean_products_df)
    rows_rejected = len(reject_df)
    unique_masters = int(work_df["master_product_id"].nunique())

    # Audit invariant verification: rows_read = rows_clean + rows_rejected
    invariant_balanced = (rows_read == rows_clean + rows_rejected)

    stats = {
        "rows_read": rows_read,
        "rows_clean": rows_clean,
        "rows_rejected": rows_rejected,
        "unique_master_products": unique_masters,
        "duplicate_groups_count": duplicate_cluster_count,
        "duplicate_extra_listings": duplicate_extra_rows,
        "raw_category_count": raw_category_count,
        "clean_category_count": clean_category_count,
        "brand_imputed_count": brand_imputed_count,
        "price_imputed_count": price_imputed_count,
        "cost_imputed_count": cost_imputed_count,
        "negative_margin_count": negative_margin_count,
        "weight_repaired_count": weight_repaired_count,
        "weight_imputed_count": weight_imputed_count,
        "weight_outliers_count": weight_outliers_count,
        "invariant_balanced": invariant_balanced,
    }

    # Record pipeline run metadata
    log_step_metrics(
        task_name="clean_products",
        rows_read=rows_read,
        rows_clean=rows_clean,
        rows_rejected=rows_rejected,
        rows_merged=0,
        run_id=run_id,
        status="SUCCESS",
    )

    return clean_products_df, product_mapping_df, reject_df, stats
