"""Tests for the 8-Dimension Data Quality Framework."""

from __future__ import annotations

from pathlib import Path

from rugby_platform.dq import run_data_quality_audit


def test_eight_dimensions_captured_and_gold_gates_pass(synthetic_warehouse: dict[str, Path]) -> None:
    report = run_data_quality_audit(
        db_path=synthetic_warehouse["db_path"],
        parquet_dir=synthetic_warehouse["parquet_dir"],
    )
    dim_names = {d["dimension"] for d in report.dimensions}
    expected = {
        "Completeness",
        "Validity",
        "Consistency",
        "Uniqueness",
        "Timeliness",
        "Integrity",
        "Accuracy",
        "Reliability",
    }
    assert dim_names == expected
    assert 0.0 < report.overall_score <= 100.0

    by_check = {c["check_name"]: c for c in report.checks}
    assert by_check["Gold row_id primary key uniqueness"]["status"] == "PASS"
    assert by_check["Gold weight > 0 guard"]["status"] == "PASS"
    assert by_check["Era NULL discipline (unrecorded stats never stored as fake 0)"]["status"] == "PASS"

    # Deliberately injected Bronze Opta bugs must be surfaced by DQ
    assert by_check["Sentinel negative/zero player weights in Bronze"]["failed_rows"] > 0
    assert by_check["Out-of-range [0,1] tackle height & ruck percentages"]["failed_rows"] > 0
    assert (synthetic_warehouse["parquet_dir"] / "dq_report.json").exists()
