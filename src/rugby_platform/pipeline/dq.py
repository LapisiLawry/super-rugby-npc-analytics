"""8-Dimension Data Quality Framework orchestrator."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from rugby_platform.pipeline.dq_checks import collect_anomaly_samples, evaluate_all_checks
from rugby_platform.pipeline.ingest import duckdb_conn


@dataclass
class DQReport:
    overall_score: float
    dimensions: list[dict]
    checks: list[dict]
    anomalies: list[dict]


def run_data_quality_audit(db_path: Path, parquet_dir: Path | None = None) -> DQReport:
    """Run all 8 Data Quality dimensions in SQL and persist to `dq.*` DuckDB tables."""
    with duckdb_conn(db_path) as con:
        checks = evaluate_all_checks(con)
        anomalies = collect_anomaly_samples(con)

        checks_df = pd.DataFrame(checks)
        dim_df = (
            checks_df.groupby("dimension", as_index=False)
            .agg(checks_run=("check_name", "count"), failed_rows=("failed_rows", "sum"), score=("score", "mean"))
            .sort_values("score", ascending=True)
        )
        dim_df["score"] = dim_df["score"].round(2)
        overall_score = round(float(dim_df["score"].mean()), 2)
        anomalies_df = pd.DataFrame(
            anomalies,
            columns=["dimension", "anomaly_type", "source_file", "competition", "season_year", "player_name", "team_name", "raw_value"],
        )

        con.execute("CREATE SCHEMA IF NOT EXISTS dq;")
        con.register("checks_df", checks_df)
        con.register("dim_df", dim_df)
        con.register("anomalies_df", anomalies_df)
        con.execute("CREATE OR REPLACE TABLE dq.check_results AS SELECT * FROM checks_df;")
        con.execute("CREATE OR REPLACE TABLE dq.dimension_scores AS SELECT * FROM dim_df;")
        con.execute("CREATE OR REPLACE TABLE dq.anomaly_samples AS SELECT * FROM anomalies_df;")

    if parquet_dir is not None:
        dq_pq = Path(parquet_dir)
        dq_pq.mkdir(parents=True, exist_ok=True)
        report_payload = {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "overall_score": overall_score,
            "dimensions": dim_df.to_dict(orient="records"),
            "checks": checks_df.to_dict(orient="records"),
            "anomaly_samples_count": len(anomalies_df),
        }
        (dq_pq / "dq_report.json").write_text(json.dumps(report_payload, indent=2), encoding="utf-8")

    return DQReport(
        overall_score=overall_score,
        dimensions=dim_df.to_dict(orient="records"),
        checks=checks_df.to_dict(orient="records"),
        anomalies=anomalies_df.to_dict(orient="records"),
    )
