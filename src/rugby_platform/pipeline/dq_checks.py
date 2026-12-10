"""SQL check implementations for the 8 Data Quality dimensions and anomaly sampling."""

from __future__ import annotations

import duckdb


def score_pct(bad: int, total: int) -> float:
    if total <= 0:
        return 100.0
    return round(max(0.0, (1.0 - bad / total) * 100.0), 2)


def _check(dimension: str, name: str, layer: str, failed: int, total: int, status: str, detail: str) -> dict:
    return {
        "dimension": dimension,
        "check_name": name,
        "layer": layer,
        "failed_rows": int(failed),
        "total_rows": int(total),
        "score": score_pct(failed, total),
        "status": status,
        "detail": detail,
    }


def evaluate_all_checks(con: duckdb.DuckDBPyConnection) -> list[dict]:
    """Run all 16 SQL checks across the 8 Data Quality dimensions."""
    bronze_n = con.execute("SELECT COUNT(*) FROM bronze.raw_player_seasons").fetchone()[0]
    gold_n = con.execute("SELECT COUNT(*) FROM main.mart_player_seasons").fetchone()[0]
    files_n = con.execute("SELECT COUNT(*) FROM bronze.raw_ingestion_log").fetchone()[0]

    checks: list[dict] = []

    # 1. Completeness
    missing_dob, missing_pos_id = con.execute(
        """
        SELECT
            SUM(CASE WHEN COALESCE(dob, '') = '' THEN 1 ELSE 0 END),
            SUM(CASE WHEN COALESCE(position_id_raw, '') = '' THEN 1 ELSE 0 END)
        FROM bronze.raw_player_seasons
        """
    ).fetchone()
    gold_missing_pos = con.execute(
        "SELECT COUNT(*) FROM main.mart_player_seasons WHERE pos_group = 'Unclassified'"
    ).fetchone()[0]
    checks.extend([
        _check("Completeness", "Bronze DOB fill rate", "Bronze", missing_dob, bronze_n,
               "WARN" if missing_dob > 0 else "PASS", f"{missing_dob:,} raw player-seasons missing DOB"),
        _check("Completeness", "Bronze position_id fill rate", "Bronze", missing_pos_id, bronze_n,
               "WARN" if missing_pos_id > 0 else "PASS",
               f"{missing_pos_id:,} raw rows missing Opta position_id (fallback to regular_position/position_name)"),
        _check("Completeness", "Gold classified position rate", "Gold", gold_missing_pos, gold_n,
               "PASS" if gold_missing_pos == 0 else "WARN",
               f"{gold_missing_pos:,} Gold rows remained Unclassified after cross-season backfill"),
    ])

    # 2. Validity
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
    gold_zero_mins = con.execute(
        "SELECT COUNT(*) FROM main.mart_player_seasons WHERE minutes_played_total <= 0"
    ).fetchone()[0]
    checks.extend([
        _check("Validity", "Sentinel negative/zero player weights in Bronze", "Bronze", neg_weight, bronze_n,
               "WARN" if neg_weight > 0 else "PASS",
               f"{neg_weight:,} raw rows have weight <= 0 (e.g. -1 sentinel); cleaned to NULL & backfilled in Silver"),
        _check("Validity", "Out-of-range [0,1] tackle height & ruck percentages", "Bronze",
               out_pct_tackle + out_pct_ruck, bronze_n,
               "WARN" if (out_pct_tackle + out_pct_ruck) > 0 else "PASS",
               f"{out_pct_tackle:,} rows with tackle_height_*_percentage > 1.0; {out_pct_ruck:,} rows with ruck effectiveness > 1.0"),
        _check("Validity", "Gold weight > 0 & minutes > 0 guards", "Gold", gold_bad_weight + gold_zero_mins, gold_n,
               "PASS" if (gold_bad_weight + gold_zero_mins) == 0 else "FAIL",
               f"{gold_bad_weight:,} Gold rows with weight <= 0; {gold_zero_mins:,} Gold rows with 0 minutes"),
    ])

    # 3. Consistency
    mixed_team_files = con.execute(
        "SELECT COUNT(*) FROM bronze.raw_ingestion_log WHERE has_mixed_case_team_keys"
    ).fetchone()[0]
    legacy_offload_rows = con.execute(
        "SELECT SUM(CASE WHEN used_legacy_offload_key THEN 1 ELSE 0 END) FROM bronze.raw_player_seasons"
    ).fetchone()[0] or 0
    team_alias_rows = con.execute(
        """
        SELECT COUNT(*) FROM bronze.raw_player_seasons
        WHERE team_name IN ('Brumbies', 'Force', 'Rebels', 'Reds', 'Waratahs', 'Bay Of Plenty', 'Manawatu')
        """
    ).fetchone()[0]
    stg_bio_players = con.execute(
        "SELECT COUNT(DISTINCT raw_player_id) FROM main.stg_player_seasons WHERE height_cm IS NOT NULL"
    ).fetchone()[0]
    stg_bio_drift = con.execute(
        """
        SELECT COUNT(*) FROM (
            SELECT raw_player_id FROM main.stg_player_seasons
            GROUP BY raw_player_id HAVING MAX(height_cm) - MIN(height_cm) >= 5
        )
        """
    ).fetchone()[0]
    gold_bio_players = con.execute(
        "SELECT COUNT(DISTINCT player_id) FROM main.mart_player_seasons WHERE height_cm IS NOT NULL"
    ).fetchone()[0]
    gold_bio_drift = con.execute(
        """
        SELECT COUNT(*) FROM (
            SELECT player_id FROM main.mart_player_seasons
            GROUP BY player_id HAVING MAX(height_cm) - MIN(height_cm) >= 5
        )
        """
    ).fetchone()[0]
    checks.extend([
        _check("Consistency", "Mixed-case teamstat schema drift (lineouts_Lost)", "Bronze", mixed_team_files, files_n,
               "WARN" if mixed_team_files > 0 else "PASS",
               f"{mixed_team_files:,} feed files contain mixed-case `lineouts_Lost` key (harmonized in Silver)"),
        _check("Consistency", "Key & team naming drift (offload/offloads + franchise aliases)", "Bronze",
               legacy_offload_rows + team_alias_rows, bronze_n,
               "WARN" if (legacy_offload_rows + team_alias_rows) > 0 else "PASS",
               f"{int(legacy_offload_rows):,} legacy `offload` rows; {team_alias_rows:,} un-standardized team names"),
        _check("Consistency", "Cross-season biometric drift (>=5cm height jump)", "Bronze",
               stg_bio_drift, stg_bio_players,
               "WARN" if stg_bio_drift > 0 else "PASS",
               f"{stg_bio_drift:,} players have >=5cm raw Opta height jumps across feeds (reconciled in Silver)"),
        _check("Consistency", "Gold height consistency guard (0 players >=5cm drift)", "Gold",
               gold_bio_drift, gold_bio_players,
               "PASS" if gold_bio_drift == 0 else "FAIL",
               f"{gold_bio_drift:,} Gold players with >=5cm height drift after career consensus"),
    ])

    # 4. Uniqueness
    bronze_multi_team = con.execute(
        """
        SELECT COALESCE(SUM(cnt - 1), 0) FROM (
            SELECT competition, season_year, player_id, COUNT(*) AS cnt
            FROM bronze.raw_player_seasons GROUP BY 1, 2, 3 HAVING COUNT(*) > 1
        )
        """
    ).fetchone()[0]
    gold_dupes = con.execute(
        "SELECT COUNT(*) - COUNT(DISTINCT row_id) FROM main.mart_player_seasons"
    ).fetchone()[0]
    merged_ids = con.execute(
        """
        SELECT COUNT(*) FROM (
            SELECT canonical_player_id FROM main.int_player_identities
            GROUP BY 1 HAVING COUNT(DISTINCT raw_player_id) > 1
        )
        """
    ).fetchone()[0]
    checks.append(
        _check("Uniqueness", "Gold row_id primary key uniqueness", "Gold", gold_dupes, gold_n,
               "PASS" if gold_dupes == 0 else "FAIL",
               f"{gold_dupes:,} duplicate Gold row_ids; resolved {int(bronze_multi_team):,} multi-team rows & {int(merged_ids):,} split Opta IDs")
    )

    # 5. Timeliness
    empty_stubs, quarantined = con.execute(
        """
        SELECT
            SUM(CASE WHEN status = 'Empty Stub' THEN 1 ELSE 0 END),
            SUM(CASE WHEN status LIKE 'Quarantined%' THEN 1 ELSE 0 END)
        FROM bronze.raw_ingestion_log
        """
    ).fetchone()
    stubs_q = int(empty_stubs or 0) + int(quarantined or 0)
    checks.append(
        _check("Timeliness", "Season feed completeness (non-stub, non-quarantined)", "Bronze", stubs_q, files_n,
               "WARN" if stubs_q > 0 else "PASS",
               f"{int(empty_stubs or 0):,} empty stub files and {int(quarantined or 0):,} quarantined pre-2009 seasons isolated")
    )

    # 6. Integrity
    orphan_teams = con.execute(
        """
        SELECT COUNT(*) FROM bronze.raw_player_seasons p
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
        _check("Integrity", "Player-to-Team referential integrity", "Bronze", orphan_teams, bronze_n,
               "PASS" if orphan_teams == 0 else "WARN",
               f"{orphan_teams:,} player rows without a matching team_id in raw_team_seasons"),
        _check("Integrity", "Tackles <= total_tackles invariant", "Gold", bad_tackles, gold_n,
               "PASS" if bad_tackles == 0 else "WARN",
               f"{bad_tackles:,} Gold rows where tackles > total_tackles"),
    ])

    # 7. Accuracy
    points_mismatch = con.execute(
        """
        SELECT COUNT(*) FROM main.mart_player_seasons
        WHERE ABS(COALESCE(points, 0) - (COALESCE(tries, 0) * 5 + COALESCE(conversion_goals, 0) * 2 + COALESCE(penalty_goals, 0) * 3)) > 3
        """
    ).fetchone()[0]
    checks.append(
        _check("Accuracy", "Points reconciliation (5*tries + 2*conv + 3*pen vs points)", "Gold", points_mismatch, gold_n,
               "PASS" if points_mismatch == 0 else "WARN",
               f"{points_mismatch:,} rows differ by >3 pts (drop goals or Opta adjustments)")
    )

    # 8. Reliability
    leaked_t3 = con.execute(
        "SELECT COUNT(*) FROM main.mart_player_seasons WHERE year < 2026 AND (tackle_height_legs IS NOT NULL OR ruck_arrivals_within_1st_3 IS NOT NULL)"
    ).fetchone()[0]
    leaked_t2 = con.execute(
        """
        SELECT COUNT(*) FROM main.mart_player_seasons
        WHERE ((competition = 'Super Rugby' AND year < 2022) OR (competition = 'NPC' AND year < 2021))
          AND post_contact_metres IS NOT NULL
        """
    ).fetchone()[0]
    checks.append(
        _check("Reliability", "Era NULL discipline (unrecorded stats never stored as fake 0)", "Gold",
               leaked_t2 + leaked_t3, gold_n,
               "PASS" if (leaked_t2 + leaked_t3) == 0 else "FAIL",
               f"{leaked_t2 + leaked_t3:,} historical rows leaking modern-era metrics")
    )
    return checks


def collect_anomaly_samples(con: duckdb.DuckDBPyConnection) -> list[dict]:
    """Capture representative Bronze anomaly rows for the interactive Anomaly Explorer."""
    queries = [
        ("Validity", "Weight = -1 sentinel",
         "SELECT source_file, competition, season_year, player_name, team_name, CAST(weight_kg_raw AS VARCHAR) "
         "FROM bronze.raw_player_seasons WHERE weight_kg_raw IS NOT NULL AND weight_kg_raw <= 0 LIMIT 25"),
        ("Validity", "Tackle-height % > 1.0",
         "SELECT source_file, competition, season_year, player_name, team_name, CAST(tackle_height_upper_torso_percentage AS VARCHAR) "
         "FROM bronze.raw_player_seasons WHERE tackle_height_upper_torso_percentage > 1.0 LIMIT 25"),
        ("Completeness", "Missing DOB",
         "SELECT source_file, competition, season_year, player_name, team_name, '<empty>' "
         "FROM bronze.raw_player_seasons WHERE COALESCE(dob, '') = '' LIMIT 25"),
        ("Consistency", "Unstandardized team alias",
         "SELECT source_file, competition, season_year, player_name, team_name, team_name "
         "FROM bronze.raw_player_seasons WHERE team_name IN ('Brumbies', 'Force', 'Rebels', 'Reds', 'Waratahs', 'Bay Of Plenty', 'Manawatu') LIMIT 25"),
    ]
    anomalies: list[dict] = []
    for dim, anomaly_type, sql in queries:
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
    return anomalies
