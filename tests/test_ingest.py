"""Tests for Opta JSONP parsing, incremental replay simulation, and Bronze/Gold contracts."""

from __future__ import annotations

from pathlib import Path

from rugby_platform.pipeline.ingest import duckdb_conn
from rugby_platform.pipeline.opta_parser import pick_opta_files


def test_synthetic_files_and_deduplication(synthetic_warehouse: dict[str, Path]) -> None:
    files = pick_opta_files(synthetic_warehouse["raw_dir"])
    assert len(files) == 15
    assert ("205", 2026) in files
    assert ("208", 2027) in files


def test_bronze_quarantine_and_schema_evolution(synthetic_warehouse: dict[str, Path]) -> None:
    with duckdb_conn(synthetic_warehouse["db_path"], read_only=True) as con:
        statuses = dict(
            con.execute("SELECT status, COUNT(*) FROM bronze.raw_ingestion_log GROUP BY status").fetchall()
        )
        assert statuses.get("Empty Stub", 0) == 3
        assert statuses.get("Loaded", 0) == 11
        assert any(k.startswith("Quarantined") for k in statuses)

        evo = con.execute(
            "SELECT season_year, stat_fields_count FROM bronze.schema_evolution_log WHERE stat_fields_count > 0 ORDER BY batch_step"
        ).fetchall()
        assert len(evo) >= 10
        assert evo[-1][1] > evo[0][1]


def test_gold_marts_unique_zero_mins_excluded_and_materialized(synthetic_warehouse: dict[str, Path]) -> None:
    with duckdb_conn(synthetic_warehouse["db_path"], read_only=True) as con:
        total, distinct_ids = con.execute(
            "SELECT COUNT(*), COUNT(DISTINCT row_id) FROM main.mart_player_seasons"
        ).fetchone()
        assert total > 0
        assert total == distinct_ids

        zero_mins = con.execute(
            "SELECT COUNT(*) FROM main.mart_player_seasons WHERE minutes_played_total <= 0"
        ).fetchone()[0]
        assert zero_mins == 0

        pre_2009 = con.execute(
            "SELECT COUNT(*) FROM main.mart_player_seasons WHERE competition = 'Super Rugby' AND year < 2009"
        ).fetchone()[0]
        assert pre_2009 == 0

        leaked_modern = con.execute(
            "SELECT COUNT(*) FROM main.mart_player_seasons WHERE year < 2021 AND post_contact_metres IS NOT NULL"
        ).fetchone()[0]
        assert leaked_modern == 0

        merged_teams = con.execute(
            "SELECT COUNT(*) FROM main.mart_player_seasons WHERE team_name LIKE '% / %'"
        ).fetchone()[0]
        assert merged_teams >= 1

        legacy_aliases = con.execute(
            "SELECT COUNT(*) FROM main.mart_player_seasons WHERE team_name IN ('Brumbies', 'Reds', 'Force', 'Manawatu')"
        ).fetchone()[0]
        assert legacy_aliases == 0

        mat_r = con.execute("SELECT COUNT(*) FROM main.mart_player_ratings").fetchone()[0]
        mat_roles = con.execute("SELECT COUNT(*) FROM main.mart_player_roles").fetchone()[0]
        assert mat_r == total
        assert mat_roles == total
