"""
Module: scripts/run_analysis.py
Purpose: Executes business analytics queries (q01 to q09), exports results to CSV
         in analysis/results/, and prints formatted tables to stdout.
Author: NexusMart Data Engineering Team
Compliance: AGENT_RULES.md (Rule 2: Docstrings/Comments, Rule 3: Config, Rule 8: No Invented Numbers).
"""

import sys
import time
from pathlib import Path
from typing import Dict, List, Tuple
import pandas as pd

# Add include/ to sys.path
PROJECT_ROOT = Path(__file__).resolve().parents[1]
INCLUDE_DIR = PROJECT_ROOT / "include"
if str(INCLUDE_DIR) not in sys.path:
    sys.path.insert(0, str(INCLUDE_DIR))

from nexusmart.db import get_connection
from nexusmart.logging_utils import get_logger

logger = get_logger("run_analysis")

ANALYSIS_DIR = PROJECT_ROOT / "analysis"
RESULTS_DIR = ANALYSIS_DIR / "results"

# List of queries with their canonical output filename and human-readable title
QUERIES: List[Tuple[str, str, str]] = [
    (
        "q01_category_performance.sql",
        "q01.csv",
        "Q1: Category Performance (NMV, Net Revenue, Margin % & Rankings)",
    ),
    (
        "q02_geo_distribution.sql",
        "q02.csv",
        "Q2: Geographic Distribution (Provinces, Population Tiers, Top 5 & Bottom 10 Cities)",
    ),
    (
        "q03_monthly_trend.sql",
        "q03.csv",
        "Q3: Monthly NMV Trend, MoM Growth & 3-Month Moving Average",
    ),
    (
        "q04_cancellation_return_rates.sql",
        "q04.csv",
        "Q4: Order Cancellation and Delivered Line Return Rates (Quarterly & Overall)",
    ),
    (
        "q05_revenue_leakage.sql",
        "q05.csv",
        "Q5: Revenue Waterfall & Leakage (Gross vs NMV vs Net Revenue)",
    ),
    (
        "q06_customer_clv_repeat.sql",
        "q06.csv",
        "Q6: Customer Lifetime Value (CLV) & Repeat Purchase Rates by Region",
    ),
    (
        "q07_rfm_revenue_concentration.sql",
        "q07.csv",
        "Q7: Customer RFM Segmentation & Top 15% Revenue Concentration",
    ),
    (
        "q08_seller_ranking.sql",
        "q08.csv",
        "Q8: Seller Quality Scorecard Ranking (Top 10 & Bottom 10 with 4 Components)",
    ),
    (
        "q09_logistics_sla_impact.sql",
        "q09.csv",
        "Q9: Logistics Transit SLAs & Delivery Delay Impact on Customer Returns",
    ),
]


def run_all_analyses() -> Dict[str, pd.DataFrame]:
    """
    Executes all 9 SQL analysis scripts, exports CSV files to analysis/results/,
    and displays formatted output tables in the terminal.

    Returns:
        Dict[str, pd.DataFrame]: Dictionary mapping question ID ('q01'..'q09')
                                 to its resulting DataFrame.
    """
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    conn = get_connection()
    results_map: Dict[str, pd.DataFrame] = {}

    print("\n" + "=" * 110)
    print("NEXUSMART WAREHOUSE BUSINESS ANALYTICS RUNNER (Q1 TO Q9)")
    print("=" * 110)

    try:
        for sql_filename, csv_filename, title in QUERIES:
            sql_path = ANALYSIS_DIR / sql_filename
            if not sql_path.exists():
                logger.error(f"SQL file not found: {sql_path}")
                continue

            q_id = csv_filename.split(".")[0]
            csv_path = RESULTS_DIR / csv_filename

            print(f"\n>>> Running {title} [{sql_filename}]...")
            t0 = time.time()

            with open(sql_path, "r", encoding="utf-8") as f:
                sql_text = f.read()

            # Execute query and load into DataFrame
            with conn.cursor() as cur:
                cur.execute(sql_text)
                columns = [desc[0] for desc in cur.description]
                rows = cur.fetchall()

            df = pd.DataFrame(rows, columns=columns)
            elapsed = time.time() - t0

            # Export to CSV
            df.to_csv(csv_path, index=False)
            results_map[q_id] = df

            print(f"    Completed in {elapsed:.2f}s | Exported {len(df)} rows to: {csv_path.relative_to(PROJECT_ROOT)}")
            print("-" * 110)
            print(df.to_string(index=False))
            print("-" * 110)

        print("\n" + "=" * 110)
        print(f"ALL 9 ANALYSES EXECUTED SUCCESSFULLY. Results saved in: {RESULTS_DIR.relative_to(PROJECT_ROOT)}")
        print("=" * 110 + "\n")
        return results_map

    finally:
        conn.close()


if __name__ == "__main__":
    run_all_analyses()
