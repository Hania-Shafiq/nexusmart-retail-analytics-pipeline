"""
Module: include/nexusmart/clean_locations.py
Purpose: Cleans and standardizes raw geographical locations dataset (locations.csv).
         Resolves casing, swaps inverted coordinates, maps Pakistani provinces,
         and outputs cleaned records alongside quarantined rejects and audit stats.
Author: NexusMart Data Engineering Team
Compliance: AGENT_RULES.md Rule 2, Rule 4 & docs/cleaning_rules.md (LOC-01 to LOC-04).
"""

from typing import Any, Dict, Optional, Tuple
import pandas as pd

from nexusmart.logging_utils import generate_run_id, get_logger, log_step_metrics
from nexusmart.parsing import clean_text, norm_key
from nexusmart.reject import build_reject_record, create_empty_reject_df
from nexusmart.vocab import (
    CITY_PROVINCE_LOOKUP,
    POPULATION_TIER_MAP,
    PROVINCE_MAP,
    REGION_MAP,
    canon_lookup,
)

logger = get_logger("clean_locations")


def clean(
    df: pd.DataFrame,
    run_id: Optional[str] = None,
) -> Tuple[pd.DataFrame, pd.DataFrame, Dict[str, Any]]:
    """
    Cleans raw geographical data according to rules LOC-01 through LOC-04.

    Transformation Steps:
        1. Validates city_id presence (quarantines rows with missing city_id).
        2. Cleans city name: whitespace stripped, internal spaces collapsed, Title Case (LOC-01).
        3. Standardizes province: canonical mapping from PROVINCE_MAP. If missing,
           infers from CITY_PROVINCE_LOOKUP (e.g. Lahore -> Punjab); otherwise 'Unknown' (LOC-02).
        4. Standardizes region: North, Central, South.
        5. Standardizes population_tier: Metro, Tier-2, Tier-3 (LOC-04).
        6. Swaps latitude/longitude coordinates if mistakenly inverted (lat > 40 and long < 40) (LOC-03).
        7. Enforces row count balance invariant: rows_read == len(clean_df) + len(reject_df).

    Args:
        df: Raw pandas DataFrame read from locations.csv.
        run_id: Optional unique orchestration execution identifier.

    Returns:
        Tuple[pd.DataFrame, pd.DataFrame, Dict[str, Any]]:
            - clean_df: Cleaned locations DataFrame.
            - reject_df: Quarantined rejected rows DataFrame.
            - stats_dict: Execution audit metrics dictionary.
    """
    if run_id is None:
        run_id = generate_run_id()

    rows_read = len(df)
    logger.info(f"Starting clean_locations for {rows_read:,} raw records.")

    clean_records = []
    reject_records = []

    swapped_coords_count = 0
    inferred_province_count = 0

    for idx, row in df.iterrows():
        raw_city_id = row.get("city_id")

        # Validation: city_id is mandatory primary key
        if pd.isna(raw_city_id) or str(raw_city_id).strip() == "":
            reject_records.append(
                build_reject_record(
                    source_file="locations.csv",
                    row_id=f"row_{idx}",
                    reason_code="MISSING_PRIMARY_KEY",
                    raw_row=row,
                    run_id=run_id,
                )
            )
            continue

        city_id = str(raw_city_id).strip().upper()

        # Rule LOC-01: Clean city name (Title Case, trim spaces)
        raw_city = row.get("city")
        city = clean_text(raw_city, case="title") or "Unknown"

        # Rule LOC-02: Standardize province or infer from city lookup
        raw_prov = row.get("province")
        prov_key = norm_key(raw_prov)
        if prov_key in PROVINCE_MAP:
            province = PROVINCE_MAP[prov_key]
        else:
            # Fallback: check if city is a known major Pakistani city
            city_norm = norm_key(city)
            if city_norm in CITY_PROVINCE_LOOKUP:
                province = CITY_PROVINCE_LOOKUP[city_norm]
                inferred_province_count += 1
            else:
                province = "Unknown"

        # Standardize region (North, Central, South)
        raw_reg = row.get("region")
        region = canon_lookup(raw_reg, REGION_MAP, default="Central")

        # Rule LOC-04: Standardize population tier (Metro, Tier-2, Tier-3)
        raw_tier = row.get("population_tier")
        tier = canon_lookup(raw_tier, POPULATION_TIER_MAP, default="Tier-3")

        # Rule LOC-03: Coordinate validation and swap
        # Pakistan boundary: Latitude 23-37 deg N, Longitude 60-78 deg E
        lat = pd.to_numeric(row.get("latitude"), errors="coerce")
        lon = pd.to_numeric(row.get("longitude"), errors="coerce")

        if pd.notna(lat) and pd.notna(lon):
            # If latitude is > 40 and longitude is < 40, they were inverted in raw data
            if lat > 40.0 and lon < 40.0:
                lat, lon = lon, lat
                swapped_coords_count += 1

        clean_records.append(
            {
                "city_id": city_id,
                "city": city,
                "province": province,
                "region": region,
                "population_tier": tier,
                "latitude": float(lat) if pd.notna(lat) else None,
                "longitude": float(lon) if pd.notna(lon) else None,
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
        task_name="clean_locations",
        rows_read=rows_read,
        rows_clean=rows_clean,
        rows_rejected=rows_rejected,
        rows_merged=0,
        run_id=run_id,
    )
    stats["swapped_coordinates"] = swapped_coords_count
    stats["inferred_provinces"] = inferred_province_count

    return clean_df, reject_df, stats
