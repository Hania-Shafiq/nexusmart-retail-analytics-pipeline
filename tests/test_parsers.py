"""
Module: tests/test_parsers.py
Purpose: Unit tests for robust parsers in include/nexusmart/parsing.py.
Author: NexusMart Data Engineering Team
Compliance: AGENT_RULES.md Rule 2 (Unit testing with clear teaching assertions).
"""

import sys
import unittest
from pathlib import Path
import numpy as np
import pandas as pd

# Ensure include/ is available on sys.path
INCLUDE_DIR = Path(__file__).resolve().parents[1] / "include"
if str(INCLUDE_DIR) not in sys.path:
    sys.path.insert(0, str(INCLUDE_DIR))

from nexusmart.parsing import (
    clean_email,
    clean_text,
    norm_key,
    parse_date,
    parse_money,
    parse_phone,
)


class TestParsers(unittest.TestCase):
    """
    Unit test suite verifying all parsing and normalization functions.
    """

    # -------------------------------------------------------------------------
    # 1. Date Parsing Tests
    # -------------------------------------------------------------------------
    def test_ambiguous_date_dayfirst(self):
        """
        Critical test: In '03/04/2024', day is 3 and month is 4 (3rd April 2024).
        Pakistani slash notation is strictly day-first.
        """
        res = parse_date("03/04/2024")
        self.assertFalse(pd.isna(res), "03/04/2024 should parse successfully.")
        self.assertEqual(res.year, 2024)
        self.assertEqual(res.month, 4, "Month must be April (4), not March (3).")
        self.assertEqual(res.day, 3, "Day must be 3.")

    def test_unambiguous_dayfirst_date(self):
        """
        '13/05/2024' can only be 13th May 2024 since month cannot be 13.
        """
        res = parse_date("13/05/2024")
        self.assertFalse(pd.isna(res))
        self.assertEqual(res.year, 2024)
        self.assertEqual(res.month, 5)
        self.assertEqual(res.day, 13)

    def test_iso_date(self):
        """
        Standard ISO format '2024-05-13' parses as 13th May 2024.
        """
        res = parse_date("2024-05-13")
        self.assertFalse(pd.isna(res))
        self.assertEqual(res.year, 2024)
        self.assertEqual(res.month, 5)
        self.assertEqual(res.day, 13)

    def test_month_name_date(self):
        """
        Formatted month names like 'Mar 5 2024' or 'March 5 2024'.
        """
        res1 = parse_date("Mar 5 2024")
        self.assertFalse(pd.isna(res1))
        self.assertEqual(res1.year, 2024)
        self.assertEqual(res1.month, 3)
        self.assertEqual(res1.day, 5)

        res2 = parse_date("March 5 2024")
        self.assertFalse(pd.isna(res2))
        self.assertEqual(res2.month, 3)

    def test_impossible_calendar_dates(self):
        """
        Impossible dates like '30/02/2024', '2024-02-30', '31/04/2024', '00/00/2021'
        must return pd.NaT without crashing.
        """
        self.assertTrue(pd.isna(parse_date("30/02/2024")), "30/02/2024 is impossible.")
        self.assertTrue(pd.isna(parse_date("2024-02-30")), "2024-02-30 is impossible.")
        self.assertTrue(pd.isna(parse_date("31/04/2024")), "April has only 30 days.")
        self.assertTrue(pd.isna(parse_date("31/06/2024")), "June has only 30 days.")
        self.assertTrue(pd.isna(parse_date("2024-13-05")), "Month 13 does not exist.")
        self.assertTrue(pd.isna(parse_date("00/00/2021")), "00/00/2021 is invalid.")
        self.assertTrue(pd.isna(parse_date(None)), "None must return NaT.")

    def test_date_series(self):
        """
        Verifies that parse_date works seamlessly on a pandas Series.
        """
        s = pd.Series(["2024-01-15", "03/04/2024", "30/02/2024", "Mar 10 2024"])
        res = parse_date(s)
        self.assertIsInstance(res, pd.Series)
        self.assertEqual(res.iloc[0].month, 1)
        self.assertEqual(res.iloc[1].month, 4)
        self.assertTrue(pd.isna(res.iloc[2]))
        self.assertEqual(res.iloc[3].month, 3)

    # -------------------------------------------------------------------------
    # 2. Money Parsing Tests
    # -------------------------------------------------------------------------
    def test_parse_money_strings(self):
        """
        Verifies currency strings with prefixes, commas, and negative signs.
        """
        self.assertEqual(parse_money("Rs. 1,200"), 1200.0)
        self.assertEqual(parse_money("Rs 1250.50"), 1250.5)
        self.assertEqual(parse_money("  1,200  "), 1200.0)
        self.assertEqual(parse_money("Rs. -500"), -500.0)
        self.assertEqual(parse_money("-Rs. 500"), -500.0)
        self.assertEqual(parse_money(2500), 2500.0)
        self.assertIsNone(parse_money("free"))
        self.assertIsNone(parse_money("two"))
        self.assertIsNone(parse_money(None))

    def test_money_series(self):
        """
        Verifies parse_money on a pandas Series.
        """
        s = pd.Series(["Rs. 1,000", "2,500.75", "invalid", "Rs. 0"])
        res = parse_money(s)
        self.assertEqual(res.iloc[0], 1000.0)
        self.assertEqual(res.iloc[1], 2500.75)
        self.assertTrue(np.isnan(res.iloc[2]))
        self.assertEqual(res.iloc[3], 0.0)

    # -------------------------------------------------------------------------
    # 3. Phone Parsing Tests
    # -------------------------------------------------------------------------
    def test_phone_normalization(self):
        """
        Verifies Pakistani mobile normalization to +92XXXXXXXXXX.
        """
        # Standard 11-digit national format
        self.assertEqual(parse_phone("03001234567"), "+923001234567")
        # International with plus
        self.assertEqual(parse_phone("+923001234567"), "+923001234567")
        # International without plus
        self.assertEqual(parse_phone("923001234567"), "+923001234567")
        # Dashes and spaces
        self.assertEqual(parse_phone("0300-1234567"), "+923001234567")
        self.assertEqual(parse_phone("  +92 300 1234567  "), "+923001234567")
        # 10 digits missing leading zero
        self.assertEqual(parse_phone("3001234567"), "+923001234567")
        # Invalid phone numbers
        self.assertIsNone(parse_phone("12345"))
        self.assertIsNone(parse_phone("00000000000"))
        self.assertIsNone(parse_phone(None))

    # -------------------------------------------------------------------------
    # 4. Email & Text Cleaning Tests
    # -------------------------------------------------------------------------
    def test_clean_email(self):
        """
        Verifies email lowercasing and basic format validation.
        """
        self.assertEqual(clean_email("  ALI@EXAMPLE.COM  "), "ali@example.com")
        self.assertEqual(clean_email("user.name+tag@nexusmart.pk"), "user.name+tag@nexusmart.pk")
        self.assertIsNone(clean_email("not-an-email"))
        self.assertIsNone(clean_email("missing_at_domain.com"))
        self.assertIsNone(clean_email(None))

    def test_clean_text_and_norm_key(self):
        """
        Verifies whitespace collapse, title casing, and key normalization.
        """
        self.assertEqual(clean_text("  lahore   city  ", case="title"), "Lahore City")
        self.assertEqual(clean_text("tcs   express", case="upper"), "TCS EXPRESS")
        self.assertEqual(norm_key("Home & Kitchen (Special) "), "home and kitchen special")


if __name__ == "__main__":
    unittest.main()
