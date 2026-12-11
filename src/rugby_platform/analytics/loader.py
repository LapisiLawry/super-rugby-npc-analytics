"""DuckDB Gold mart loader (with fast path for materialized analytics marts) & directory."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from rugby_platform.pipeline.ingest import duckdb_conn


def load_warehouse_frames(db_path: Path) -> dict[str, pd.DataFrame]:
    """Load Gold marts, ingestion log, schema evolution, DQ tables, and optional materialized marts."""
    with duckdb_conn(db_path, read_only=True) as con:
        existing_tables = {
            r[0]
            for r in con.execute(
                "SELECT table_name FROM information_schema.tables WHERE table_schema = 'main'"
            ).fetchall()
        }
        df = con.execute(
            "SELECT * FROM main.mart_player_seasons ORDER BY competition, year, player_name"
        ).df()
        team_seasons = (
            con.execute("SELECT * FROM main.mart_team_seasons ORDER BY competition, year DESC, scoring_rank").df()
            if "mart_team_seasons" in existing_tables
            else pd.DataFrame()
        )
        careers = (
            con.execute("SELECT * FROM main.mart_player_careers ORDER BY career_minutes DESC").df()
            if "mart_player_careers" in existing_tables
            else pd.DataFrame()
        )
        mat_ratings = (
            con.execute("SELECT * FROM main.mart_player_ratings").df()
            if "mart_player_ratings" in existing_tables
            else pd.DataFrame()
        )
        mat_roles = (
            con.execute("SELECT * FROM main.mart_player_roles").df()
            if "mart_player_roles" in existing_tables
            else pd.DataFrame()
        )
        mat_translation = (
            con.execute("SELECT * FROM main.mart_npc_sr_translation").df()
            if "mart_npc_sr_translation" in existing_tables
            else pd.DataFrame()
        )
        jersey_history = (
            con.execute("SELECT * FROM main.player_jersey_history").df()
            if "player_jersey_history" in existing_tables
            else pd.DataFrame()
        )
        health = con.execute(
            """
            SELECT
                competition AS Competition,
                season_year AS Season,
                player_rows AS "Player rows",
                stat_fields_count AS "Stat fields",
                status AS Status,
                source_file AS "Source file"
            FROM bronze.raw_ingestion_log
            ORDER BY season_year, competition
            """
        ).df()
        evolution = con.execute(
            "SELECT * FROM bronze.schema_evolution_log ORDER BY batch_step"
        ).df()
        dq_dims = con.execute("SELECT * FROM dq.dimension_scores ORDER BY score ASC").df()
        dq_checks = con.execute("SELECT * FROM dq.check_results").df()
        dq_anomalies = con.execute("SELECT * FROM dq.anomaly_samples").df()

    return {
        "df": df,
        "team_seasons": team_seasons,
        "careers": careers,
        "mat_ratings": mat_ratings,
        "mat_roles": mat_roles,
        "mat_translation": mat_translation,
        "jersey_history": jersey_history,
        "health": health,
        "evolution": evolution,
        "dq_dims": dq_dims,
        "dq_checks": dq_checks,
        "dq_anomalies": dq_anomalies,
    }


def player_directory(df: pd.DataFrame) -> pd.DataFrame:
    """One searchable row per person, with every spelling and career span."""
    ordered = df.sort_values("year")
    grouped = ordered.groupby("player_id", sort=False)
    top_teams = (
        df.groupby(["player_id", "team_name"])["minutes_played_total"]
        .sum()
        .reset_index()
        .sort_values("minutes_played_total", ascending=False)
        .groupby("player_id")["team_name"]
        .apply(lambda s: ", ".join(s.head(2)))
    )
    out = pd.DataFrame({
        "player_name": grouped["player_name"].last(),
        "aka": grouped["all_names"].last(),
        "first": grouped["year"].min(),
        "last": grouped["year"].max(),
        "minutes": grouped["minutes_played_total"].sum(),
    })
    out["teams"] = top_teams
    span = np.where(
        out["first"] == out["last"],
        out["first"].astype(str),
        out["first"].astype(str) + "–" + out["last"].astype(str),
    )
    alias = np.where(out["aka"].fillna("") != "", " (aka " + out["aka"].fillna("") + ")", "")
    out["label"] = out["player_name"] + alias + " · " + out["teams"] + " · " + span
    return out.reset_index().sort_values("player_name").reset_index(drop=True)
