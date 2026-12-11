"""Statistical Freaks XV positional leaderboard builder."""

from __future__ import annotations

import pandas as pd

from rugby_platform.analytics.otw import XV_POSITIONS, _row_view, filter_jersey_pool
from rugby_platform.pipeline.jersey_history import player_jersey_summary


def build_freaks_board(
    df: pd.DataFrame,
    role_df: pd.DataFrame,
    arch: pd.DataFrame | None,
    competition: str,
    year: int | str,
    jersey: int,
    top_n: int = 12,
    jersey_df: pd.DataFrame | None = None,
    best_per_player: bool = False,
) -> dict:
    """Return only Statistical Freak seasons filtered by competition, optional year, and jersey 1-15."""
    freak_series = role_df.reindex(df.index)["freak_tag"].fillna("")
    freaks_all = df[freak_series == "Statistical Freak"].copy()
    if competition != "Both":
        freaks_all = freaks_all[freaks_all["competition"] == competition]
    if str(year) != "All Seasons":
        freaks_all = freaks_all[freaks_all["year"] == int(year)]

    pool, pool_note = filter_jersey_pool(freaks_all, jersey, arch=arch, jersey_df=jersey_df)
    sort_col = "sports_ovr" if "sports_ovr" in pool.columns else "impact_rating"
    ordered = pool.sort_values([sort_col, "rating_per80"], ascending=[False, False])
    if best_per_player and not ordered.empty:
        ordered = ordered.drop_duplicates(subset="player_id", keep="first")
    rows = [_row_view(r, role_df, {"rank": idx + 1, "jersey_split": player_jersey_summary(jersey_df, r["row_id"])}) for idx, (_, r) in enumerate(ordered.head(top_n).iterrows())]
    return {
        "jersey_meta": XV_POSITIONS[jersey],
        "pool_note": pool_note,
        "freaks": rows,
        "total_freaks": len(ordered),
    }
