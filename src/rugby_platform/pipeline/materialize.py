"""Materialize Python-derived Gold analytics marts into DuckDB and Parquet."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from rugby_platform.analytics.ratings import build_ratings
from rugby_platform.analytics.role_profiles import build_role_profiles
from rugby_platform.analytics.translation import build_npc_sr_translation
from rugby_platform.pipeline.ingest import duckdb_conn


def materialize_gold_analytics(db_path: Path, parquet_dir: Path | None = None, min_mins: int = 300) -> dict[str, int]:
    """Compute ratings, empirical role profiles, and NPC->SR translation tables into DuckDB `main.*`."""
    with duckdb_conn(db_path, read_only=True) as con:
        df = con.execute("SELECT * FROM main.mart_player_seasons ORDER BY competition, year, player_name").df()

    ratings = build_ratings(df, min_mins=min_mins)
    ratings_out = pd.concat([df[["row_id"]].reset_index(drop=True), ratings.reset_index(drop=True)], axis=1)

    df_rated = df.join(ratings)
    roles = build_role_profiles(df_rated, min_mins=min_mins)
    roles_out = pd.concat([df[["row_id"]].reset_index(drop=True), roles.reset_index(drop=True)], axis=1)

    trans_out = build_npc_sr_translation(df, min_mins=min_mins)

    with duckdb_conn(db_path) as con:
        con.register("ratings_out", ratings_out)
        con.register("roles_out", roles_out)
        con.execute("CREATE OR REPLACE TABLE main.mart_player_ratings AS SELECT * FROM ratings_out;")
        con.execute("CREATE OR REPLACE TABLE main.mart_player_roles AS SELECT * FROM roles_out;")
        if not trans_out.empty:
            con.register("trans_out", trans_out)
            con.execute("CREATE OR REPLACE TABLE main.mart_npc_sr_translation AS SELECT * FROM trans_out;")
        else:
            con.execute(
                "CREATE OR REPLACE TABLE main.mart_npc_sr_translation "
                "(unit VARCHAR, stat VARCHAR, sample_pairs BIGINT, ratio_p25 DOUBLE, ratio_median DOUBLE, ratio_p75 DOUBLE);"
            )

    if parquet_dir is not None:
        gold_pq = Path(parquet_dir) / "gold"
        gold_pq.mkdir(parents=True, exist_ok=True)
        ratings_out.to_parquet(gold_pq / "mart_player_ratings.parquet", index=False)
        roles_out.to_parquet(gold_pq / "mart_player_roles.parquet", index=False)
        if not trans_out.empty:
            trans_out.to_parquet(gold_pq / "mart_npc_sr_translation.parquet", index=False)

    return {
        "mart_player_ratings": len(ratings_out),
        "mart_player_roles": len(roles_out),
        "mart_npc_sr_translation": len(trans_out),
    }
