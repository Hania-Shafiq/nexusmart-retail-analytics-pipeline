"""
Module: include/nexusmart/vocab.py
Purpose: Canonical dictionaries and vocabulary lookup engines for the NexusMart pipeline.
         Standardizes categories, couriers, provinces, order/delivery/payment statuses,
         payment methods, return reasons, and tiers.
Author: NexusMart Data Engineering Team
Compliance: AGENT_RULES.md Rule 2 (Comments) & docs/cleaning_rules.md Section 3.
"""

from typing import Any, Dict, Optional
from nexusmart.parsing import norm_key

# -----------------------------------------------------------------------------
# 1. Pakistan Provinces & Administrative Territories
# -----------------------------------------------------------------------------
PROVINCE_MAP: Dict[str, str] = {
    "punjab": "Punjab",
    "panjab": "Punjab",
    "sindh": "Sindh",
    "sind": "Sindh",
    "khyber pakhtunkhwa": "Khyber Pakhtunkhwa",
    "kp": "Khyber Pakhtunkhwa",
    "kpk": "Khyber Pakhtunkhwa",
    "balochistan": "Balochistan",
    "baluchistan": "Balochistan",
    "gilgit baltistan": "Gilgit-Baltistan",
    "gb": "Gilgit-Baltistan",
    "azad kashmir": "Azad Kashmir",
    "ajk": "Azad Kashmir",
    "azad jammu and kashmir": "Azad Kashmir",
    "islamabad capital territory": "Islamabad Capital Territory",
    "islamabad": "Islamabad Capital Territory",
    "ict": "Islamabad Capital Territory",
}

# Known major cities to province fallback lookup (for missing provinces in LOC-02)
CITY_PROVINCE_LOOKUP: Dict[str, str] = {
    "karachi": "Sindh",
    "hyderabad": "Sindh",
    "sukkur": "Sindh",
    "lahore": "Punjab",
    "rawalpindi": "Punjab",
    "faisalabad": "Punjab",
    "multan": "Punjab",
    "gujranwala": "Punjab",
    "sialkot": "Punjab",
    "peshawar": "Khyber Pakhtunkhwa",
    "mardan": "Khyber Pakhtunkhwa",
    "abbottabad": "Khyber Pakhtunkhwa",
    "quetta": "Balochistan",
    "gwadar": "Balochistan",
    "islamabad": "Islamabad Capital Territory",
    "gilgit": "Gilgit-Baltistan",
    "muzaffarabad": "Azad Kashmir",
    "mirpur": "Azad Kashmir",
}

# -----------------------------------------------------------------------------
# 2. Population Tiers & Regions
# -----------------------------------------------------------------------------
POPULATION_TIER_MAP: Dict[str, str] = {
    "metro": "Metro",
    "tier 1": "Metro",
    "tier 2": "Tier-2",
    "tier2": "Tier-2",
    "tier 3": "Tier-3",
    "tier3": "Tier-3",
}

REGION_MAP: Dict[str, str] = {
    "north": "North",
    "central": "Central",
    "south": "South",
}

# -----------------------------------------------------------------------------
# 3. Product Categories (12 Canonical Domains)
# -----------------------------------------------------------------------------
CATEGORY_MAP: Dict[str, str] = {
    "electronics": "Electronics",
    "elec": "Electronics",
    "electronic items": "Electronics",
    "mobile and accessories": "Mobile & Accessories",
    "mobiles": "Mobile & Accessories",
    "mobile acc": "Mobile & Accessories",
    "fashion": "Fashion",
    "clothing": "Fashion",
    "fashion and apparel": "Fashion",
    "apparel": "Fashion",
    "footwear": "Footwear",
    "shoes": "Footwear",
    "home and kitchen": "Home & Kitchen",
    "home": "Home & Kitchen",
    "kitchen": "Home & Kitchen",
    "beauty and personal care": "Beauty & Personal Care",
    "beauty": "Beauty & Personal Care",
    "personal care": "Beauty & Personal Care",
    "health and wellness": "Health & Wellness",
    "health": "Health & Wellness",
    "wellness": "Health & Wellness",
    "grocery": "Grocery",
    "groceries": "Grocery",
    "food and grocery": "Grocery",
    "food": "Grocery",
    "toys and games": "Toys & Games",
    "toys": "Toys & Games",
    "games": "Toys & Games",
    "sports and outdoors": "Sports & Outdoors",
    "sports": "Sports & Outdoors",
    "books and stationery": "Books & Stationery",
    "books": "Books & Stationery",
    "stationery": "Books & Stationery",
    "stationary": "Books & Stationery",
    "automotive": "Automotive",
    "auto": "Automotive",
    "car accessories": "Automotive",
}

# -----------------------------------------------------------------------------
# 4. Order & Transaction Statuses
# -----------------------------------------------------------------------------
ORDER_STATUS_MAP: Dict[str, str] = {
    "delivered": "Delivered",
    "deliverd": "Delivered",
    "complete": "Delivered",
    "completed": "Delivered",
    "cancelled": "Cancelled",
    "canceled": "Cancelled",
    "returned": "Returned",
    "return": "Returned",
    "in transit": "In Transit",
    "in transit": "In Transit",
    "in-transit": "In Transit",
    "shipped": "In Transit",
}

DELIVERY_STATUS_MAP: Dict[str, str] = {
    "delivered": "Delivered",
    "deliverd": "Delivered",
    "complete": "Delivered",
    "completed": "Delivered",
    "in transit": "In Transit",
    "in-transit": "In Transit",
    "shipped": "In Transit",
    "returned to seller": "Returned to Seller",
    "rto": "Returned to Seller",
    "return to seller": "Returned to Seller",
}

PAYMENT_STATUS_MAP: Dict[str, str] = {
    "paid": "Paid",
    "complete": "Paid",
    "completed": "Paid",
    "success": "Paid",
    "pending": "Pending",
    "refunded": "Refunded",
    "refund": "Refunded",
    "cancelled": "Cancelled",
    "canceled": "Cancelled",
    "failed": "Failed",
}

PAYMENT_METHOD_MAP: Dict[str, str] = {
    "cod": "COD",
    "cash on delivery": "COD",
    "card": "Card",
    "credit card": "Card",
    "debit card": "Card",
    "credit debit card": "Card",
    "jazzcash": "JazzCash",
    "jazz cash": "JazzCash",
    "easypaisa": "EasyPaisa",
    "easy paisa": "EasyPaisa",
    "bank transfer": "Bank Transfer",
    "bank trf": "Bank Transfer",
}

CHANNEL_MAP: Dict[str, str] = {
    "app": "App",
    "mobile app": "App",
    "web": "Web",
    "website": "Web",
    "mobile web": "Mobile Web",
    "mweb": "Mobile Web",
}

COURIER_MAP: Dict[str, str] = {
    "tcs": "TCS",
    "tcs express": "TCS",
    "t c s": "TCS",
    "leopards": "Leopards",
    "leopard courier": "Leopards",
    "m and p": "M&P",
    "mnp": "M&P",
    "trax": "Trax",
    "postex": "PostEx",
    "blueex": "BlueEx",
    "blue ex": "BlueEx",
}

RETURN_STATUS_MAP: Dict[str, str] = {
    "refunded": "Refunded",
    "refund": "Refunded",
    "approved": "Approved",
    "rejected": "Rejected",
    "declined": "Rejected",
}

RETURN_REASON_MAP: Dict[str, str] = {
    "damaged product": "Damaged product",
    "damaged": "Damaged product",
    "broken": "Damaged product",
    "wrong item delivered": "Wrong item delivered",
    "wrong item": "Wrong item delivered",
    "wrong product": "Wrong item delivered",
    "not as described": "Not as described",
    "different from picture": "Not as described",
    "quality issue": "Quality issue",
    "poor quality": "Quality issue",
    "changed mind": "Changed mind",
    "no longer needed": "Changed mind",
    "late delivery": "Late delivery",
    "too late": "Late delivery",
    "missing parts": "Missing parts",
    "incomplete": "Missing parts",
    "size fit issue": "Size/fit issue",
    "wrong size": "Size/fit issue",
    "does not fit": "Size/fit issue",
    "colour mismatch": "Colour mismatch",
    "wrong color": "Colour mismatch",
    "color mismatch": "Colour mismatch",
}

SELLER_TIER_MAP: Dict[str, str] = {
    "gold": "Gold",
    "silver": "Silver",
    "bronze": "Bronze",
}

GENDER_MAP: Dict[str, str] = {
    "m": "M",
    "male": "M",
    "f": "F",
    "female": "F",
}


def canon_lookup(
    raw_val: Any,
    vocab_map: Dict[str, str],
    default: Optional[str] = "Unknown",
) -> Optional[str]:
    """
    Standardizes a raw string against a canonical vocabulary mapping using norm_key.

    Args:
        raw_val: Raw input label from CSV (e.g. ' Panjab ', 'ELEC').
        vocab_map: Mapping dictionary of normalized keys to canonical strings.
        default: Fallback string if no match found. Defaults to 'Unknown'.

    Returns:
        Optional[str]: Canonicalized label, or default if unresolvable.
    """
    if raw_val is None:
        return default
    key = norm_key(raw_val)
    if not key:
        return default
    return vocab_map.get(key, default)
