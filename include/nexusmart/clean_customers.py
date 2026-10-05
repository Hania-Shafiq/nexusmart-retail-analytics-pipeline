"""
Module: include/nexusmart/clean_customers.py
Purpose: Cleans, standardizes, enriches, and deduplicates raw customer profiles (customers.csv).
         Implements survivorship rules to create golden customer master records, builds
         a customer_id_raw -> golden_customer_id mapping table, and enforces audit invariants.
Author: NexusMart Data Engineering Team
Compliance: AGENT_RULES.md Rule 2, Rule 4, Rule 5 & docs/cleaning_rules.md (CUST-01 to CUST-07).
"""

from collections import defaultdict
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple
import pandas as pd

from nexusmart.config import INPUT_DIR
from nexusmart.logging_utils import generate_run_id, get_logger, log_step_metrics
from nexusmart.parsing import clean_email, clean_text, norm_key, parse_date, parse_phone
from nexusmart.reject import build_reject_record, create_empty_reject_df
from nexusmart.vocab import GENDER_MAP, canon_lookup

logger = get_logger("clean_customers")


def calculate_age_band(birth_year: Optional[int], current_year: int = 2025) -> str:
    """
    Computes demographic age band from a validated birth year.

    Args:
        birth_year: 4-digit calendar year of birth, or None.
        current_year: Reference year for calculation (default 2025).

    Returns:
        str: '<18', '18-24', '25-34', '35-49', '50+', or 'Unknown'.
    """
    if birth_year is None or pd.isna(birth_year):
        return "Unknown"
    try:
        age = current_year - int(birth_year)
        if age < 0:
            return "Unknown"
        elif age < 18:
            return "<18"
        elif age <= 24:
            return "18-24"
        elif age <= 34:
            return "25-34"
        elif age <= 49:
            return "35-49"
        else:
            return "50+"
    except (ValueError, TypeError):
        return "Unknown"


def clean(
    df: pd.DataFrame,
    locations_df: Optional[pd.DataFrame] = None,
    run_id: Optional[str] = None,
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, Dict[str, Any]]:
    """
    Cleans raw customer data according to rules CUST-01 through CUST-07.

    Transformation Steps:
        1. Validates primary key presence (quarantines rows with missing customer_id).
        2. Standardizes text fields: full_name (Title Case), email (lowercase/trim),
           phone (international +92XXXXXXXXXX format), gender (M, F, Unknown).
        3. Parses registration_date with day-first priority; nullifies impossible/future dates (CUST-07).
        4. Validates birth_year: values outside 1940-2010 coerced to None, sets age_band (CUST-06).
        5. Enriches geography: maps city_id to locations (home_city, home_province, home_region).
        6. Identity Resolution (CUST-01): Clustered on (name + phone) and (name + email).
           Never merges two records on name alone.
        7. Survivorship Rule: Golden customer selected by earliest registration date,
           highest profile density, and tie-breaking lowest customer_id.
        8. Outputs golden customers, raw-to-golden mapping table, and rejects.
        9. Enforces Invariant: rows_read == len(clean_golden_df) + rows_merged + len(reject_df).

    Args:
        df: Raw pandas DataFrame read from customers.csv.
        locations_df: Optional pre-cleaned locations DataFrame for city enrichment.
        run_id: Optional unique orchestration execution identifier.

    Returns:
        Tuple:
            - clean_golden_df: Deduplicated golden customer DataFrame.
            - customer_mapping_df: Mapping table (customer_id_raw -> golden_customer_id).
            - reject_df: Quarantined rejected rows DataFrame.
            - stats_dict: Execution audit metrics dictionary.
    """
    if run_id is None:
        run_id = generate_run_id()

    rows_read = len(df)
    logger.info(f"Starting clean_customers for {rows_read:,} raw records.")

    # -------------------------------------------------------------------------
    # 0. Load Locations Reference for City Resolution (if not provided)
    # -------------------------------------------------------------------------
    loc_lookup: Dict[str, Dict[str, str]] = {}
    if locations_df is None:
        loc_path = INPUT_DIR / "locations.csv"
        if loc_path.is_file():
            raw_loc = pd.read_csv(loc_path, dtype=str, keep_default_na=False, na_values=[""])
            for _, r in raw_loc.iterrows():
                cid = str(r["city_id"]).strip().upper()
                loc_lookup[cid] = {
                    "city": str(r.get("city", "Unknown")).strip().title(),
                    "province": str(r.get("province", "Unknown")).strip().title(),
                    "region": str(r.get("region", "Central")).strip().title(),
                }
    else:
        for _, r in locations_df.iterrows():
            cid = str(r["city_id"]).strip().upper()
            loc_lookup[cid] = {
                "city": str(r.get("city", "Unknown")),
                "province": str(r.get("province", "Unknown")),
                "region": str(r.get("region", "Central")),
            }

    # -------------------------------------------------------------------------
    # 1. High-Performance Field Standardization & Validation
    # -------------------------------------------------------------------------
    # Vectorized parsing of dates, phones, emails, and texts for high performance
    raw_records = df.to_dict(orient="records")

    cleaned_rows: List[Dict[str, Any]] = []
    reject_records: List[Dict[str, Any]] = []

    birth_year_outliers_count = 0
    invalid_dates_count = 0

    for idx, row in enumerate(raw_records):
        raw_cust_id = row.get("customer_id")

        # Validation: customer_id is mandatory primary key
        if pd.isna(raw_cust_id) or str(raw_cust_id).strip() == "":
            reject_records.append(
                build_reject_record(
                    source_file="customers.csv",
                    row_id=f"row_{idx}",
                    reason_code="MISSING_PRIMARY_KEY",
                    raw_row=row,
                    run_id=run_id,
                )
            )
            continue

        customer_id_raw = str(raw_cust_id).strip()

        # Rule CUST-02: Clean full_name
        raw_name = row.get("full_name")
        full_name = clean_text(raw_name, case="title") or "Unknown Customer"
        norm_name_str = norm_key(full_name)

        # Rule CUST-03: Clean and normalize phone to +92XXXXXXXXXX
        raw_phone = row.get("phone")
        phone = parse_phone(raw_phone)

        # Rule CUST-04: Clean and validate email
        raw_email = row.get("email")
        email = clean_email(raw_email)

        # Rule CUST-05: Standardize gender (M, F, Unknown)
        raw_gender = row.get("gender")
        gender = canon_lookup(raw_gender, GENDER_MAP, default="Unknown")

        # Rule CUST-07: Parse registration_date
        raw_reg_date = row.get("registration_date")
        parsed_reg = parse_date(raw_reg_date)
        reg_date_str = None
        date_is_invalid = False

        if pd.notna(raw_reg_date):
            if pd.isna(parsed_reg):
                invalid_dates_count += 1
                date_is_invalid = True
            elif parsed_reg > pd.Timestamp("2025-06-30"):
                invalid_dates_count += 1
                date_is_invalid = True
            else:
                reg_date_str = parsed_reg.strftime("%Y-%m-%d")

        # Rule CUST-06: Validate birth_year (plausible range: 1940 - 2010)
        raw_by = row.get("birth_year")
        birth_year = None
        by_outlier = False

        if pd.notna(raw_by):
            try:
                by_int = int(float(str(raw_by).strip()))
                if 1940 <= by_int <= 2010:
                    birth_year = by_int
                else:
                    birth_year_outliers_count += 1
                    by_outlier = True
            except (ValueError, TypeError):
                by_outlier = True

        age_band = calculate_age_band(birth_year)

        # City resolution against locations lookup
        raw_city_id = row.get("city_id")
        city_id = None
        home_city = "Unknown City"
        home_province = "Unknown"
        home_region = "Unknown"

        if pd.notna(raw_city_id):
            clean_cid = str(raw_city_id).strip().upper()
            if clean_cid in loc_lookup:
                city_id = clean_cid
                home_city = loc_lookup[clean_cid]["city"]
                home_province = loc_lookup[clean_cid]["province"]
                home_region = loc_lookup[clean_cid]["region"]
            else:
                city_id = clean_cid

        cleaned_rows.append(
            {
                "customer_id_raw": customer_id_raw,
                "full_name": full_name,
                "norm_name": norm_name_str,
                "email": email,
                "phone": phone,
                "gender": gender,
                "birth_year": birth_year,
                "birth_year_outlier": by_outlier,
                "age_band": age_band,
                "registration_date": reg_date_str,
                "reg_date_obj": parsed_reg if not date_is_invalid else pd.NaT,
                "city_id": city_id,
                "home_city": home_city,
                "home_province": home_province,
                "home_region": home_region,
            }
        )

    reject_df = pd.DataFrame(reject_records) if reject_records else create_empty_reject_df()

    if not cleaned_rows:
        return pd.DataFrame(), pd.DataFrame(), reject_df, log_step_metrics("clean_customers", rows_read, 0, len(reject_df), 0, run_id)

    # -------------------------------------------------------------------------
    # 2. Fast Duplicate Detection & Identity Clustering (Rule CUST-01)
    # -------------------------------------------------------------------------
    # Union-Find data structure for clustering matching records
    parent: Dict[str, str] = {r["customer_id_raw"]: r["customer_id_raw"] for r in cleaned_rows}

    def find(i: str) -> str:
        path = []
        while parent[i] != i:
            path.append(i)
            i = parent[i]
        for node in path:
            parent[node] = i
        return i

    def union(i: str, j: str) -> None:
        root_i = find(i)
        root_j = find(j)
        if root_i != root_j:
            parent[root_i] = root_j

    # Index by (norm_name, phone)
    name_phone_buckets: Dict[Tuple[str, str], List[str]] = defaultdict(list)
    # Index by (norm_name, email)
    name_email_buckets: Dict[Tuple[str, str], List[str]] = defaultdict(list)

    for r in cleaned_rows:
        cid = r["customer_id_raw"]
        name = r["norm_name"]
        if name:
            if r["phone"]:
                name_phone_buckets[(name, r["phone"])].append(cid)
            if r["email"]:
                name_email_buckets[(name, r["email"])].append(cid)

    # Union all matching groups
    for ids in name_phone_buckets.values():
        if len(ids) > 1:
            first_id = ids[0]
            for other_id in ids[1:]:
                union(first_id, other_id)

    for ids in name_email_buckets.values():
        if len(ids) > 1:
            first_id = ids[0]
            for other_id in ids[1:]:
                union(first_id, other_id)

    # Group cleaned records by cluster root using fast dictionary grouping
    clusters: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for r in cleaned_rows:
        cluster_root = find(r["customer_id_raw"])
        clusters[cluster_root].append(r)

    # -------------------------------------------------------------------------
    # 3. Golden Record Survivorship & Mapping Generation
    # -------------------------------------------------------------------------
    golden_records: List[Dict[str, Any]] = []
    mapping_records: List[Dict[str, Any]] = []

    def _survivorship_sort_key(rec: Dict[str, Any]) -> Tuple[datetime, int, str]:
        dt = rec["reg_date_obj"]
        dt_sort = dt.to_pydatetime() if pd.notna(dt) else datetime(2999, 12, 31)
        score = 0
        if rec["email"] is not None:
            score += 1
        if rec["phone"] is not None:
            score += 1
        if rec["city_id"] is not None:
            score += 1
        if rec["birth_year"] is not None:
            score += 1
        return (dt_sort, -score, rec["customer_id_raw"])

    for cluster_members in clusters.values():
        if len(cluster_members) == 1:
            winner = cluster_members[0]
            golden_customer_id = winner["customer_id_raw"]
            mapping_records.append({
                "customer_id_raw": golden_customer_id,
                "golden_customer_id": golden_customer_id,
                "is_primary": True,
            })
            golden_records.append({
                "customer_id": golden_customer_id,
                "full_name": winner["full_name"],
                "email": winner["email"],
                "phone": winner["phone"],
                "gender": winner["gender"],
                "age_band": calculate_age_band(winner["birth_year"]),
                "birth_year": winner["birth_year"],
                "registration_date": winner["registration_date"],
                "city_id": winner["city_id"],
                "home_city": winner["home_city"],
                "home_province": winner["home_province"],
                "home_region": winner["home_region"],
                "birth_year_outlier": winner["birth_year_outlier"],
                "cluster_size": 1,
            })
            continue

        cluster_members.sort(key=_survivorship_sort_key)
        winner = cluster_members[0]
        golden_customer_id = winner["customer_id_raw"]

        # Map all raw IDs in cluster to the golden customer ID
        for member in cluster_members:
            raw_id = member["customer_id_raw"]
            mapping_records.append(
                {
                    "customer_id_raw": raw_id,
                    "golden_customer_id": golden_customer_id,
                    "is_primary": (raw_id == golden_customer_id),
                }
            )

        # Attribute resolution: Fill missing attributes from cluster siblings
        resolved_email = winner["email"]
        resolved_phone = winner["phone"]
        resolved_city_id = winner["city_id"]
        resolved_home_city = winner["home_city"]
        resolved_home_province = winner["home_province"]
        resolved_home_region = winner["home_region"]
        resolved_birth_year = winner["birth_year"]
        resolved_gender = winner["gender"]

        for sibling in cluster_members[1:]:
            if resolved_email is None and sibling["email"] is not None:
                resolved_email = sibling["email"]
            if resolved_phone is None and sibling["phone"] is not None:
                resolved_phone = sibling["phone"]
            if (resolved_city_id is None or resolved_city_id == "UNKNOWN") and sibling["city_id"] is not None:
                resolved_city_id = sibling["city_id"]
                resolved_home_city = sibling["home_city"]
                resolved_home_province = sibling["home_province"]
                resolved_home_region = sibling["home_region"]
            if resolved_birth_year is None and sibling["birth_year"] is not None:
                resolved_birth_year = sibling["birth_year"]
            if (resolved_gender is None or resolved_gender == "Unknown") and sibling["gender"] != "Unknown":
                resolved_gender = sibling["gender"]

        resolved_age_band = calculate_age_band(resolved_birth_year)

        golden_records.append(
            {
                "customer_id": golden_customer_id,
                "full_name": winner["full_name"],
                "email": resolved_email,
                "phone": resolved_phone,
                "gender": resolved_gender,
                "age_band": resolved_age_band,
                "birth_year": resolved_birth_year,
                "registration_date": winner["registration_date"],
                "city_id": resolved_city_id or "UNKNOWN",
                "home_city": resolved_home_city,
                "home_province": resolved_home_province,
                "home_region": resolved_home_region,
                "rfm_segment": "New",
                "raw_customer_count": len(cluster_members),
            }
        )

    clean_golden_df = pd.DataFrame(golden_records)
    customer_mapping_df = pd.DataFrame(mapping_records)

    rows_clean = len(clean_golden_df)
    rows_rejected = len(reject_df)
    rows_merged = len(cleaned_rows) - rows_clean

    # Rule 4 & 6: Log execution metrics and enforce invariant
    stats = log_step_metrics(
        task_name="clean_customers",
        rows_read=rows_read,
        rows_clean=rows_clean,
        rows_rejected=rows_rejected,
        rows_merged=rows_merged,
        run_id=run_id,
    )
    stats["golden_customers_count"] = rows_clean
    stats["duplicates_merged"] = rows_merged
    stats["birth_year_outliers"] = birth_year_outliers_count
    stats["invalid_dates"] = invalid_dates_count

    return clean_golden_df, customer_mapping_df, reject_df, stats
