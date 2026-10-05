"""
Script: scripts/run_pipeline_check.py
Purpose: Master execution and verification script for the end-to-end NexusMart data cleaning pipeline.
         Runs all 9 cleaners in strict dependency order:
         (locations, sellers -> customers -> products -> payments, shipping -> orders -> order_items -> returns)
         and produces a unified audit summary table.
Compliance: AGENT_RULES.md (Rule 1-6, 8, 10, 11).
"""

import sys
from pathlib import Path

# Add project root and include directory to sys.path
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
sys.path.insert(0, str(BASE_DIR / "include"))

import pandas as pd
from nexusmart.config import INPUT_DIR, OUTPUT_DIR
from nexusmart.clean_locations import clean as clean_locations
from nexusmart.clean_sellers import clean as clean_sellers
from nexusmart.clean_customers import clean as clean_customers
from nexusmart.clean_products import clean as clean_products
from nexusmart.clean_payments import clean as clean_payments, aggregate_payments_by_order
from nexusmart.clean_shipping import clean as clean_shipping
from nexusmart.clean_orders import clean as clean_orders
from nexusmart.clean_order_items import clean as clean_order_items
from nexusmart.clean_returns import clean as clean_returns, aggregate_returns_by_order_item


def get_top_reasons(reject_df: pd.DataFrame) -> str:
    """Helper to summarize top rejection reason codes with counts."""
    if reject_df.empty or "reason_code" not in reject_df.columns:
        return "None"
    counts = reject_df["reason_code"].value_counts()
    items = [f"{k} ({v:,})" for k, v in counts.head(2).items()]
    return ", ".join(items)


def main():
    print("=" * 110)
    print("NEXUSMART END-TO-END DATA CLEANING PIPELINE EXECUTION")
    print("=" * 110)
    run_id = "run_pipeline_master_audit"

    summary_rows = []

    # 1. Locations
    print("\n[1/9] Processing locations.csv...")
    raw_loc = pd.read_csv(INPUT_DIR / "locations.csv")
    clean_loc, rej_loc, stats_loc = clean_locations(raw_loc, run_id=run_id)
    summary_rows.append({
        "file": "locations.csv",
        "read": stats_loc["rows_read"],
        "clean": stats_loc["rows_clean"],
        "rejected": stats_loc["rows_rejected"],
        "duplicates": 0,
        "top_reasons": get_top_reasons(rej_loc),
    })

    # 2. Sellers
    print("[2/9] Processing sellers.csv...")
    raw_sel = pd.read_csv(INPUT_DIR / "sellers.csv")
    clean_sel, rej_sel, stats_sel = clean_sellers(raw_sel, run_id=run_id)
    summary_rows.append({
        "file": "sellers.csv",
        "read": stats_sel["rows_read"],
        "clean": stats_sel["rows_clean"],
        "rejected": stats_sel["rows_rejected"],
        "duplicates": 0,
        "top_reasons": get_top_reasons(rej_sel),
    })

    # 3. Customers
    print("[3/9] Processing customers.csv...")
    raw_cust = pd.read_csv(INPUT_DIR / "customers.csv")
    clean_cust, cust_map, rej_cust, stats_cust = clean_customers(raw_cust, locations_df=clean_loc, run_id=run_id)
    summary_rows.append({
        "file": "customers.csv",
        "read": stats_cust["rows_read"],
        "clean": stats_cust["rows_clean"],
        "rejected": stats_cust["rows_rejected"],
        "duplicates": stats_cust["rows_merged"],
        "top_reasons": get_top_reasons(rej_cust),
    })

    # 4. Products
    print("[4/9] Processing products.csv...")
    raw_prod = pd.read_csv(INPUT_DIR / "products.csv")
    clean_prod, prod_map, rej_prod, stats_prod = clean_products(
        raw_prod, sellers_df=clean_sel, run_id=run_id
    )
    summary_rows.append({
        "file": "products.csv",
        "read": stats_prod["rows_read"],
        "clean": stats_prod["rows_clean"],
        "rejected": stats_prod["rows_rejected"],
        "duplicates": stats_prod["duplicate_extra_listings"],
        "top_reasons": get_top_reasons(rej_prod),
    })

    # 5. Payments
    print("[5/9] Processing payments.csv...")
    raw_pay = pd.read_csv(INPUT_DIR / "payments.csv")
    clean_pay, rej_pay, stats_pay = clean_payments(raw_pay, run_id=run_id)
    pay_summary = aggregate_payments_by_order(clean_pay)
    summary_rows.append({
        "file": "payments.csv",
        "read": stats_pay["rows_read"],
        "clean": stats_pay["rows_clean"],
        "rejected": stats_pay["rows_rejected"],
        "duplicates": stats_pay["duplicate_rows"],
        "top_reasons": get_top_reasons(rej_pay),
    })

    # 6. Shipping
    print("[6/9] Processing shipping.csv...")
    raw_shp = pd.read_csv(INPUT_DIR / "shipping.csv")
    clean_shp, rej_shp, stats_shp = clean_shipping(raw_shp, run_id=run_id)
    summary_rows.append({
        "file": "shipping.csv",
        "read": stats_shp["rows_read"],
        "clean": stats_shp["rows_clean"],
        "rejected": stats_shp["rows_rejected"],
        "duplicates": stats_shp["duplicate_rows"],
        "top_reasons": get_top_reasons(rej_shp),
    })

    # 7. Orders
    print("[7/9] Processing orders.csv...")
    raw_ord = pd.read_csv(INPUT_DIR / "orders.csv")
    clean_ord, rej_ord, stats_ord = clean_orders(
        raw_ord,
        customer_mapping_df=cust_map,
        locations_df=clean_loc,
        payments_summary_df=pay_summary,
        shipping_df=clean_shp,
        run_id=run_id,
    )
    summary_rows.append({
        "file": "orders.csv",
        "read": stats_ord["rows_read"],
        "clean": stats_ord["rows_clean"],
        "rejected": stats_ord["rows_rejected"],
        "duplicates": stats_ord["duplicate_rows"],
        "top_reasons": get_top_reasons(rej_ord),
    })

    # 8. Order Items
    print("[8/9] Processing order_items.csv...")
    raw_oit = pd.read_csv(INPUT_DIR / "order_items.csv")
    clean_oit, rej_oit, stats_oit = clean_order_items(
        raw_oit,
        clean_orders_df=clean_ord,
        product_mapping_df=prod_map,
        products_df=clean_prod,
        sellers_df=clean_sel,
        run_id=run_id,
    )
    summary_rows.append({
        "file": "order_items.csv",
        "read": stats_oit["rows_read"],
        "clean": stats_oit["rows_clean"],
        "rejected": stats_oit["rows_rejected"],
        "duplicates": stats_oit["duplicate_rows"],
        "top_reasons": get_top_reasons(rej_oit),
    })

    # 9. Returns
    print("[9/9] Processing returns.csv...")
    raw_ret = pd.read_csv(INPUT_DIR / "returns.csv")
    clean_ret, rej_ret, stats_ret = clean_returns(
        raw_ret,
        clean_order_items_df=clean_oit,
        clean_orders_df=clean_ord,
        run_id=run_id,
    )
    ret_summary = aggregate_returns_by_order_item(clean_ret)
    summary_rows.append({
        "file": "returns.csv",
        "read": stats_ret["rows_read"],
        "clean": stats_ret["rows_clean"],
        "rejected": stats_ret["rows_rejected"],
        "duplicates": stats_ret["duplicate_rows"],
        "top_reasons": get_top_reasons(rej_ret),
    })

    # Display Unified Summary Table
    print("\n" + "=" * 110)
    print("PIPELINE EXECUTION AUDIT SUMMARY TABLE")
    print("=" * 110)
    summary_df = pd.DataFrame(summary_rows)
    header = f"{'File':<18} | {'Read':>10} | {'Clean':>10} | {'Rejected':>10} | {'Duplicates':>10} | {'Top Reject Reasons'}"
    print(header)
    print("-" * 110)
    for _, r in summary_df.iterrows():
        print(f"{r['file']:<18} | {r['read']:>10,} | {r['clean']:>10,} | {r['rejected']:>10,} | {r['duplicates']:>10,} | {r['top_reasons']}")
    print("=" * 110)

    # Save cleaned tables to data/output/
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    clean_pay.to_csv(OUTPUT_DIR / "clean_payments.csv", index=False)
    clean_shp.to_csv(OUTPUT_DIR / "clean_shipping.csv", index=False)
    clean_ord.to_csv(OUTPUT_DIR / "clean_orders.csv", index=False)
    clean_oit.to_csv(OUTPUT_DIR / "clean_order_items.csv", index=False)
    clean_ret.to_csv(OUTPUT_DIR / "clean_returns.csv", index=False)
    print("\nAll cleaned datasets saved successfully to data/output/.")


if __name__ == "__main__":
    main()
