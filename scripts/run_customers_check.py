"""
Script: scripts/run_customers_check.py
Purpose: Runs clean_customers.py on real customers.csv, displays audit metrics,
         prints 10 before/after merged customer examples for review, and saves
         golden customer profiles and customer_id_raw -> golden_customer_id mapping.
Author: NexusMart Data Engineering Team
Compliance: AGENT_RULES.md Rule 4 & Rule 6.
"""

import sys
from pathlib import Path
import pandas as pd

# Add include/ to sys.path
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "include"))

from nexusmart.config import INPUT_DIR, OUTPUT_DIR, REJECTS_DIR
from nexusmart.clean_customers import clean as clean_customers
from nexusmart.reject import save_rejects


def main():
    print("=" * 80)
    print("NEXUSMART DATA CLEANING AUDIT: CUSTOMERS & IDENTITY RESOLUTION")
    print("=" * 80)

    cust_file = INPUT_DIR / "customers.csv"
    print(f"\nProcessing: {cust_file}")
    raw_df = pd.read_csv(cust_file, dtype=str, keep_default_na=False, na_values=[""])

    clean_golden_df, customer_mapping_df, reject_df, stats = clean_customers(raw_df)

    # Persist outputs to data/output/
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    golden_path = OUTPUT_DIR / "golden_customers.csv"
    mapping_path = OUTPUT_DIR / "customer_id_mapping.csv"

    clean_golden_df.to_csv(golden_path, index=False, encoding="utf-8")
    customer_mapping_df.to_csv(mapping_path, index=False, encoding="utf-8")
    save_rejects(reject_df, "customers", stats["run_id"], output_dir=REJECTS_DIR)

    print("\n--- EXECUTION & AUDIT METRICS ---")
    print(f"  Rows Read (Raw Customers)  : {stats['rows_read']:,}")
    print(f"  Golden Customers Created    : {stats['rows_clean']:,}")
    print(f"  Duplicate Rows Collapsed    : {stats['duplicates_merged']:,}")
    print(f"  Rows Quarantined (Rejected) : {stats['rows_rejected']:,}")
    print(f"  Birth Year Outliers Cleared : {stats.get('birth_year_outliers', 0):,}")
    print(f"  Invalid / Future Dates Coerced: {stats.get('invalid_dates', 0):,}")
    print(f"  Audit Invariant Balanced    : {stats['invariant_balanced']}")
    print(f"    [ {stats['rows_read']:,} = {stats['rows_clean']:,} golden + {stats['duplicates_merged']:,} merged + {stats['rows_rejected']:,} rejected ]")

    # Display 10 Example Merged Groups with Before / After Comparison
    print("\n" + "=" * 80)
    print("10 EXAMPLE MERGED CUSTOMER GROUPS (BEFORE vs AFTER REVIEW)")
    print("=" * 80)

    # Find clusters with multiple raw customers
    multi_mappings = customer_mapping_df.groupby("golden_customer_id").filter(lambda g: len(g) > 1)
    sample_golden_ids = multi_mappings["golden_customer_id"].drop_duplicates().head(10).tolist()

    for idx, gid in enumerate(sample_golden_ids, 1):
        raw_ids = customer_mapping_df[customer_mapping_df["golden_customer_id"] == gid]["customer_id_raw"].tolist()
        raw_rows = raw_df[raw_df["customer_id"].isin(raw_ids)]
        golden_row = clean_golden_df[clean_golden_df["customer_id"] == gid].iloc[0]

        print(f"\n[Example {idx}/10] Golden Customer ID: {gid} (Collapsed {len(raw_ids)} raw accounts into 1)")
        print("  BEFORE (Raw Source Rows):")
        for _, r in raw_rows.iterrows():
            print(f"    - ID={r['customer_id']} | Name='{r.get('full_name')}' | Phone='{r.get('phone')}' | Email='{r.get('email')}' | City='{r.get('city_id')}' | RegDate='{r.get('registration_date')}' | BirthYear='{r.get('birth_year')}'")

        print("  AFTER (Resolved Golden Record):")
        print(f"    => ID={golden_row['customer_id']} | Name='{golden_row['full_name']}' | Phone='{golden_row['phone']}' | Email='{golden_row['email']}' | City='{golden_row['home_city']} ({golden_row['city_id']})' | Prov='{golden_row['home_province']}' | AgeBand='{golden_row['age_band']}' | RegDate='{golden_row['registration_date']}'")

    print("\n" + "=" * 80)
    print("CUSTOMER CLEANING & IDENTITY RESOLUTION AUDIT COMPLETED")
    print(f"Saved Golden Customers: {golden_path}")
    print(f"Saved Mapping Table:    {mapping_path}")
    print("=" * 80)


if __name__ == "__main__":
    main()
