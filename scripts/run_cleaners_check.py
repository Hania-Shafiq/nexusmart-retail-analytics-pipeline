"""
Script: scripts/run_cleaners_check.py
Purpose: Runs clean_locations.py and clean_sellers.py on real raw CSV datasets
         in data/input/batch_01_main/ and displays comprehensive audit metrics.
Author: NexusMart Data Engineering Team
Compliance: AGENT_RULES.md Rule 4 (Never silently drop rows) & Rule 6 (Logging).
"""

import sys
from pathlib import Path
import pandas as pd

# Add include/ to sys.path
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "include"))

from nexusmart.config import INPUT_DIR, REJECTS_DIR
from nexusmart.clean_locations import clean as clean_locations
from nexusmart.clean_sellers import clean as clean_sellers
from nexusmart.reject import save_rejects


def main():
    print("=" * 80)
    print("NEXUSMART DATA CLEANING AUDIT: LOCATIONS & SELLERS")
    print("=" * 80)

    # -------------------------------------------------------------------------
    # 1. Clean Locations
    # -------------------------------------------------------------------------
    loc_file = INPUT_DIR / "locations.csv"
    print(f"\n[1/2] Processing: {loc_file}")
    df_loc = pd.read_csv(loc_file, dtype=str, keep_default_na=False, na_values=[""])

    loc_clean_df, loc_reject_df, loc_stats = clean_locations(df_loc)
    save_rejects(loc_reject_df, "locations", loc_stats["run_id"], output_dir=REJECTS_DIR)

    print("\n--- LOCATIONS SUMMARY ---")
    print(f"  Rows Read        : {loc_stats['rows_read']:,}")
    print(f"  Rows Clean       : {loc_stats['rows_clean']:,}")
    print(f"  Rows Rejected    : {loc_stats['rows_rejected']:,}")
    print(f"  Swapped Coords   : {loc_stats.get('swapped_coordinates', 0):,}")
    print(f"  Inferred Province: {loc_stats.get('inferred_provinces', 0):,}")
    print(f"  Invariant Valid  : {loc_stats['invariant_balanced']}")

    if len(loc_reject_df) > 0:
        print("\n  Reject Reasons Breakdown:")
        print(loc_reject_df["reason_code"].value_counts().to_string())
    else:
        print("  Reject Reasons Breakdown: 0 rows quarantined (all records repaired/valid).")

    # -------------------------------------------------------------------------
    # 2. Clean Sellers
    # -------------------------------------------------------------------------
    sel_file = INPUT_DIR / "sellers.csv"
    print(f"\n[2/2] Processing: {sel_file}")
    df_sel = pd.read_csv(sel_file, dtype=str, keep_default_na=False, na_values=[""])

    sel_clean_df, sel_reject_df, sel_stats = clean_sellers(df_sel)
    save_rejects(sel_reject_df, "sellers", sel_stats["run_id"], output_dir=REJECTS_DIR)

    print("\n--- SELLERS SUMMARY ---")
    print(f"  Rows Read        : {sel_stats['rows_read']:,}")
    print(f"  Rows Clean       : {sel_stats['rows_clean']:,}")
    print(f"  Rows Rejected    : {sel_stats['rows_rejected']:,}")
    print(f"  Bad Ratings Reset: {sel_stats.get('bad_ratings_cleared', 0):,}")
    print(f"  Unparseable Dates: {sel_stats.get('unparseable_dates', 0):,}")
    print(f"  Invariant Valid  : {sel_stats['invariant_balanced']}")

    if len(sel_reject_df) > 0:
        print("\n  Reject Reasons Breakdown:")
        print(sel_reject_df["reason_code"].value_counts().to_string())
    else:
        print("  Reject Reasons Breakdown: 0 rows quarantined (all records repaired/valid).")

    print("\n" + "=" * 80)
    print("CLEANING AUDIT COMPLETED SUCCESSFULLY")
    print("=" * 80)


if __name__ == "__main__":
    main()
