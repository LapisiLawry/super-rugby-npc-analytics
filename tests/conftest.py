"""Shared pytest fixtures building an isolated synthetic DuckDB warehouse."""

from __future__ import annotations

from pathlib import Path

import pytest

from rugby_platform.cli import build_all
from rugby_platform.pipeline.synthetic import generate_synthetic_dataset


@pytest.fixture(scope="session")
def synthetic_warehouse(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    root = tmp_path_factory.mktemp("rugby_ci")
    raw_dir = root / "synthetic"
    db_path = root / "warehouse" / "test_rugby.duckdb"
    parquet_dir = root / "parquet"

    generate_synthetic_dataset(raw_dir, seed=42)
    build_all(raw_dir=raw_dir, db_path=db_path, parquet_dir=parquet_dir, simulate=True)
    return {"raw_dir": raw_dir, "db_path": db_path, "parquet_dir": parquet_dir}
