"""Bronze ingestion and chronological incremental season replay into DuckDB + Parquet."""

from __future__ import annotations

import glob
import json
import os
import re
from collections import Counter
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

import duckdb
import pandas as pd

from rugby_platform.config import ALL_TRACKED_STATS, EXTRA_RAW_STATS

RAW_STAT_FIELDS = sorted(set(ALL_TRACKED_STATS + EXTRA_RAW_STATS) - {"true_tackle_pct", "lineout_catches"})

PCT_RANGE_FIELDS = [
    "att_ruck_arrival_effectiveness",
    "def_ruck_arrival_effectiveness",
    "tackle_height_legs_percentage",
    "tackle_height_lower_torso_percentage",
    "tackle_height_upper_torso_percentage",
    "tackle_height_no_contact_percentage",
]


@dataclass
class IngestSummary:
    files_discovered: int
    files_loaded: int
    empty_stubs: int
    quarantined: int
    player_rows: int
    team_rows: int
    seasons_simulated: int


@contextmanager
def duckdb_conn(db_path: Path, read_only: bool = False) -> Iterator[duckdb.DuckDBPyConnection]:
    """Open and cleanly close a DuckDB connection."""
    db_path = Path(db_path)
    if not read_only:
        db_path.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(db_path), read_only=read_only)
    try:
        yield con
    finally:
        con.close()


def pick_opta_files(raw_dir: Path) -> dict[tuple[str, int], Path]:
    """Pick the largest file per (competition_id, file_year) so duplicates cannot double counts."""
    best: dict[tuple[str, int], tuple[int, Path]] = {}
    for fpath_str in glob.glob(str(Path(raw_dir) / "*opta_20[58]_*.txt")):
        fpath = Path(fpath_str)
        m = re.search(r"opta_(205|208)_(\d{4})(?: ?\(\d+\))?\.txt$", fpath.name)
        if not m:
            continue
        key = (m.group(1), int(m.group(2)))
        size = os.path.getsize(fpath)
        if key not in best or size > best[key][0]:
            best[key] = (size, fpath)
    return {k: v[1] for k, v in sorted(best.items())}


def read_opta_payload(fpath: Path) -> dict | None:
    """Parse an Opta JSONP file (`ru4_205_2026({...})`) into a Python dict."""
    try:
        text = Path(fpath).read_text(encoding="utf-8", errors="ignore").strip()
        start, end = text.find("("), text.rfind(")")
        if start == -1 or end == -1 or end <= start:
            return None
        payload = json.loads(text[start + 1 : end])
    except Exception:
        return None
    if not isinstance(payload, dict) or "seasonstats" not in payload:
        return None
    return payload


def _num_or_none(value: object) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _num_or_zero(value: object) -> float:
    val = _num_or_none(value)
    return 0.0 if val is None else val


def _parse_single_file(comp_id: str, file_year: int, fpath: Path) -> tuple[dict, list[dict], list[dict]]:
    """Parse one Opta file into ingestion log metadata, raw player rows, and raw team rows."""
    actual_year = file_year - 1 if comp_id == "208" else file_year
    comp_name = "Super Rugby" if comp_id == "205" else "NPC"
    file_bytes = int(os.path.getsize(fpath))
    payload = read_opta_payload(fpath)

    if payload is None:
        log = {
            "source_file": fpath.name,
            "comp_id": comp_id,
            "competition": comp_name,
            "file_year": file_year,
            "season_year": actual_year,
            "file_bytes": file_bytes,
            "player_rows": 0,
            "team_rows": 0,
            "stat_fields_count": 0,
            "has_mixed_case_team_keys": False,
            "status": "Empty Stub",
            "ingested_at": datetime.now(timezone.utc).isoformat(),
        }
        return log, [], []

    ss = payload["seasonstats"]
    teams_raw = ss.get("teams", {}).get("team", [])
    teams_list = [teams_raw] if isinstance(teams_raw, dict) else (teams_raw or [])
    if not teams_list:
        log = {
            "source_file": fpath.name,
            "comp_id": comp_id,
            "competition": comp_name,
            "file_year": file_year,
            "season_year": actual_year,
            "file_bytes": file_bytes,
            "player_rows": 0,
            "team_rows": 0,
            "stat_fields_count": 0,
            "has_mixed_case_team_keys": False,
            "status": "Empty Stub",
            "ingested_at": datetime.now(timezone.utc).isoformat(),
        }
        return log, [], []

    cat_player = ss.get("categories", {}).get("playerstats", {}).get("@attributes", {})
    cat_team = ss.get("categories", {}).get("teamstats", {}).get("@attributes", {})
    has_mixed_case = any(any(c.isupper() for c in k) for k in cat_team)

    player_rows: list[dict] = []
    team_rows: list[dict] = []
    present: Counter[str] = Counter()

    for team_obj in teams_list:
        t_attr = team_obj.get("@attributes", {})
        t_stats = team_obj.get("teamstats", {}).get("@attributes", {})
        team_id = str(t_attr.get("team_id") or "")
        team_name = str(t_attr.get("team_name") or "Unknown Team")
        has_mixed_case = has_mixed_case or any(any(c.isupper() for c in k) for k in t_stats)

        team_rows.append({
            "source_file": fpath.name,
            "comp_id": comp_id,
            "competition": comp_name,
            "file_year": file_year,
            "season_year": actual_year,
            "team_id": team_id,
            "team_name": team_name,
            "total_games": _num_or_none(t_stats.get("total_games")),
            "carries": _num_or_none(t_stats.get("carries")),
            "metres": _num_or_none(t_stats.get("metres")),
            "tackles": _num_or_none(t_stats.get("tackles")),
            "missed_tackles": _num_or_none(t_stats.get("missed_tackles")),
            "rucks_won": _num_or_none(t_stats.get("rucks_won")),
            "rucks_lost": _num_or_none(t_stats.get("rucks_lost")),
            "lineouts_won": _num_or_none(t_stats.get("lineouts_won")),
            "lineouts_lost_raw": _num_or_none(t_stats.get("lineouts_Lost", t_stats.get("lineouts_lost"))),
            "has_mixed_case_lineouts_lost": "lineouts_Lost" in t_stats,
            "scrums_won": _num_or_none(t_stats.get("scrums_won")),
            "scrums_lost": _num_or_none(t_stats.get("scrums_lost")),
            "tries": _num_or_none(t_stats.get("tries")),
            "points": _num_or_none(t_stats.get("points")),
        })

        players_raw = team_obj.get("players", {}).get("player", [])
        players_list = [players_raw] if isinstance(players_raw, dict) else (players_raw or [])
        for p_obj in players_list:
            a = p_obj.get("@attributes", {})
            s = p_obj.get("playerstats", {}).get("@attributes", {})
            if not s:
                continue
            first = str(a.get("player_first_name") or "")
            last = str(a.get("player_last_name") or "")
            known = str(a.get("player_known_name") or f"{first} {last}".strip())
            reg_pos = str(a.get("regular_position") or "")
            pos_name = str(a.get("position_name") or "")
            pos_id = str(a.get("position_id") or "")

            row: dict[str, object] = {
                "source_file": fpath.name,
                "comp_id": comp_id,
                "competition": comp_name,
                "file_year": file_year,
                "season_year": actual_year,
                "player_id": str(a.get("player_id") or s.get("player_id") or ""),
                "player_team_id": str(s.get("player_team_id") or team_id),
                "player_name": known,
                "team_name": team_name,
                "dob": str(a.get("dob") or ""),
                "height_cm_raw": _num_or_none(a.get("height")),
                "weight_kg_raw": _num_or_none(a.get("weight")),
                "position_id_raw": pos_id,
                "regular_position": reg_pos,
                "position_name": pos_name,
                "total_games": _num_or_zero(s.get("total_games")),
                "minutes_played_total": _num_or_zero(s.get("minutes_played_total")),
                "offloads": _num_or_zero(s.get("offloads", s.get("offload"))),
                "used_legacy_offload_key": ("offload" in s and "offloads" not in s),
            }
            for stat in RAW_STAT_FIELDS:
                if stat == "offloads":
                    continue
                row[stat] = _num_or_zero(s.get(stat))

            for pct_col in PCT_RANGE_FIELDS:
                if pct_col not in row:
                    row[pct_col] = _num_or_none(s.get(pct_col))

            present.update(k for k in s if k in RAW_STAT_FIELDS)
            if "offload" in s or "offloads" in s:
                present["offloads"] += 1
            player_rows.append(row)

    has_lineout_takes = present["lineout_takes"] > 0
    for row in player_rows:
        for stat in RAW_STAT_FIELDS:
            if present[stat] == 0:
                row[stat] = None
        row["has_lineout_takes"] = has_lineout_takes

    if not player_rows:
        status = "Empty Stub"
    elif comp_id == "205" and actual_year < 2009:
        status = "Quarantined (broken minutes/carries <2009)"
    else:
        status = "Loaded"

    log = {
        "source_file": fpath.name,
        "comp_id": comp_id,
        "competition": comp_name,
        "file_year": file_year,
        "season_year": actual_year,
        "file_bytes": file_bytes,
        "player_rows": len(player_rows),
        "team_rows": len(team_rows),
        "stat_fields_count": len(cat_player) if cat_player else len(present),
        "has_mixed_case_team_keys": has_mixed_case,
        "status": status,
        "ingested_at": datetime.now(timezone.utc).isoformat(),
    }
    return log, player_rows, team_rows


def _ensure_raw_schema(con: duckdb.DuckDBPyConnection) -> None:
    con.execute("CREATE SCHEMA IF NOT EXISTS bronze;")


def ingest_to_bronze(
    raw_dir: Path,
    db_path: Path,
    parquet_dir: Path | None = None,
    simulate_incremental: bool = False,
) -> IngestSummary:
    """Ingest Opta files into DuckDB Bronze tables and export Parquet snapshots."""
    files = pick_opta_files(raw_dir)
    if not files:
        raise FileNotFoundError(f"No opta_20[58]_*.txt files found in {raw_dir}")

    # Chronological order by (actual season year, competition) for realistic replay simulation
    ordered = sorted(
        files.items(),
        key=lambda item: (item[0][1] - 1 if item[0][0] == "208" else item[0][1], item[0][0]),
    )

    logs: list[dict] = []
    all_players: list[dict] = []
    all_teams: list[dict] = []
    evolution_rows: list[dict] = []

    cum_players = 0
    for batch_idx, ((comp_id, file_year), fpath) in enumerate(ordered, start=1):
        log, p_rows, t_rows = _parse_single_file(comp_id, file_year, fpath)
        logs.append(log)
        all_players.extend(p_rows)
        all_teams.extend(t_rows)
        cum_players += len(p_rows)
        if simulate_incremental:
            evolution_rows.append({
                "batch_step": batch_idx,
                "source_file": log["source_file"],
                "competition": log["competition"],
                "season_year": log["season_year"],
                "status": log["status"],
                "stat_fields_count": log["stat_fields_count"],
                "rows_added": len(p_rows),
                "cumulative_player_rows": cum_players,
                "simulated_at": datetime.now(timezone.utc).isoformat(),
            })

    log_df = pd.DataFrame(logs)
    players_df = pd.DataFrame(all_players)
    teams_df = pd.DataFrame(all_teams)
    evo_df = pd.DataFrame(
        evolution_rows
        if evolution_rows
        else [
            {
                "batch_step": i + 1,
                "source_file": r["source_file"],
                "competition": r["competition"],
                "season_year": r["season_year"],
                "status": r["status"],
                "stat_fields_count": r["stat_fields_count"],
                "rows_added": r["player_rows"],
                "cumulative_player_rows": int(log_df.loc[:i, "player_rows"].sum()),
                "simulated_at": r["ingested_at"],
            }
            for i, r in log_df.iterrows()
        ]
    )

    with duckdb_conn(db_path) as con:
        _ensure_raw_schema(con)
        con.register("log_df", log_df)
        con.register("players_df", players_df)
        con.register("teams_df", teams_df)
        con.register("evo_df", evo_df)
        con.execute("CREATE OR REPLACE TABLE bronze.raw_ingestion_log AS SELECT * FROM log_df;")
        con.execute("CREATE OR REPLACE TABLE bronze.raw_player_seasons AS SELECT * FROM players_df;")
        con.execute("CREATE OR REPLACE TABLE bronze.raw_team_seasons AS SELECT * FROM teams_df;")
        con.execute("CREATE OR REPLACE TABLE bronze.schema_evolution_log AS SELECT * FROM evo_df;")

    if parquet_dir is not None:
        bronze_pq = Path(parquet_dir) / "bronze"
        bronze_pq.mkdir(parents=True, exist_ok=True)
        log_df.to_parquet(bronze_pq / "raw_ingestion_log.parquet", index=False)
        players_df.to_parquet(bronze_pq / "raw_player_seasons.parquet", index=False)
        teams_df.to_parquet(bronze_pq / "raw_team_seasons.parquet", index=False)
        evo_df.to_parquet(bronze_pq / "schema_evolution_log.parquet", index=False)

    return IngestSummary(
        files_discovered=len(files),
        files_loaded=int((log_df["status"] == "Loaded").sum()),
        empty_stubs=int((log_df["status"] == "Empty Stub").sum()),
        quarantined=int(log_df["status"].str.startswith("Quarantined").sum()),
        player_rows=len(players_df),
        team_rows=len(teams_df),
        seasons_simulated=len(evo_df),
    )
