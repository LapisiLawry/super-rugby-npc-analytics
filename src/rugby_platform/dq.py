"""8-Dimension Data Quality Framework executed against Bronze & Gold DuckDB tables."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from rugby_platform.ingest import duckdb_conn


@dataclass
class DQReport:
    overall_score: float
    dimensions: list[dict]
    checks: list[dict]
    anomalies: list[dict]


def _score_pct(bad: int, total: int) -> float:
    if total <= 0:
        return 100.0
    return round(max(0.0, (1.0 - bad / total) * 100.0), 2)


def run_data_quality_audit(db_path: Path, parquet_dir: Path | None = None) -> DQReport:
    """Run all 8 Data Quality dimensions in SQL and persist to `dq.*` DuckDB tables."""
    checks: list[dict] = []
    anomalies: list[dict] = []

    with duckdb_conn(db_path) as con:
        bronze_n = con.execute("SELECT COUNT(*) FROM bronze.raw_player_seasons").fetchone()[0]
        gold_n = con.execute("SELECT COUNT(*) FROM main.mart_player_seasons").fetchone()[0]
        files_n = con.execute("SELECT COUNT(*) FROM bronze.raw_ingestion_log").fetchone()[0]

        # 1. COMPLETENESS
        comp_stats = con.execute(
            """
            SELECT
                SUM(CASE WHEN COALESCE(dob, '') = '' THEN 1 ELSE 0 END) AS missing_dob,
                SUM(CASE WHEN COALESCE(position_id_raw, '') = '' THEN 1 ELSE 0 END) AS missing_pos_id,
                SUM(CASE WHEN height_cm_raw IS NULL OR height_cm_raw <= 0 THEN 1 ELSE 0 END) AS missing_height,
                SUM(CASE WHEN weight_kg_raw IS NULL OR weight_kg_raw <= 0 THEN 1 ELSE 0 END) AS missing_weight
            FROM bronze.raw_player_seasons
            """
        ).fetchone()
        gold_missing_pos = con.execute(
            "SELECT COUNT(*) FROM main.mart_player_seasons WHERE pos_group = 'Unclassified'"
        ).fetchone()[0]

        checks.extend([
            {
                "dimension": "Completeness",
                "check_name": "Bronze DOB fill rate",
                "layer": "Bronze",
                "failed_rows": int(comp_stats[0]),
                "total_rows": int(bronze_n),
                "score": _score_pct(comp_stats[0], bronze_n),
                "status": "WARN" if comp_stats[0] > 0 else "PASS",
                "detail": f"{comp_stats[0]:,} raw player-seasons missing DOB",
            },
            {
                "dimension": "Completeness",
                "check_name": "Bronze position_id fill rate",
                "layer": "Bronze",
                "failed_rows": int(comp_stats[1]),
                "total_rows": int(bronze_n),
                "score": _score_pct(comp_stats[1], bronze_n),
                "status": "WARN" if comp_stats[1] > 0 else "PASS",
                "detail": f"{comp_stats[1]:,} raw rows missing Opta position_id (fallback to regular_position/position_name)",
            },
            {
                "dimension": "Completeness",
                "check_name": "Gold classified position rate",
                "layer": "Gold",
                "failed_rows": int(gold_missing_pos),
                "total_rows": int(gold_n),
                "score": _score_pct(gold_missing_pos, gold_n),
                "status": "PASS" if gold_missing_pos == 0 else "WARN",
                "detail": f"{gold_missing_pos:,} Gold rows remained Unclassified after cross-season backfill",
            },
        ])

        # 2. VALIDITY
        neg_weight, out_pct_tackle, out_pct_ruck = con.execute(
            """
            SELECT
                SUM(CASE WHEN weight_kg_raw IS NOT NULL AND weight_kg_raw <= 0 THEN 1 ELSE 0 END),
                SUM(CASE WHEN
                    COALESCE(tackle_height_legs_percentage, 0) > 1.0
                    OR COALESCE(tackle_height_lower_torso_percentage, 0) > 1.0
                    OR COALESCE(tackle_height_upper_torso_percentage, 0) > 1.0
                    OR COALESCE(tackle_height_no_contact_percentage, 0) > 1.0
                THEN 1 ELSE 0 END),
                SUM(CASE WHEN COALESCE(att_ruck_arrival_effectiveness, 0) > 1.0
                    OR COALESCE(def_ruck_arrival_effectiveness, 0) > 1.0
                THEN 1 ELSE 0 END)
            FROM bronze.raw_player_seasons
            """
        ).fetchone()
        gold_bad_weight = con.execute(
            "SELECT COUNT(*) FROM main.mart_player_seasons WHERE weight_kg IS NOT NULL AND weight_kg <= 0"
        ).fetchone()[0]

        checks.extend([
            {
                "dimension": "Validity",
                "check_name": "Sentinel negative/zero player weights in Bronze",
                "layer": "Bronze",
                "failed_rows": int(neg_weight),
                "total_rows": int(bronze_n),
                "score": _score_pct(neg_weight, bronze_n),
                "status": "WARN" if neg_weight > 0 else "PASS",
                "detail": f"{neg_weight:,} raw rows have weight <= 0 (e.g. -1 sentinel); cleaned to NULL & backfilled in Silver",
            },
            {
                "dimension": "Validity",
                "check_name": "Out-of-range [0,1] tackle height & ruck percentages",
                "layer": "Bronze",
                "failed_rows": int(out_pct_tackle + out_pct_ruck),
                "total_rows": int(bronze_n),
                "score": _score_pct(out_pct_tackle + out_pct_ruck, bronze_n),
                "status": "WARN" if (out_pct_tackle + out_pct_ruck) > 0 else "PASS",
                "detail": f"{out_pct_tackle:,} rows with tackle_height_*_percentage > 1.0; {out_pct_ruck:,} rows with ruck effectiveness > 1.0",
            },
            {
                "dimension": "Validity",
                "check_name": "Gold weight > 0 guard",
                "layer": "Gold",
                "failed_rows": int(gold_bad_weight),
                "total_rows": int(gold_n),
                "score": _score_pct(gold_bad_weight, gold_n),
                "status": "PASS" if gold_bad_weight == 0 else "FAIL",
                "detail": f"{gold_bad_weight:,} Gold rows with non-positive weight",
            },
        ])

        # 3. CONSISTENCY
        mixed_team_files = con.execute(
            "SELECT COUNT(*) FROM bronze.raw_ingestion_log WHERE has_mixed_case_team_keys"
        ).fetchone()[0]
        legacy_offload_rows = con.execute(
            "SELECT SUM(CASE WHEN used_legacy_offload_key THEN 1 ELSE 0 END) FROM bronze.raw_player_seasons"
        ).fetchone()[0]
        team_alias_rows = con.execute(
            """
            SELECT COUNT(*) FROM bronze.raw_player_seasons
            WHERE team_name IN ('Brumbies', 'Force', 'Rebels', 'Reds', 'Waratahs', 'Bay Of Plenty', 'Manawatu')
            """
        ).fetchone()[0]

        checks.extend([
            {
                "dimension": "Consistency",
                "check_name": "Mixed-case teamstat schema drift (lineouts_Lost)",
                "layer": "Bronze",
                "failed_rows": int(mixed_team_files),
                "total_rows": int(files_n),
                "score": _score_pct(mixed_team_files, files_n),
                "status": "WARN" if mixed_team_files > 0 else "PASS",
                "detail": f"{mixed_team_files:,} feed files contain mixed-case `lineouts_Lost` key (harmonized in Silver)",
            },
            {
                "dimension": "Consistency",
                "check_name": "Key & team naming drift (offload/offloads + franchise aliases)",
                "layer": "Bronze",
                "failed_rows": int((legacy_offload_rows or 0) + team_alias_rows),
                "total_rows": int(bronze_n),
                "score": _score_pct((legacy_offload_rows or 0) + team_alias_rows, bronze_n),
                "status": "WARN" if ((legacy_offload_rows or 0) + team_alias_rows) > 0 else "PASS",
                "detail": f"{int(legacy_offload_rows or 0):,} legacy `offload` rows; {team_alias_rows:,} un-standardized team names",
            },
        ])

        # 4. UNIQUENESS
        bronze_multi_team = con.execute(
            """
            SELECT COALESCE(SUM(cnt - 1), 0) FROM (
                SELECT competition, season_year, player_id, COUNT(*) AS cnt
                FROM bronze.raw_player_seasons
                GROUP BY 1, 2, 3
                HAVING COUNT(*) > 1
            )
            """
        ).fetchone()[0]
        gold_dupes = con.execute(
            "SELECT COUNT(*) - COUNT(DISTINCT row_id) FROM main.mart_player_seasons"
        ).fetchone()[0]
        merged_ids = con.execute(
            """
            SELECT COUNT(*) FROM (
                SELECT canonical_player_id
                FROM main.int_player_identities
                GROUP BY 1
                HAVING COUNT(DISTINCT raw_player_id) > 1
            )
            """
        ).fetchone()[0]

        checks.extend([
            {
                "dimension": "Uniqueness",
                "check_name": "Gold row_id primary key uniqueness",
                "layer": "Gold",
                "failed_rows": int(gold_dupes),
                "total_rows": int(gold_n),
                "score": _score_pct(gold_dupes, gold_n),
                "status": "PASS" if gold_dupes == 0 else "FAIL",
                "detail": (
                    f"{gold_dupes:,} duplicate Gold row_ids; "
                    f"resolved {int(bronze_multi_team):,} multi-team rows & {int(merged_ids):,} split Opta IDs"
                ),
            },
        ])

        # 5. TIMELINESS / COVERAGE
        empty_stubs, quarantined = con.execute(
            """
            SELECT
                SUM(CASE WHEN status = 'Empty Stub' THEN 1 ELSE 0 END),
                SUM(CASE WHEN status LIKE 'Quarantined%' THEN 1 ELSE 0 END)
            FROM bronze.raw_ingestion_log
            """
        ).fetchone()
        checks.append({
            "dimension": "Timeliness",
            "check_name": "Season feed completeness (non-stub, non-quarantined)",
            "layer": "Bronze",
            "failed_rows": int((empty_stubs or 0) + (quarantined or 0)),
            "total_rows": int(files_n),
            "score": _score_pct((empty_stubs or 0) + (quarantined or 0), files_n),
            "status": "WARN" if ((empty_stubs or 0) + (quarantined or 0)) > 0 else "PASS",
            "detail": f"{int(empty_stubs or 0):,} empty stub files and {int(quarantined or 0):,} quarantined pre-2009 seasons isolated",
        })

        # 6. INTEGRITY
        orphan_teams = con.execute(
            """
            SELECT COUNT(*)
            FROM bronze.raw_player_seasons p
            LEFT JOIN bronze.raw_team_seasons t
              ON p.source_file = t.source_file AND p.player_team_id = t.team_id
            WHERE t.team_id IS NULL
            """
        ).fetchone()[0]
        bad_tackles = con.execute(
            """
            SELECT COUNT(*) FROM main.mart_player_seasons
            WHERE tackles > total_tackles AND total_tackles IS NOT NULL AND total_tackles > 0
            """
        ).fetchone()[0]
        checks.extend([
            {
                "dimension": "Integrity",
                "check_name": "Player-to-Team referential integrity",
                "layer": "Bronze",
                "failed_rows": int(orphan_teams),
                "total_rows": int(bronze_n),
                "score": _score_pct(orphan_teams, bronze_n),
                "status": "PASS" if orphan_teams == 0 else "WARN",
                "detail": f"{orphan_teams:,} player rows without a matching team_id in raw_team_seasons",
            },
            {
                "dimension": "Integrity",
                "check_name": "Tackles <= total_tackles invariant",
                "layer": "Gold",
                "failed_rows": int(bad_tackles),
                "total_rows": int(gold_n),
                "score": _score_pct(bad_tackles, gold_n),
                "status": "PASS" if bad_tackles == 0 else "WARN",
                "detail": f"{bad_tackles:,} Gold rows where tackles > total_tackles",
            },
        ])

        # 7. ACCURACY
        points_mismatch = con.execute(
            """
            SELECT COUNT(*) FROM main.mart_player_seasons
            WHERE ABS(
                COALESCE(points, 0) - (
                    COALESCE(tries, 0) * 5 + COALESCE(conversion_goals, 0) * 2 + COALESCE(penalty_goals, 0) * 3
                )
            ) > 3
            """
        ).fetchone()[0]
        checks.append({
            "dimension": "Accuracy",
            "check_name": "Points reconciliation (5*tries + 2*conv + 3*pen vs points)",
            "layer": "Gold",
            "failed_rows": int(points_mismatch),
            "total_rows": int(gold_n),
            "score": _score_pct(points_mismatch, gold_n),
            "status": "PASS" if points_mismatch == 0 else "WARN",
            "detail": f"{points_mismatch:,} rows differ by >3 pts (drop goals or Opta adjustments)",
        })

        # 8. RELIABILITY (Schema evolution + Era NULL discipline)
        fake_zero_tier3 = con.execute(
            """
            SELECT COUNT(*) FROM main.mart_player_seasons
            WHERE year < 2026 AND (tackle_height_legs IS NOT NULL OR ruck_arrivals_within_1st_3 IS NOT NULL)
            """
        ).fetchone()[0]
        fake_zero_tier2 = con.execute(
            """
            SELECT COUNT(*) FROM main.mart_player_seasons
            WHERE ((competition = 'Super Rugby' AND year < 2022) OR (competition = 'NPC' AND year < 2021))
              AND post_contact_metres IS NOT NULL
            """
        ).fetchone()[0]
        checks.append({
            "dimension": "Reliability",
            "check_name": "Era NULL discipline (unrecorded stats never stored as fake 0)",
            "layer": "Gold",
            "failed_rows": int(fake_zero_tier2 + fake_zero_tier3),
            "total_rows": int(gold_n),
            "score": _score_pct(fake_zero_tier2 + fake_zero_tier3, gold_n),
            "status": "PASS" if (fake_zero_tier2 + fake_zero_tier3) == 0 else "FAIL",
            "detail": f"{fake_zero_tier2 + fake_zero_tier3:,} historical rows leaking modern-era metrics",
        })

        # Sample real anomalies for the Streamlit Anomaly Explorer
        sample_queries = [
            (
                "Validity",
                "Weight = -1 sentinel",
                """
                SELECT source_file, competition, season_year, player_name, team_name,
                       CAST(weight_kg_raw AS VARCHAR) AS raw_value
                FROM bronze.raw_player_seasons
                WHERE weight_kg_raw IS NOT NULL AND weight_kg_raw <= 0
                LIMIT 25
                """,
            ),
            (
                "Validity",
                "Tackle-height % > 1.0",
                """
                SELECT source_file, competition, season_year, player_name, team_name,
                       CAST(tackle_height_upper_torso_percentage AS VARCHAR) AS raw_value
                FROM bronze.raw_player_seasons
                WHERE tackle_height_upper_torso_percentage > 1.0
                LIMIT 25
                """,
            ),
            (
                "Completeness",
                "Missing DOB",
                """
                SELECT source_file, competition, season_year, player_name, team_name,
                       '<empty>' AS raw_value
                FROM bronze.raw_player_seasons
                WHERE COALESCE(dob, '') = ''
                LIMIT 25
                """,
            ),
            (
                "Consistency",
                "Unstandardized team alias",
                """
                SELECT source_file, competition, season_year, player_name, team_name,
                       team_name AS raw_value
                FROM bronze.raw_player_seasons
                WHERE team_name IN ('Brumbies', 'Force', 'Rebels', 'Reds', 'Waratahs', 'Bay Of Plenty', 'Manawatu')
                LIMIT 25
                """,
            ),
        ]
        for dim, anomaly_type, sql in sample_queries:
            for sfile, comp, syr, pname, tname, rval in con.execute(sql).fetchall():
                anomalies.append({
                    "dimension": dim,
                    "anomaly_type": anomaly_type,
                    "source_file": sfile,
                    "competition": comp,
                    "season_year": int(syr),
                    "player_name": pname,
                    "team_name": tname,
                    "raw_value": rval,
                })

        checks_df = pd.DataFrame(checks)
        dim_df = (
            checks_df.groupby("dimension", as_index=False)
            .agg(
                checks_run=("check_name", "count"),
                failed_rows=("failed_rows", "sum"),
                score=("score", "mean"),
            )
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
