"""Bronze ingestion and chronological incremental season replay into DuckDB + Parquet."""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

import duckdb
import pandas as pd

from rugby_platform.pipeline.opta_parser import parse_single_opta_file, pick_opta_files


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
        log, p_rows, t_rows = parse_single_opta_file(comp_id, file_year, fpath)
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
        con.execute("CREATE SCHEMA IF NOT EXISTS bronze;")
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
