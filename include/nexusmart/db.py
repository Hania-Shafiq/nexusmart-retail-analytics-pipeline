"""
Module: include/nexusmart/db.py
Purpose: Enterprise-grade PostgreSQL database connectivity and high-throughput
         idempotent loading utilities for NexusMart data warehouse.
Author: NexusMart Data Engineering Team
Compliance: AGENT_RULES.md (Rule 2, 3, 5) & docs/LOADER_PLAN.md.
"""

import io
import os
import csv
import time
from pathlib import Path
from typing import Any, List, Optional, Union
import pandas as pd
import psycopg2
from psycopg2.extensions import connection as PgConnection

from nexusmart.config import (
    DB_HOST,
    DB_NAME,
    DB_PASSWORD,
    DB_PORT,
    DB_USER,
    WAREHOUSE_URL,
)
from nexusmart.logging_utils import get_logger

logger = get_logger("db")


def get_connection() -> PgConnection:
    """
    Establishes and returns a live connection to the NexusMart PostgreSQL warehouse.
    Connection parameters are derived from environment variables via nexusmart.config.

    Returns:
        psycopg2.extensions.connection: Active database connection.
    """
    logger.debug(f"Connecting to PostgreSQL warehouse at {DB_HOST}:{DB_PORT}/{DB_NAME} as {DB_USER}")
    conn = psycopg2.connect(
        host=DB_HOST,
        port=DB_PORT,
        dbname=DB_NAME,
        user=DB_USER,
        password=DB_PASSWORD,
    )
    conn.autocommit = False
    return conn


def run_sql_file(file_path: Union[Path, str], conn: Optional[PgConnection] = None) -> None:
    """
    Executes a SQL script file against PostgreSQL using a raw cursor WITHOUT bind parameters.

    Why no bind parameters?
        Using a raw cursor with cur.execute(sql_text) (passing no parameter tuple/dict) ensures
        that literal '%' characters in the SQL script (such as LIKE '%...%', TO_CHAR formats,
        or SQL comments) are never mistakenly interpreted by psycopg2 as parameter format specifiers.

    Args:
        file_path: Absolute or relative path to the .sql file.
        conn: Optional existing connection. If None, a new connection is created and closed.
    """
    path = Path(file_path)
    if not path.is_file():
        raise FileNotFoundError(f"SQL script file not found: {path}")

    with open(path, "r", encoding="utf-8") as f:
        sql_content = f.read()

    # Check if file has any executable statements besides whitespace and comments
    import re
    cleaned_sql = re.sub(r"--.*$", "", sql_content, flags=re.MULTILINE).strip()
    if not cleaned_sql:
        logger.info(f"Skipping SQL file {path.name} (empty or comments only)")
        return

    should_close = False
    if conn is None:
        conn = get_connection()
        should_close = True

    try:
        with conn.cursor() as cur:
            logger.info(f"Executing SQL file: {path.name}")
            # Execute directly with NO parameter argument so % characters are treated as plain literals
            cur.execute(sql_content)
        conn.commit()
        logger.info(f"Successfully executed SQL file: {path.name}")
    except Exception as exc:
        conn.rollback()
        logger.error(f"Error executing SQL file {path.name}: {exc}")
        raise
    finally:
        if should_close:
            conn.close()


def copy_upsert(
    df: pd.DataFrame,
    schema: str,
    table: str,
    natural_key: Union[str, List[str]],
    conn: Optional[PgConnection] = None,
) -> int:
    """
    High-performance idempotent upsert pattern using PostgreSQL binary/text COPY.

    Strategy:
        1. Identifies common columns between DataFrame and target table schema.
        2. Creates a TEMPORARY table matching the target table structure.
        3. Streams DataFrame rows into the temp table via fast COPY FROM STDIN (CSV format).
        4. Executes an INSERT ... ON CONFLICT (natural_key) DO UPDATE SET statement.
        5. Commits the transaction and drops the temporary table.

    Why this approach?
        - Eliminates row-by-row inserts (100x faster for 300k+ rows).
        - Guarantees complete idempotency: multiple runs produce identical state without duplicates.
        - Preserves existing rows and never calls TRUNCATE.

    Args:
        df: Pandas DataFrame containing cleaned data to ingest.
        schema: Target PostgreSQL schema (e.g. 'staging', 'dw', 'reject').
        table: Target table name (e.g. 'stg_orders', 'customer_id_mapping').
        natural_key: Column name or list of column names forming the unique constraint.
        conn: Optional active database connection. If None, a new connection is managed.

    Returns:
        int: Number of rows processed and loaded.
    """
    if df.empty:
        logger.warning(f"copy_upsert called with empty DataFrame for {schema}.{table}. Skipping.")
        return 0

    should_close = False
    if conn is None:
        conn = get_connection()
        should_close = True

    keys = [natural_key] if isinstance(natural_key, str) else list(natural_key)
    temp_table_name = f"_tmp_{table}_{int(time.time() * 1000)}"

    try:
        with conn.cursor() as cur:
            # Step 1: Query actual table column names from information_schema to ensure valid alignment
            cur.execute(
                """
                SELECT column_name, data_type 
                FROM information_schema.columns 
                WHERE table_schema = %s AND table_name = %s;
                """,
                (schema, table),
            )
            col_info = cur.fetchall()
            if not col_info:
                raise ValueError(f"Target table {schema}.{table} does not exist in the database.")

            db_cols = [c[0] for c in col_info]
            # Match columns present in both DataFrame and Database table
            matched_cols = [c for c in df.columns if c in db_cols]

            if not matched_cols:
                raise ValueError(
                    f"No matching columns between DataFrame {list(df.columns)} and {schema}.{table} {db_cols}"
                )

            # Ensure all natural keys are included in the matched columns
            for k in keys:
                if k not in matched_cols:
                    raise ValueError(f"Natural key '{k}' missing from matched DataFrame columns: {matched_cols}")

            # Step 2: Create temp staging table with exactly the columns being inserted
            cols_def = ", ".join([f'"{c}"' for c in matched_cols])
            cur.execute(
                f'CREATE TEMPORARY TABLE "{temp_table_name}" AS SELECT {cols_def} FROM "{schema}"."{table}" WHERE FALSE;'
            )

            # Step 3: Stream DataFrame into temp table via COPY FROM STDIN
            csv_buffer = io.StringIO()
            sub_df = df[matched_cols].copy()

            # Map column data types from database schema
            col_type_map = {c[0]: c[1].lower() for c in col_info}

            for col in sub_df.columns:
                dtype_name = col_type_map.get(col, "")
                if pd.api.types.is_bool_dtype(sub_df[col]):
                    sub_df[col] = sub_df[col].map({True: "true", False: "false"})
                elif dtype_name in ("integer", "bigint", "smallint"):
                    # Cast floats with .0 (e.g. 1996.0) to clean integers
                    sub_df[col] = sub_df[col].apply(
                        lambda x: str(int(float(x))) if pd.notna(x) and str(x).strip() != "" and str(x).strip().lower() != "nan" else None
                    )
                elif dtype_name in ("numeric", "double precision", "real"):
                    sub_df[col] = sub_df[col].apply(
                        lambda x: str(float(x)) if pd.notna(x) and str(x).strip() != "" and str(x).strip().lower() != "nan" else None
                    )

            sub_df.to_csv(
                csv_buffer,
                index=False,
                header=False,
                sep="\t",
                na_rep="",
                quoting=csv.QUOTE_MINIMAL,
            )
            csv_buffer.seek(0)

            cur.copy_expert(
                f'COPY "{temp_table_name}" ({cols_def}) FROM STDIN WITH (FORMAT csv, DELIMITER E\'\\t\', QUOTE \'"\', ESCAPE \'"\', NULL \'\');',
                csv_buffer,
            )

            # Step 4: Execute UPSERT from temp table into persistent table
            keys_clause = ", ".join([f'"{k}"' for k in keys])
            non_key_cols = [c for c in matched_cols if c not in keys]

            if non_key_cols:
                update_set = ", ".join([f'"{c}" = EXCLUDED."{c}"' for c in non_key_cols])
                upsert_sql = f"""
                INSERT INTO "{schema}"."{table}" ({cols_def})
                SELECT {cols_def} FROM "{temp_table_name}"
                ON CONFLICT ({keys_clause}) DO UPDATE SET
                    {update_set};
                """
            else:
                # If all columns constitute the key, simply do nothing on conflict
                upsert_sql = f"""
                INSERT INTO "{schema}"."{table}" ({cols_def})
                SELECT {cols_def} FROM "{temp_table_name}"
                ON CONFLICT ({keys_clause}) DO NOTHING;
                """

            cur.execute(upsert_sql)
            rows_loaded = cur.rowcount
            logger.info(f"Loaded/Upserted {rows_loaded:,} rows into {schema}.{table} via {temp_table_name}.")

            # Step 5: Clean up temp table
            cur.execute(f'DROP TABLE IF EXISTS "{temp_table_name}";')

        conn.commit()
        return len(df)
    except Exception as exc:
        conn.rollback()
        logger.error(f"Failed copy_upsert for {schema}.{table}: {exc}")
        raise
    finally:
        if should_close:
            conn.close()
