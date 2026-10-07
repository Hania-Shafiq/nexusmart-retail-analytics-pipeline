"""
Module: tests/test_dq_checks.py
Purpose: Unit and integration tests for Data Quality Gate checks in include/nexusmart/dq_checks.py.
Compliance: AGENT_RULES.md (Rule 2, 3, 5, 10).
"""

import sys
import unittest
from pathlib import Path
from datetime import datetime

# Ensure include/ is available on sys.path
INCLUDE_DIR = Path(__file__).resolve().parents[1] / "include"
if str(INCLUDE_DIR) not in sys.path:
    sys.path.insert(0, str(INCLUDE_DIR))

from nexusmart.db import get_connection
from nexusmart.dq_checks import (
    run_dq_gate,
    DataQualityGateError,
    ensure_dq_results_table,
    save_dq_result,
)
from nexusmart.logging_utils import generate_run_id


class TestDataQualityChecks(unittest.TestCase):
    """
    Test suite verifying all automated Data Quality Gate rules and gate failure behavior.
    """

    @classmethod
    def setUpClass(cls):
        """Set up database connection for testing."""
        cls.conn = get_connection()
        ensure_dq_results_table(cls.conn)

    @classmethod
    def tearDownClass(cls):
        """Clean up database connection."""
        if cls.conn and not cls.conn.closed:
            cls.conn.close()

    def test_run_dq_gate_success(self):
        """
        Verifies that all 13 DQ checks run and pass on clean warehouse data.
        """
        run_id = f"test_run_success_{generate_run_id()}"
        results = run_dq_gate(run_id=run_id, conn=self.conn)

        self.assertGreaterEqual(len(results), 15, "Expected at least 15 DQ checks to run.")

        check_names = {r["check_name"] for r in results}
        expected_checks = {
            "fact_rows_distinct_items",
            "fact_rows_match_staging",
            "no_negative_net_amount",
            "orphan_product_rate",
            "orphan_customer_rate",
            "unknown_location_rate",
            "fact_date_in_dim_date",
            "returned_amount_le_net_amount",
            "shipping_fee_alloc_integrity",
            "order_total_reconciliation",
            "reject_rate_order_items",
            "reject_rate_returns",
            "nmv_reconciliation",
            "no_customer_null_rfm_segment",
            "seller_quality_score_bounds",
        }
        self.assertTrue(expected_checks.issubset(check_names), f"Missing checks: {expected_checks - check_names}")

        for r in results:
            self.assertTrue(r["passed"], f"Check '{r['check_name']}' unexpectedly failed: {r}")
            self.assertIsNotNone(r["observed"], f"Check '{r['check_name']}' has null observed value.")

    def test_dq_results_persisted_to_database(self):
        """
        Verifies that results are stored in audit.dq_results table.
        """
        run_id = f"test_run_persist_{generate_run_id()}"
        run_dq_gate(run_id=run_id, conn=self.conn)

        with self.conn.cursor() as cur:
            cur.execute(
                "SELECT check_name, observed, rule, passed FROM audit.dq_results WHERE run_id = %s;",
                (run_id,)
            )
            rows = cur.fetchall()

        self.assertGreaterEqual(len(rows), 15, "Persisted results count should match checks run.")
        for row in rows:
            check_name, observed, rule, passed = row
            self.assertTrue(passed, f"Persisted check {check_name} should be marked passed.")
            self.assertIsNotNone(rule)

    def test_dq_gate_fails_on_impossibly_strict_threshold(self):
        """
        PROVES THE GATE FAILS:
        Sets an impossibly strict threshold (e.g. orphan product rate < 0.0001% when observed is ~0.29%),
        and verifies that run_dq_gate raises DataQualityGateError (causing Airflow task to go red).
        """
        run_id = f"test_run_strict_fail_{generate_run_id()}"
        impossibly_strict_overrides = {
            "DQ_MAX_ORPHAN_PRODUCT_RATE_PCT": 0.00001,  # Observed is ~0.2959%
        }

        with self.assertRaises(DataQualityGateError) as ctx:
            run_dq_gate(
                run_id=run_id,
                conn=self.conn,
                threshold_overrides=impossibly_strict_overrides,
            )

        err_msg = str(ctx.exception)
        self.assertIn("orphan_product_rate", err_msg)
        self.assertIn("Data Quality Gate Failed", err_msg)

        # Verify that the failing check was accurately recorded in audit.dq_results with passed = FALSE
        with self.conn.cursor() as cur:
            cur.execute(
                "SELECT passed, observed FROM audit.dq_results WHERE run_id = %s AND check_name = 'orphan_product_rate';",
                (run_id,)
            )
            record = cur.fetchone()

        self.assertIsNotNone(record)
        self.assertFalse(record[0], "Failing check must be persisted with passed = FALSE.")
        self.assertGreater(float(record[1]), 0.00001, "Observed orphan rate must exceed the strict threshold.")


if __name__ == "__main__":
    unittest.main()
