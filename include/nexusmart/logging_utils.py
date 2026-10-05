"""
Module: include/nexusmart/logging_utils.py
Purpose: Provides structured execution logging and records row-level audit invariants
         (rows_read, rows_rejected, rows_loaded) into audit.pipeline_run_log.
Author: NexusMart Data Engineering Team
Compliance: AGENT_RULES.md Rule 4 (Never silently drop rows) & Rule 6 (Logging).
"""

import logging
import sys
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional

# Configure standard console logger with timestamp and severity level
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)

logger = logging.getLogger("nexusmart.pipeline")


def get_logger(name: str) -> logging.Logger:
    """
    Returns a configured logger instance namespaced for a specific task or module.

    Args:
        name: Name of the calling module or task (e.g. 'clean_locations').

    Returns:
        logging.Logger: Configured logger.
    """
    return logging.getLogger(f"nexusmart.{name}")


def generate_run_id() -> str:
    """
    Generates a unique execution identifier for tracking a pipeline run.

    Returns:
        str: A UUID4 string representing the pipeline execution run ID.
    """
    return f"run_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:8]}"


def log_step_metrics(
    task_name: str,
    rows_read: int,
    rows_clean: int,
    rows_rejected: int,
    rows_merged: int = 0,
    run_id: Optional[str] = None,
    started_at: Optional[datetime] = None,
    status: str = "SUCCESS",
    error_message: Optional[str] = None,
    db_connection: Any = None,
) -> Dict[str, Any]:
    """
    Validates the pipeline cleaning invariant, logs metric summaries to console,
    and records execution telemetry into audit.pipeline_run_log in the warehouse.

    Cleaning Invariant (AGENT_RULES.md Rule 4):
        rows_read == rows_clean + rows_rejected (+ rows_merged)

    Args:
        task_name: Identifier of the step being audited (e.g. 'clean_locations').
        rows_read: Total count of input rows ingested from source file.
        rows_clean: Total count of successfully cleaned and validated rows.
        rows_rejected: Total count of quarantined bad rows.
        rows_merged: Total count of duplicates merged into golden records.
        run_id: Unique orchestration run identifier. Generated if not supplied.
        started_at: Timestamp when task began execution.
        status: Execution status ('SUCCESS', 'FAILED', 'WARNING').
        error_message: Details if the task encountered a failure.
        db_connection: Optional database connection or SQLAlchemy engine to write log.

    Returns:
        dict: Summary dictionary containing logged audit metrics.
    """
    # Use UTC timestamp for finished time
    finished_at = datetime.now(timezone.utc)
    if started_at is None:
        started_at = finished_at

    duration_seconds = (finished_at - started_at).total_seconds()
    if run_id is None:
        run_id = generate_run_id()

    # Rule 4 Audit Invariant check: Verify all read rows are accounted for
    expected_sum = rows_clean + rows_rejected + rows_merged
    invariant_holds = (rows_read == expected_sum)

    # Calculate rejection percentage to alert against anomaly spikes
    reject_rate = (rows_rejected / rows_read * 100.0) if rows_read > 0 else 0.0

    # Console logging for immediate operational visibility
    log_msg = (
        f"[{task_name}] run_id={run_id} | "
        f"rows_read={rows_read:,} | rows_clean={rows_clean:,} | "
        f"rows_rejected={rows_rejected:,} ({reject_rate:.2f}%) | "
        f"rows_merged={rows_merged:,} | invariant_balanced={invariant_holds} | "
        f"duration={duration_seconds:.2f}s | status={status}"
    )

    if invariant_holds:
        logger.info(log_msg)
    else:
        logger.warning(
            f"INVARIANT VIOLATION in {task_name}: rows_read ({rows_read}) != "
            f"clean ({rows_clean}) + rejected ({rows_rejected}) + merged ({rows_merged})"
        )

    # Optional database persistence into audit.pipeline_run_log (sql/04_reject_tables.sql)
    if db_connection is not None:
        try:
            # Prepare insert statement matching audit.pipeline_run_log DDL
            insert_sql = """
                INSERT INTO audit.pipeline_run_log (
                    run_id, task_name, rows_read, rows_rejected, rows_loaded,
                    status, started_at, finished_at, duration_seconds, error_message
                ) VALUES (
                    %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
                )
            """
            cursor = db_connection.cursor()
            cursor.execute(
                insert_sql,
                (
                    run_id,
                    task_name,
                    rows_read,
                    rows_rejected,
                    rows_clean,
                    status,
                    started_at,
                    finished_at,
                    duration_seconds,
                    error_message,
                ),
            )
            db_connection.commit()
            cursor.close()
        except Exception as e:
            logger.error(f"Failed to record audit log to database: {e}")

    return {
        "run_id": run_id,
        "task_name": task_name,
        "rows_read": rows_read,
        "rows_clean": rows_clean,
        "rows_rejected": rows_rejected,
        "rows_merged": rows_merged,
        "reject_rate_pct": round(reject_rate, 2),
        "invariant_balanced": invariant_holds,
        "duration_seconds": round(duration_seconds, 2),
        "status": status,
    }
