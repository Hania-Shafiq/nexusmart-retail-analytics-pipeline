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
    raw_ord_temp = pd.read_csv(INPUT_DIR / "orders.csv")
    clean_shp, rej_shp, stats_shp = clean_shipping(
        raw_shp,
        orders_df=raw_ord_temp,
        locations_df=clean_loc,
        run_id=run_id,
    )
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
        payments_df=clean_pay,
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
    clean_loc.to_csv(OUTPUT_DIR / "clean_locations.csv", index=False)
    clean_sel.to_csv(OUTPUT_DIR / "clean_sellers.csv", index=False)
    clean_cust.to_csv(OUTPUT_DIR / "golden_customers.csv", index=False)
    cust_map.to_csv(OUTPUT_DIR / "customer_id_mapping.csv", index=False)
    clean_prod.to_csv(OUTPUT_DIR / "clean_products.csv", index=False)
    prod_map.to_csv(OUTPUT_DIR / "product_id_mapping.csv", index=False)
    clean_pay.to_csv(OUTPUT_DIR / "clean_payments.csv", index=False)
    clean_shp.to_csv(OUTPUT_DIR / "clean_shipping.csv", index=False)
    clean_ord.to_csv(OUTPUT_DIR / "clean_orders.csv", index=False)
    clean_oit.to_csv(OUTPUT_DIR / "clean_order_items.csv", index=False)
    clean_ret.to_csv(OUTPUT_DIR / "clean_returns.csv", index=False)
    print("\nAll cleaned datasets saved successfully to data/output/.")

    # -------------------------------------------------------------------------
    # WAREHOUSE LOAD CHAIN: Staging -> Dimensions -> Fact (Run 1 & 2)
    # -------------------------------------------------------------------------
    from nexusmart.load_warehouse import load_staging, load_dimensions, load_fact_sales
    print("\n" + "=" * 110)
    print("EXECUTING WAREHOUSE LOADS (PostgreSQL)")
    print("=" * 110)
    print("[1/3] Loading Staging Tables...")
    stg_res = load_staging(run_id=run_id)
    print(f"Loaded staging tables: {list(stg_res.keys())}")

    print("\n[2/3] Loading Dimensional Tables...")
    dim_res = load_dimensions(run_id=run_id)
    print("Dimensions loaded:", dim_res)

    print("\n[3/3] Loading FactSales (Run 1)...")
    fact_1 = load_fact_sales(run_id=run_id)

    print("\n[3/3] Loading FactSales (Run 2 - Idempotency Verification)...")
    fact_2 = load_fact_sales(run_id=run_id)

    print("\n" + "=" * 110)
    print("FINAL RECONCILIATION SUMMARY (Fact Sales)")
    print("=" * 110)
    print(f"Fact Rows (Run 1): {fact_1['fact_rows']:,} | Run 2: {fact_2['fact_rows']:,}")
    print(f"Net Merchandise Value (NMV): Rs {fact_2['nmv'] / 1e6:,.2f}M")
    print(f"Refunds: Rs {fact_2['refunds'] / 1e6:,.2f}M")
    print(f"Net Revenue: Rs {fact_2['net_revenue'] / 1e6:,.2f}M")
    print(f"Cancellation Rate: {fact_2['cancellation_rate']}%")
    print(f"Return Rate: {fact_2['return_rate']}%")
    print(f"Courier Shipping Allocated: Rs {fact_2['total_allocated_shipping'] / 1e6:,.2f}M")
    print(f"Total Order Shipping: Rs {fact_2['total_order_shipping'] / 1e6:,.2f}M")
    print(f"Shipping Diff: Rs {fact_2['shipping_diff']}")
    print("=" * 110)


if __name__ == "__main__":
    main()
