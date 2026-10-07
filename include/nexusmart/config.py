"""
Module: include/nexusmart/config.py
Purpose: Centralized configuration management for the NexusMart analytics pipeline.
         Reads all environment settings, paths, database connection parameters,
         and validation thresholds from environment variables and .env files.
Author: NexusMart Data Engineering Team
Compliance: AGENT_RULES.md Rule 3 (No Hard-Coding).
"""

import os
from pathlib import Path


def load_env_file(dotenv_path: Path | None = None) -> None:
    """
    Reads key-value pairs from a .env file and sets them into os.environ
    if not already defined in the execution environment.

    Args:
        dotenv_path: Optional custom path to the .env file.
                     Defaults to the project root directory.
    """
    if dotenv_path is None:
        # Resolve project root: this file is at include/nexusmart/config.py -> parents[2] is root
        dotenv_path = Path(__file__).resolve().parents[2] / ".env"

    if not dotenv_path.is_file():
        return

    with open(dotenv_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            # Ignore empty lines and comment lines starting with #
            if not line or line.startswith("#"):
                continue
            if "=" in line:
                key, val = line.split("=", 1)
                key = key.strip()
                val = val.strip().strip("'\"")
                # Do not override existing environment variables if already set
                if key and key not in os.environ:
                    os.environ[key] = val


# Load .env variables automatically on module import
load_env_file()

# -----------------------------------------------------------------------------
# 1. Filesystem Paths
# -----------------------------------------------------------------------------
# Base root of the project repository
PROJECT_ROOT: Path = Path(__file__).resolve().parents[2]

# Directory containing incoming raw batch CSV data files
# Rule 3: Configurable via INPUT_DIR environment variable
INPUT_DIR: Path = Path(os.getenv("INPUT_DIR", "data/input/batch_01_main"))
if not INPUT_DIR.is_absolute():
    INPUT_DIR = PROJECT_ROOT / INPUT_DIR

if not (INPUT_DIR / "locations.csv").exists() and (INPUT_DIR / "batch_01_main" / "locations.csv").exists():
    INPUT_DIR = INPUT_DIR / "batch_01_main"

# Directory for cleaned outputs, intermediate datasets, and reject audits
OUTPUT_DIR: Path = Path(os.getenv("OUTPUT_DIR", "data/output"))
if not OUTPUT_DIR.is_absolute():
    OUTPUT_DIR = PROJECT_ROOT / OUTPUT_DIR

# Dedicated subdirectory for quarantine reject CSV audits (Rule 4)
REJECTS_DIR: Path = OUTPUT_DIR / "rejects"
REJECTS_DIR.mkdir(parents=True, exist_ok=True)

# Directory containing database initialization and loader SQL scripts
SQL_DIR: Path = Path(os.getenv("SQL_DIR", "sql"))
if not SQL_DIR.is_absolute():
    SQL_DIR = PROJECT_ROOT / SQL_DIR

from urllib.parse import urlparse

# -----------------------------------------------------------------------------
# 2. PostgreSQL Warehouse Database Credentials
# -----------------------------------------------------------------------------
# Parse WAREHOUSE_URL if present in the environment
_warehouse_url_env = os.getenv("WAREHOUSE_URL")
if _warehouse_url_env:
    _clean_url = _warehouse_url_env.replace("+psycopg2", "")
    _parsed = urlparse(_clean_url)
    _default_host = _parsed.hostname or "warehouse-db"
    _default_port = _parsed.port or 5432
    _default_user = _parsed.username or "warehouse"
    _default_pw = _parsed.password or "warehouse_pw_123"
    _default_db = _parsed.path.lstrip("/") or "nexusmart"
else:
    _default_host = "localhost"
    _default_port = 5437
    _default_user = "warehouse"
    _default_pw = "warehouse_pw_123"
    _default_db = "nexusmart"

# Database host: 'localhost' for local development or 'warehouse-db' in Docker network
DB_HOST: str = os.getenv("WAREHOUSE_HOST", _default_host)
DB_PORT: int = int(os.getenv("WAREHOUSE_PORT", str(_default_port)))
DB_NAME: str = os.getenv("WAREHOUSE_DB", _default_db)
DB_USER: str = os.getenv("WAREHOUSE_USER", _default_user)
DB_PASSWORD: str = os.getenv("WAREHOUSE_PASSWORD", _default_pw)

# Inside Docker container, never use localhost for warehouse
_is_docker = os.path.exists("/.dockerenv") or Path("/opt/airflow").is_dir()
if _is_docker:
    if DB_HOST in ("localhost", "127.0.0.1"):
        DB_HOST = "warehouse-db"
    if DB_PORT == 5437:
        DB_PORT = 5432
else:
    # On Windows host, map localhost to 127.0.0.1 to avoid IPv6 ::1 timeout
    if DB_HOST == "localhost":
        DB_HOST = "127.0.0.1"

# Formatted SQLAlchemy / psycopg connection string
WAREHOUSE_URL: str = os.getenv(
    "WAREHOUSE_URL",
    f"postgresql+psycopg2://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
)

# -----------------------------------------------------------------------------
# 3. Quality & Rejection Thresholds
# -----------------------------------------------------------------------------
# Maximum acceptable percentage of rejected records before raising pipeline alarm
# Default 0.05 represents a 5% rejection tolerance
MAX_REJECT_RATE_THRESHOLD: float = float(os.getenv("MAX_REJECT_RATE_THRESHOLD", "0.05"))

# -----------------------------------------------------------------------------
# 4. Delivery SLA Thresholds (Days)
# -----------------------------------------------------------------------------
SLA_METRO_DAYS: int = int(os.getenv("SLA_METRO_DAYS", "3"))
SLA_TIER2_DAYS: int = int(os.getenv("SLA_TIER2_DAYS", "4"))
SLA_TIER3_DAYS: int = int(os.getenv("SLA_TIER3_DAYS", "6"))

# -----------------------------------------------------------------------------
# 5. Data Quality Gate Thresholds
# -----------------------------------------------------------------------------
DQ_MAX_ORPHAN_PRODUCT_RATE_PCT: float = float(os.getenv("DQ_MAX_ORPHAN_PRODUCT_RATE_PCT", "1.0"))
DQ_MAX_ORPHAN_CUSTOMER_RATE_PCT: float = float(os.getenv("DQ_MAX_ORPHAN_CUSTOMER_RATE_PCT", "1.0"))
DQ_MAX_UNKNOWN_LOCATION_RATE_PCT: float = float(os.getenv("DQ_MAX_UNKNOWN_LOCATION_RATE_PCT", "3.0"))
DQ_MAX_SHIPPING_FEE_ALLOC_DIFF_PCT: float = float(os.getenv("DQ_MAX_SHIPPING_FEE_ALLOC_DIFF_PCT", "0.1"))
DQ_MIN_ORDER_TOTAL_MATCH_PCT: float = float(os.getenv("DQ_MIN_ORDER_TOTAL_MATCH_PCT", "90.0"))
DQ_MAX_REJECT_RATE_ORDER_ITEMS_PCT: float = float(os.getenv("DQ_MAX_REJECT_RATE_ORDER_ITEMS_PCT", "1.0"))
DQ_MAX_REJECT_RATE_RETURNS_PCT: float = float(os.getenv("DQ_MAX_REJECT_RATE_RETURNS_PCT", "3.0"))
DQ_MAX_NMV_DIFF_PCT: float = float(os.getenv("DQ_MAX_NMV_DIFF_PCT", "5.0"))

# -----------------------------------------------------------------------------
# 6. Seller Quality Scorecard Weights & Parameters
# -----------------------------------------------------------------------------
# Minimum order lines required for seller eligibility (otherwise NULL / Insufficient data)
SELLER_MIN_LINES_THRESHOLD: int = int(os.getenv("SELLER_MIN_LINES_THRESHOLD", "30"))

# Score component weights (Sum = 1.00 / 100%)
SELLER_WEIGHT_REVENUE: float = float(os.getenv("SELLER_WEIGHT_REVENUE", "0.30"))  # 30% revenue percentile
SELLER_WEIGHT_RETURN: float = float(os.getenv("SELLER_WEIGHT_RETURN", "0.25"))    # 25% return resilience
SELLER_WEIGHT_CANCEL: float = float(os.getenv("SELLER_WEIGHT_CANCEL", "0.20"))    # 20% fulfilment reliability
SELLER_WEIGHT_ON_TIME: float = float(os.getenv("SELLER_WEIGHT_ON_TIME", "0.25"))  # 25% on-time delivery rate

# Benchmark ceiling caps for return and cancellation rates
SELLER_RETURN_RATE_CAP: float = float(os.getenv("SELLER_RETURN_RATE_CAP", "0.20"))  # 20% cap
SELLER_CANCEL_RATE_CAP: float = float(os.getenv("SELLER_CANCEL_RATE_CAP", "0.20"))  # 20% cap


