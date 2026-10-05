"""
Module: include/nexusmart/parsing.py
Purpose: Robust data parsers and text cleaners for the NexusMart retail analytics pipeline.
         Handles day-first dates with impossible date filtering, currency parsing,
         Pakistani phone number standardization to +92XXXXXXXXXX, and email/text normalization.
Author: NexusMart Data Engineering Team
Compliance: AGENT_RULES.md Rule 2 (Docstrings & teaching comments) & docs/cleaning_rules.md.
"""

import re
from typing import Any, Optional, Union
import numpy as np
import pandas as pd


def parse_date(
    val: Union[str, pd.Series, None],
) -> Union[pd.Timestamp, pd.Series]:
    """
    Parses date strings into pandas datetime (Timestamp or Series) with strict day-first
    priority and impossible date rejection.

    Format Hierarchy (Section 2.2 of cleaning_rules.md):
        1. ISO 8601 (YYYY-MM-DD)
        2. Day-first slash (DD/MM/YYYY) - e.g. 03/04/2024 is April 3, 2024.
        3. Textual month (e.g. 'Mar 5 2024', '5 Mar 2024')
        4. Impossible calendar dates (e.g. 30/02/2024, 2024-02-30, 31/04/2024) -> pd.NaT

    Args:
        val: A single string date, or a pandas Series of date strings.

    Returns:
        pd.Timestamp or pd.Series: Parsed datetime object(s) with impossible dates as pd.NaT.
    """
    is_series = isinstance(val, pd.Series)
    s = val if is_series else pd.Series([val])

    # Convert to string and strip whitespace
    s = s.astype("string").str.strip()

    # Pass 1: Strict ISO format YYYY-MM-DD
    # We use exact format matching so '2024-02-30' is automatically coerced to NaT
    iso_dt = pd.to_datetime(s, format="%Y-%m-%d", errors="coerce")

    # Pass 2: Strict Day-First Slash format DD/MM/YYYY
    # Crucial for ambiguity: '03/04/2024' must be interpreted as 3rd April 2024
    dmy_dt = pd.to_datetime(s, format="%d/%m/%Y", errors="coerce")

    # Pass 3: Textual month names (e.g. 'Mar 5 2024' or 'March 5 2024')
    mon_dt1 = pd.to_datetime(s, format="%b %d %Y", errors="coerce")
    mon_dt2 = pd.to_datetime(s, format="%B %d %Y", errors="coerce")
    mon_dt3 = pd.to_datetime(s, format="%d %b %Y", errors="coerce")

    # Cascade matches by priority order
    result = iso_dt.fillna(dmy_dt).fillna(mon_dt1).fillna(mon_dt2).fillna(mon_dt3)

    # For any remaining non-empty strings:
    # If the string started with YYYY- (e.g. '2024-13-05' or '2024-02-30') or '00/00/',
    # it was an invalid calendar date and must strictly remain NaT.
    # Only try fallback on other non-ISO textual patterns.
    is_hyphen_year = s.str.match(r"^\d{4}-", na=False)
    is_all_zero_date = s.str.contains(r"^00[/|-]00", na=False)
    unresolved_mask = s.notna() & (s != "") & result.isna() & ~is_hyphen_year & ~is_all_zero_date

    if unresolved_mask.any():
        fallback_dt = pd.to_datetime(
            s[unresolved_mask], format="mixed", errors="coerce", dayfirst=True
        )
        result.update(fallback_dt)

    return result if is_series else result.iloc[0]


def parse_money(
    val: Union[str, float, int, pd.Series, None],
) -> Union[float, pd.Series]:
    """
    Parses currency and monetary strings (e.g. 'Rs. 1,200', 'Rs 1250.50') into clean floats.

    Rules:
        - Strips case-insensitive 'Rs.' or 'Rs' prefix.
        - Strips thousands commas (',') and whitespace.
        - Preserves negative signs (e.g. '-500.00', 'Rs. -500').
        - Garbage text words (e.g. 'two', 'free') are coerced to np.nan.

    Args:
        val: A scalar string/number, or a pandas Series of monetary representations.

    Returns:
        float or pd.Series: Clean float value(s) with invalid entries as np.nan.
    """
    is_series = isinstance(val, pd.Series)
    s = val if is_series else pd.Series([val])

    # Convert to string and strip
    str_s = s.astype("string").str.strip()

    # Handle negative signs preceding or succeeding Rs (e.g. '-Rs. 500' or 'Rs. -500')
    cleaned = (
        str_s.str.replace(r"(?i)\s*rs\.?\s*", "", regex=True)
        .str.replace(",", "", regex=False)
        .str.replace(" ", "", regex=False)
    )

    result = pd.to_numeric(cleaned, errors="coerce").astype("float64")
    return result if is_series else (None if pd.isna(result.iloc[0]) else float(result.iloc[0]))


def parse_phone(
    val: Union[str, pd.Series, None],
) -> Union[Optional[str], pd.Series]:
    """
    Normalizes Pakistani telephone numbers to international E.164 standard: +92XXXXXXXXXX.

    Valid Pakistani Mobile Rules:
        - 11-digit national format starting with 03 (e.g. '03001234567') -> '+923001234567'
        - 12-digit international format starting with 923 (e.g. '923001234567') -> '+923001234567'
        - Numbers with spaces/dashes (e.g. '0300-1234567', '+92 300 1234567') -> '+923001234567'
        - Invalid numbers (e.g. wrong digit counts, garbage text) -> None / pd.NA

    Args:
        val: Single phone string or pandas Series of phone numbers.

    Returns:
        Optional[str] or pd.Series: Normalized phone number(s) in '+92XXXXXXXXXX' format.
    """
    is_series = isinstance(val, pd.Series)
    s = val if is_series else pd.Series([val])

    def _normalize_single_phone(phone_str: Any) -> Optional[str]:
        if pd.isna(phone_str):
            return None
        # Extract digits only
        digits = re.sub(r"\D", "", str(phone_str))
        if not digits:
            return None

        # Case 1: Standard national 11 digits starting with 03 (e.g. 03001234567)
        if len(digits) == 11 and digits.startswith("03"):
            return f"+92{digits[1:]}"

        # Case 2: 12 digits starting with 923 (e.g. 923001234567)
        if len(digits) == 12 and digits.startswith("923"):
            return f"+{digits}"

        # Case 3: 10 digits starting with 3 (e.g. 3001234567 missing leading 0)
        if len(digits) == 10 and digits.startswith("3"):
            return f"+92{digits}"

        # Any other length or prefix is an invalid phone number
        return None

    result = s.apply(_normalize_single_phone)
    return result if is_series else result.iloc[0]


def clean_email(
    val: Union[str, pd.Series, None],
) -> Union[Optional[str], pd.Series]:
    """
    Standardizes email addresses by trimming whitespace, lowercasing, and verifying
    basic RFC structure containing '@' and a domain dot.

    Args:
        val: Single email string or pandas Series.

    Returns:
        Optional[str] or pd.Series: Cleaned lowercase email or None if invalid.
    """
    is_series = isinstance(val, pd.Series)
    s = val if is_series else pd.Series([val])

    # Basic regex pattern for valid email format
    email_pattern = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

    def _clean_single_email(email_str: Any) -> Optional[str]:
        if pd.isna(email_str):
            return None
        cleaned = str(email_str).strip().lower()
        if not cleaned or not email_pattern.match(cleaned):
            return None
        return cleaned

    result = s.apply(_clean_single_email)
    return result if is_series else result.iloc[0]


def clean_text(
    val: Union[str, pd.Series, None],
    case: str = "title",
) -> Union[Optional[str], pd.Series]:
    """
    Standardizes text strings by trimming leading/trailing whitespace, collapsing
    multiple internal spaces into a single space, and applying casing rules.

    Args:
        val: Single text string or pandas Series.
        case: Target casing: 'title' (default), 'upper', 'lower', or 'none'.

    Returns:
        Optional[str] or pd.Series: Cleaned text string(s).
    """
    is_series = isinstance(val, pd.Series)
    s = val if is_series else pd.Series([val])

    def _clean_single_text(text_val: Any) -> Optional[str]:
        if pd.isna(text_val):
            return None
        # Collapse multiple whitespace characters (tabs, spaces) into a single space
        t = re.sub(r"\s+", " ", str(text_val).strip())
        if not t:
            return None

        if case == "title":
            return t.title()
        elif case == "upper":
            return t.upper()
        elif case == "lower":
            return t.lower()
        return t

    result = s.apply(_clean_single_text)
    return result if is_series else result.iloc[0]


def norm_key(text_val: Any) -> str:
    """
    Creates a normalized key for dictionary lookup: converts to lowercase, replaces '&'
    with ' and ', strips non-alphanumeric characters, and collapses spaces.

    Example:
        'Home & Kitchen ' -> 'home and kitchen'

    Args:
        text_val: Raw label or string.

    Returns:
        str: Normalized key string.
    """
    if pd.isna(text_val):
        return ""
    t = str(text_val).lower().replace("&", " and ")
    # Keep only letters, digits, and spaces
    t = re.sub(r"[^a-z0-9\s]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


# Mapping of English word numbers to integers for OIT-01
WORD_TO_NUMBER: dict[str, int] = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
    "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19, "twenty": 20,
}


def parse_quantity(val: Any) -> Optional[int]:
    """
    Parses item quantity representations (integers, floats, or English word numbers like 'two', 'five').

    Args:
        val: Raw quantity value.

    Returns:
        Optional[int]: Clean integer quantity, or None if unparseable.
    """
    if pd.isna(val):
        return None

    # If already integer/float
    if isinstance(val, (int, np.integer)):
        return int(val)
    if isinstance(val, (float, np.floating)):
        return int(val) if not np.isnan(val) else None

    # Handle string representations
    s = str(val).strip().lower()
    if not s:
        return None

    # Check word number map
    if s in WORD_TO_NUMBER:
        return WORD_TO_NUMBER[s]

    # Try numeric conversion
    try:
        f = float(s)
        return int(f)
    except ValueError:
        return None


def extract_discount_pct(code: Any) -> int:
    """
    Extracts the numerical percentage from promotional voucher codes (e.g. 'SAVE10' -> 10, 'WELCOME20' -> 20).

    Args:
        code: Voucher code string.

    Returns:
        int: Discount percentage (0 if no valid code or no digits).
    """
    if pd.isna(code) or not str(code).strip():
        return 0
    m = re.search(r"(\d+)", str(code))
    if m:
        pct = int(m.group(1))
        if 1 <= pct <= 90:
            return pct
    return 0

