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

# Directory for cleaned outputs, intermediate datasets, and reject audits
OUTPUT_DIR: Path = Path(os.getenv("OUTPUT_DIR", "data/output"))
if not OUTPUT_DIR.is_absolute():
    OUTPUT_DIR = PROJECT_ROOT / OUTPUT_DIR

# Dedicated subdirectory for quarantine reject CSV audits (Rule 4)
REJECTS_DIR: Path = OUTPUT_DIR / "rejects"
REJECTS_DIR.mkdir(parents=True, exist_ok=True)

# -----------------------------------------------------------------------------
# 2. PostgreSQL Warehouse Database Credentials
# -----------------------------------------------------------------------------
# Database host: 'localhost' for local development or 'warehouse-db' in Docker network
DB_HOST: str = os.getenv("WAREHOUSE_HOST", "localhost")

# Database port: 5433 when mapping from host to container, or 5432 internal
DB_PORT: int = int(os.getenv("WAREHOUSE_PORT", "5433"))

# Database name, credentials
DB_NAME: str = os.getenv("WAREHOUSE_DB", "nexusmart")
DB_USER: str = os.getenv("WAREHOUSE_USER", "warehouse")
DB_PASSWORD: str = os.getenv("WAREHOUSE_PASSWORD", "warehouse_pw_123")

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


