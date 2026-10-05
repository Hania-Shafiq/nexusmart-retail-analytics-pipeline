"""
Module: include/nexusmart/reject.py
Purpose: Provides utilities to create, format, audit, and persist quarantined bad rows.
         Saves quarantine records to CSV in OUTPUT_DIR/rejects/ and optionally inserts
         into PostgreSQL reject.rejected_rows table.
Author: NexusMart Data Engineering Team
Compliance: AGENT_RULES.md Rule 4 (Never silently drop rows) & sql/04_reject_tables.sql DDL.
"""

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, List, Optional
import pandas as pd

from nexusmart.config import REJECTS_DIR
from nexusmart.logging_utils import get_logger

logger = get_logger("reject")


def build_reject_record(
    source_file: str,
    row_id: Any,
    reason_code: str,
    raw_row: Any,
    run_id: str,
) -> dict:
    """
    Constructs a single quarantine reject record adhering to the schema of
    reject.rejected_rows.

    Args:
        source_file: Origin source CSV name (e.g. 'orders.csv').
        row_id: Primary or natural identifier from the raw row (e.g. order_id).
        reason_code: Machine-readable error classification (e.g. 'INVALID_DATE').
        raw_row: Complete raw row data (dict, Series, or JSON-serializable object).
        run_id: Unique pipeline orchestration execution ID.

    Returns:
        dict: Standardized reject record dictionary.
    """
    # Convert raw row into JSON string for payload preservation
    if isinstance(raw_row, pd.Series):
        payload_dict = raw_row.to_dict()
    elif isinstance(raw_row, dict):
        payload_dict = raw_row
    else:
        payload_dict = {"raw_value": str(raw_row)}

    # Convert non-serializable objects (e.g. Timestamps, NaNs) to strings / nulls
    clean_payload = {}
    for k, v in payload_dict.items():
        if pd.isna(v):
            clean_payload[str(k)] = None
        elif isinstance(v, (datetime, pd.Timestamp)):
            clean_payload[str(k)] = v.isoformat()
        else:
            clean_payload[str(k)] = v

    return {
        "source_file": source_file,
        "row_id": str(row_id) if row_id is not None and not pd.isna(row_id) else "UNKNOWN",
        "reason_code": str(reason_code),
        "raw_payload": json.dumps(clean_payload, ensure_ascii=False),
        "run_id": run_id,
        "rejected_at": datetime.now(timezone.utc).isoformat(),
    }


def create_empty_reject_df() -> pd.DataFrame:
    """
    Returns an empty pandas DataFrame structured exactly for rejected rows.

    Returns:
        pd.DataFrame: Empty DataFrame with reject schema columns.
    """
    return pd.DataFrame(
        columns=[
            "source_file",
            "row_id",
            "reason_code",
            "raw_payload",
            "run_id",
            "rejected_at",
        ]
    )


def save_rejects(
    reject_df: pd.DataFrame,
    table_name: str,
    run_id: str,
    output_dir: Path = REJECTS_DIR,
    db_connection: Any = None,
) -> Optional[Path]:
    """
    Persists quarantined records to a timestamped CSV file in OUTPUT_DIR/rejects/
    and optionally inserts into PostgreSQL table reject.rejected_rows.

    Args:
        reject_df: DataFrame containing quarantined records.
        table_name: Business table name (e.g. 'locations', 'sellers').
        run_id: Orchestration execution run identifier.
        output_dir: Target directory on filesystem for reject audit CSVs.
        db_connection: Optional database connection for PostgreSQL insert.

    Returns:
        Optional[Path]: Path to written CSV file, or None if reject_df is empty.
    """
    if reject_df is None or len(reject_df) == 0:
        logger.info(f"No rejected rows to save for {table_name}.")
        return None

    output_dir.mkdir(parents=True, exist_ok=True)
    csv_filename = f"{table_name}_rejects_{run_id}.csv"
    csv_path = output_dir / csv_filename

    # Save to local CSV audit log
    reject_df.to_csv(csv_path, index=False, encoding="utf-8")
    logger.info(f"Saved {len(reject_df):,} quarantined rows for {table_name} to: {csv_path}")

    # Optional database persistence into reject.rejected_rows
    if db_connection is not None:
        try:
            cursor = db_connection.cursor()
            insert_sql = """
                INSERT INTO reject.rejected_rows (
                    source_file, row_id, reason_code, raw_payload, run_id, rejected_at
                ) VALUES (
                    %s, %s, %s, %s::jsonb, %s, %s
                )
            """
            records = [
                (
                    r["source_file"],
                    r["row_id"],
                    r["reason_code"],
                    r["raw_payload"],
                    r["run_id"],
                    r["rejected_at"],
                )
                for _, r in reject_df.iterrows()
            ]
            cursor.executemany(insert_sql, records)
            db_connection.commit()
            cursor.close()
            logger.info(f"Inserted {len(records):,} rows into reject.rejected_rows table.")
        except Exception as e:
            logger.error(f"Failed to insert rejected rows into database: {e}")

    return csv_path
