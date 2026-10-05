"""
Module: include/nexusmart/clean_sellers.py
Purpose: Cleans and standardizes raw marketplace sellers dataset (sellers.csv).
         Standardizes merchant names, parses join dates, canonicalizes tiers,
         cleans ratings (nullifying out-of-range values), and derives rating bands.
Author: NexusMart Data Engineering Team
Compliance: AGENT_RULES.md Rule 2, Rule 4 & docs/cleaning_rules.md (SEL-01 to SEL-05).
"""

from typing import Any, Dict, Optional, Tuple
import pandas as pd

from nexusmart.logging_utils import generate_run_id, get_logger, log_step_metrics
from nexusmart.parsing import clean_text, parse_date
from nexusmart.reject import build_reject_record, create_empty_reject_df
from nexusmart.vocab import SELLER_TIER_MAP, canon_lookup

logger = get_logger("clean_sellers")


def clean(
    df: pd.DataFrame,
    run_id: Optional[str] = None,
) -> Tuple[pd.DataFrame, pd.DataFrame, Dict[str, Any]]:
    """
    Cleans raw sellers dataset according to rules SEL-01 through SEL-05.

    Transformation Steps:
        1. Validates seller_id presence (quarantines rows with missing seller_id).
        2. Cleans seller_name: trims spaces, collapses internal whitespace, Title Case (SEL-01).
        3. Standardizes join_date: parsed via day-first priority; impossible dates -> NaT (SEL-02).
        4. Standardizes seller_tier: Gold, Silver, Bronze, or 'Unspecified' (SEL-03).
        5. Cleans rating: strictly validates 1.0 to 5.0; outliers (0, 11.0) coerced to None (SEL-04).
        6. Derives rating_band: 'Top Rated (4.5-5.0)', 'Good (4.0-4.4)', 'Average (<4.0)', 'Unrated'.
        7. Standardizes city_id: upper-case or 'UNKNOWN' fallback (SEL-05).
        8. Enforces row count balance invariant: rows_read == len(clean_df) + len(reject_df).

    Args:
        df: Raw pandas DataFrame read from sellers.csv.
        run_id: Optional unique orchestration execution identifier.

    Returns:
        Tuple[pd.DataFrame, pd.DataFrame, Dict[str, Any]]:
            - clean_df: Cleaned sellers DataFrame.
            - reject_df: Quarantined rejected rows DataFrame.
            - stats_dict: Execution audit metrics dictionary.
    """
    if run_id is None:
        run_id = generate_run_id()

    rows_read = len(df)
    logger.info(f"Starting clean_sellers for {rows_read:,} raw records.")

    clean_records = []
    reject_records = []

    bad_ratings_count = 0
    unparseable_dates_count = 0

    for idx, row in df.iterrows():
        raw_seller_id = row.get("seller_id")

        # Validation: seller_id is mandatory primary key
        if pd.isna(raw_seller_id) or str(raw_seller_id).strip() == "":
            reject_records.append(
                build_reject_record(
                    source_file="sellers.csv",
                    row_id=f"row_{idx}",
                    reason_code="MISSING_PRIMARY_KEY",
                    raw_row=row,
                    run_id=run_id,
                )
            )
            continue

        seller_id = str(raw_seller_id).strip().upper()

        # Rule SEL-01: Clean seller business name
        raw_name = row.get("seller_name")
        seller_name = clean_text(raw_name, case="title") or "Unknown Seller"

        # Rule SEL-02: Parse join_date with day-first priority
        raw_date = row.get("join_date")
        parsed_dt = parse_date(raw_date)
        if pd.notna(raw_date) and pd.isna(parsed_dt):
            # Was populated but failed calendar parsing (impossible date e.g. 2020-06-31)
            unparseable_dates_count += 1
            join_date = None
        elif pd.notna(parsed_dt):
            join_date = parsed_dt.strftime("%Y-%m-%d")
        else:
            join_date = None

        # Rule SEL-03: Standardize seller tier
        raw_tier = row.get("seller_tier")
        seller_tier = canon_lookup(raw_tier, SELLER_TIER_MAP, default="Unspecified")

        # Rule SEL-04: Validate rating (1.0 to 5.0)
        raw_rating = pd.to_numeric(row.get("rating"), errors="coerce")
        rating = None
        rating_band = "Unrated"

        if pd.notna(raw_rating):
            # Ratings outside 1.0 - 5.0 are invalid (Rule SEL-04: subjective opinions, do not impute)
            if 1.0 <= float(raw_rating) <= 5.0:
                rating = round(float(raw_rating), 2)
                if rating >= 4.5:
                    rating_band = "Top Rated"
                elif rating >= 4.0:
                    rating_band = "Good"
                else:
                    rating_band = "Average"
            else:
                bad_ratings_count += 1
                rating = None
                rating_band = "Unrated"

        # Rule SEL-05: City ID reference
        raw_city = row.get("city_id")
        city_id = str(raw_city).strip().upper() if pd.notna(raw_city) and str(raw_city).strip() != "" else "UNKNOWN"

        clean_records.append(
            {
                "seller_id": seller_id,
                "seller_name": seller_name,
                "join_date": join_date,
                "seller_tier": seller_tier,
                "city_id": city_id,
                "rating": rating,
                "rating_band": rating_band,
            }
        )

    clean_df = pd.DataFrame(clean_records)
    reject_df = (
        pd.DataFrame(reject_records) if reject_records else create_empty_reject_df()
    )

    rows_clean = len(clean_df)
    rows_rejected = len(reject_df)

    # Rule 4 & 6: Log execution metrics and enforce invariant
    stats = log_step_metrics(
        task_name="clean_sellers",
        rows_read=rows_read,
        rows_clean=rows_clean,
        rows_rejected=rows_rejected,
        rows_merged=0,
        run_id=run_id,
    )
    stats["bad_ratings_cleared"] = bad_ratings_count
    stats["unparseable_dates"] = unparseable_dates_count

    return clean_df, reject_df, stats
