"""Repository filesystem paths and environment variable overrides."""

from __future__ import annotations

import os
from pathlib import Path

PACKAGE_ROOT = Path(__file__).resolve().parents[3]
DBT_PROJECT_DIR = PACKAGE_ROOT / "dbt_project"


def get_raw_dir() -> Path:
    raw = os.getenv("RUGBY_RAW_DIR")
    if raw:
        return Path(raw).expanduser().resolve()
    default_real = PACKAGE_ROOT / "data" / "raw"
    if default_real.exists() and any(default_real.glob("opta_*.txt")):
        return default_real
    return PACKAGE_ROOT / "data" / "synthetic"


def get_synthetic_dir() -> Path:
    return PACKAGE_ROOT / "data" / "synthetic"


def get_db_path() -> Path:
    val = os.getenv("RUGBY_DB_PATH")
    if val:
        return Path(val).expanduser().resolve()
    return PACKAGE_ROOT / "data" / "warehouse" / "rugby.duckdb"


def get_parquet_dir() -> Path:
    val = os.getenv("RUGBY_PARQUET_DIR")
    if val:
        return Path(val).expanduser().resolve()
    return PACKAGE_ROOT / "data" / "parquet"
