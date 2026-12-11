"""Match-day jersey history ingestion, Bronze Opta position_id sync, and ground-truth XV filtering."""

from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

from rugby_platform.pipeline.ingest import duckdb_conn

SPECIALIST_BENCH_SHIRT: dict[int, int] = {1: 17, 2: 16, 3: 18, 9: 21}


def canonical_name_key(name: str) -> str:
    """Normalize a player name to ASCII lowercase alphanumerics for cross-source joins."""
    return re.sub(r"[^a-z0-9]", "", str(name or "").lower())


def _ensure_jersey_table(con: object) -> None:
    con.execute(
        """
        CREATE TABLE IF NOT EXISTS main.player_jersey_history (
            competition VARCHAR, year INTEGER, team_name VARCHAR, player_name VARCHAR,
            name_key VARCHAR, player_id VARCHAR, row_id VARCHAR,
            shirt_number INTEGER, games_at_position INTEGER, minutes_at_position INTEGER,
            source VARCHAR DEFAULT 'match_lineups'
        )
        """
    )
    cols = {r[1] for r in con.execute("PRAGMA table_info('main.player_jersey_history')").fetchall()}
    if "source" not in cols:
        con.execute("ALTER TABLE main.player_jersey_history ADD COLUMN source VARCHAR DEFAULT 'match_lineups'")
        con.execute("UPDATE main.player_jersey_history SET source = 'match_lineups' WHERE source IS NULL")


def _insert_jersey_rows(con: object, df_in: pd.DataFrame) -> None:
    cols = [
        "competition", "year", "team_name", "player_name", "name_key",
        "player_id", "row_id", "shirt_number", "games_at_position", "minutes_at_position", "source",
    ]
    con.register("_jh_stage", df_in[cols])
    con.execute("INSERT INTO main.player_jersey_history SELECT * FROM _jh_stage")
    con.unregister("_jh_stage")


def load_jersey_history_csv(
    csv_path: Path, db_path: Path, competition: str = "Super Rugby", year: int = 2026
) -> dict[str, int | str]:
    """Load scraped match-day shirt numbers (1-23) into DuckDB `main.player_jersey_history`."""
    raw = pd.read_csv(csv_path)
    df_in = pd.DataFrame({
        "competition": competition,
        "year": int(year),
        "team_name": raw["team"].astype(str).str.strip(),
        "player_name": raw["player"].astype(str).str.strip(),
        "name_key": raw["player"].map(canonical_name_key),
        "shirt_number": raw["shirt_number"].astype(int),
        "games_at_position": raw["games_at_position"].astype(int),
        "minutes_at_position": raw["minutes_at_position"].fillna(0).astype(int),
        "source": "match_lineups",
    })

    with duckdb_conn(db_path, read_only=False) as con:
        _ensure_jersey_table(con)
        seasons = con.execute(
            "SELECT row_id, player_id, player_name, team_name "
            "FROM main.mart_player_seasons WHERE competition = ? AND year = ?",
            [competition, int(year)],
        ).df()

        by_team_name: dict[tuple[str, str], tuple[str, str]] = {}
        by_name: dict[str, tuple[str, str]] = {}
        for _, r in seasons.iterrows():
            nk = canonical_name_key(r["player_name"])
            val = (str(r["row_id"]), str(r["player_id"]))
            by_team_name[(str(r["team_name"]).strip().lower(), nk)] = val
            by_name.setdefault(nk, val)

        rids, pids = [], []
        for _, r in df_in.iterrows():
            hit = by_team_name.get((r["team_name"].lower(), r["name_key"])) or by_name.get(r["name_key"])
            rids.append(hit[0] if hit else None)
            pids.append(hit[1] if hit else None)
        df_in["row_id"] = rids
        df_in["player_id"] = pids

        con.execute("DELETE FROM main.player_jersey_history WHERE competition = ? AND year = ?", [competition, int(year)])
        _insert_jersey_rows(con, df_in)

    matched = int(df_in.dropna(subset=["row_id"])["name_key"].nunique())
    unmatched = int(df_in[df_in["row_id"].isna()]["name_key"].nunique())
    return {
        "competition": competition,
        "year": int(year),
        "rows_loaded": int(len(df_in)),
        "players_matched": matched,
        "players_unmatched": unmatched,
    }


def load_opta_position_ids_from_bronze(db_path: Path) -> dict[str, int]:
    """Backfill historical shirt numbers (`position_id_raw` 1-23) without overwriting match lineups."""
    with duckdb_conn(db_path, read_only=False) as con:
        _ensure_jersey_table(con)
        lineup_slices = set(
            con.execute(
                "SELECT DISTINCT competition, year FROM main.player_jersey_history WHERE source = 'match_lineups'"
            ).fetchall()
        )
        bronze = con.execute(
            """
            SELECT competition, season_year AS year, player_id, player_name, team_name,
                   TRY_CAST(position_id_raw AS INT) AS shirt_number,
                   COALESCE(minutes_played_total, 0) AS mins
            FROM bronze.raw_player_seasons
            WHERE TRY_CAST(position_id_raw AS INT) BETWEEN 1 AND 23
            ORDER BY mins DESC
            """
        ).df()
        gold = con.execute("SELECT row_id, player_id, competition, year, player_name, team_name FROM main.mart_player_seasons").df()

        by_pid: dict[tuple[str, int, str], list[tuple[str, str, str]]] = {}
        by_nk: dict[tuple[str, int, str], list[tuple[str, str, str]]] = {}
        for _, g in gold.iterrows():
            nk = canonical_name_key(g["player_name"])
            item = (str(g["row_id"]), str(g["player_id"]), str(g["team_name"]).lower())
            by_pid.setdefault((str(g["competition"]), int(g["year"]), str(g["player_id"])), []).append(item)
            by_nk.setdefault((str(g["competition"]), int(g["year"]), nk), []).append(item)

        best_by_rid: dict[str, tuple[float, dict]] = {}
        skipped_slices = set()
        for _, b in bronze.iterrows():
            key_sy = (str(b["competition"]), int(b["year"]))
            if key_sy in lineup_slices:
                skipped_slices.add(key_sy)
                continue
            nk = canonical_name_key(b["player_name"])
            cands = by_pid.get((*key_sy, str(b["player_id"])), []) or by_nk.get((*key_sy, nk), [])
            if not cands:
                continue
            bt = str(b["team_name"]).strip().lower()
            chosen = next((c for c in cands if bt and bt in c[2]), cands[0])
            rid, pid, _ = chosen
            mins = float(b["mins"])
            if rid in best_by_rid and best_by_rid[rid][0] >= mins:
                continue
            best_by_rid[rid] = (
                mins,
                {
                    "competition": key_sy[0],
                    "year": key_sy[1],
                    "team_name": str(b["team_name"]).strip(),
                    "player_name": str(b["player_name"]).strip(),
                    "name_key": nk,
                    "player_id": pid,
                    "row_id": rid,
                    "shirt_number": int(b["shirt_number"]),
                    "games_at_position": 1,
                    "minutes_at_position": 0,
                    "source": "opta_ru4",
                },
            )

        con.execute("DELETE FROM main.player_jersey_history WHERE source = 'opta_ru4'")
        out_rows = [v[1] for v in best_by_rid.values()]
        if out_rows:
            _insert_jersey_rows(con, pd.DataFrame(out_rows))

    seasons_covered = len({(r["competition"], r["year"]) for r in out_rows})
    return {
        "rows_loaded": len(out_rows),
        "seasons_covered": seasons_covered,
        "skipped_match_lineup_seasons": len(skipped_slices),
    }


def player_jersey_summary(jersey_df: pd.DataFrame | None, row_id: str) -> str:
    """Format a player's actual match-day jersey starts or historical Opta shirt number."""
    if jersey_df is None or jersey_df.empty or not row_id:
        return ""
    sub = jersey_df[jersey_df["row_id"] == row_id]
    if sub.empty:
        return ""
    if "source" in sub.columns and (sub["source"].fillna("") == "opta_ru4").all():
        shirt = int(sub.iloc[0]["shirt_number"])
        return f"Opta Jersey: #{shirt}" if 1 <= shirt <= 15 else f"Opta Bench: #{shirt}"

    starts = sub[(sub["shirt_number"].between(1, 15)) & (sub["games_at_position"] >= 1)].sort_values(
        ["minutes_at_position", "games_at_position"], ascending=[False, False]
    )
    parts = [
        f"#{int(r['shirt_number'])} ({int(r['games_at_position'])} "
        f"{'start' if int(r['games_at_position']) == 1 else 'starts'}, {int(r['minutes_at_position'])}m)"
        for _, r in starts.iterrows()
    ]
    bench = sub[(sub["shirt_number"] >= 16) & (sub["games_at_position"] >= 1)].sort_values("games_at_position", ascending=False)
    if not bench.empty:
        if parts:
            parts.append(f"Bench ({int(bench['games_at_position'].sum())})")
        else:
            parts.extend(f"Bench #{int(r['shirt_number'])} ({int(r['games_at_position'])})" for _, r in bench.iterrows())
    return " · ".join(parts)


def apply_jersey_history_filter(
    season_df: pd.DataFrame, jersey: int, jersey_df: pd.DataFrame | None
) -> tuple[pd.DataFrame, pd.DataFrame, bool]:
    """Split a season slice into exact jersey matches and remaining Opta-fallback rows."""
    if jersey_df is None or jersey_df.empty or season_df.empty:
        return season_df.iloc[0:0], season_df, False
    sub = jersey_df[jersey_df["row_id"].notna() & jersey_df["row_id"].isin(set(season_df["row_id"]))]
    if sub.empty:
        return season_df.iloc[0:0], season_df, False

    covered_rids = set(sub["row_id"])
    starters_any = set(sub[sub["shirt_number"].between(1, 15) & (sub["games_at_position"] >= 1)]["row_id"])
    exact_starters = set(sub[(sub["shirt_number"] == jersey) & (sub["games_at_position"] >= 1)]["row_id"])
    bench_only = covered_rids - starters_any

    if jersey in SPECIALIST_BENCH_SHIRT:
        spec_shirt = SPECIALIST_BENCH_SHIRT[jersey]
        spec_hits = set(
            sub[sub["row_id"].isin(bench_only) & (sub["shirt_number"] == spec_shirt) & (sub["games_at_position"] >= 1)]["row_id"]
        )
        matched_ids = exact_starters | spec_hits
        flex_bench = set()
    else:
        matched_ids = exact_starters
        flex_bench = bench_only

    matched_df = season_df[season_df["row_id"].isin(matched_ids)]
    uncovered_df = season_df[(~season_df["row_id"].isin(covered_rids)) | season_df["row_id"].isin(flex_bench)]
    return matched_df, uncovered_df, True
