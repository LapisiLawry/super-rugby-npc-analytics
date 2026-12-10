"""Tab 1: Season Stat Leaderboard."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from rugby_platform.analytics import compute_season_rankings_and_percentiles
from rugby_platform.config import ALL_TRACKED_STATS, HOOKER_ONLY_STATS, LOWER_IS_BETTER, STAT_LABELS
from ui.tables import rank_col, show_table


def rating_table(season: pd.DataFrame) -> None:
    rated = season[season["rating_qualified"].fillna(False)].sort_values("impact_rating", ascending=False)
    view = pd.DataFrame({
        "Rank": range(1, len(rated) + 1),
        "Player": rated["player_name"],
        "Team": rated["team_name"],
        "Pos Group": rated["pos_group"],
        "Mins": rated["minutes_played_total"].astype(int),
        "Impact Rating": rated["impact_rating"].round(1),
        "Per 80": rated["rating_per80"].round(1),
        "Season Total": rated["rating_total"].round(1),
        "Team Value %": rated["team_value_share"].round(1),
    })
    show_table(view, {"Rank": rank_col("Rank")}, height=420)


def tab_leaderboard(df: pd.DataFrame, min_mins: int) -> None:
    c1, c2, c3, c4 = st.columns([1.2, 1, 1.5, 1.3])
    comp = c1.selectbox("Competition", ["Super Rugby", "NPC"], key="lb_comp")
    years = sorted(df[df["competition"] == comp]["year"].unique(), reverse=True)
    if not years:
        st.info("No seasons loaded for this competition.")
        return
    year = c2.selectbox("Season (actual year)", years, key="lb_yr")
    season = df[(df["competition"] == comp) & (df["year"] == year)]
    cohort = c4.selectbox(
        "Compare against",
        [
            "Whole Competition", "Unit: Forwards", "Unit: Backs", "Pos: Loose Forward",
            "Pos: Lock", "Pos: Prop", "Pos: Hooker", "Pos: Halfback", "Pos: First Five",
            "Pos: Midfield", "Pos: Wing", "Pos: Full Back", "Pos: Outside Back",
        ],
        key="lb_cohort",
    )
    hide_hooker = cohort not in ("Whole Competition", "Unit: Forwards", "Pos: Hooker")
    stats = [
        s for s in ALL_TRACKED_STATS + ["lineout_actions"]
        if season[s].notna().any() and (season[s].fillna(0) != 0).any() and not (hide_hooker and s in HOOKER_ONLY_STATS)
    ]
    stat = c3.selectbox(
        "Stat to rank",
        stats,
        index=stats.index("tackles") if "tackles" in stats else 0,
        format_func=lambda x: STAT_LABELS.get(x, x),
        key="lb_stat",
    )
    if st.checkbox("Show Impact Rating leaderboard for this season", key="lb_rating"):
        rating_table(season)
    table = compute_season_rankings_and_percentiles(season, stat, min_mins)
    if cohort.startswith("Unit: "):
        table, rank_s, pct_s = table[table["unit"] == cohort[6:]], "unit_rank", "unit_pct"
    elif cohort.startswith("Pos: "):
        table, rank_s, pct_s = table[table["pos_group"] == cohort[5:]], "pos_rank", "pos_pct"
    else:
        rank_s, pct_s = "comp_rank", "comp_pct"

    qual = f"Per 80 (≥{min_mins}m)"
    mode = st.radio("Sort by", ["Season Total", "Per 80 (All Players)", f"{qual} Qualifiers"], horizontal=True, key="lb_mode")
    if mode == "Season Total":
        table = table.sort_values("total_val", ascending=False)
    elif mode.startswith("Per 80 (All"):
        table = table.sort_values("p80_val", ascending=False)
    else:
        table = table[table["minutes_played_total"] >= min_mins].sort_values("p80_qual_val", ascending=False)

    label = STAT_LABELS.get(stat, stat)
    view = pd.DataFrame({
        "Player": table["player_name"],
        "Team": table["team_name"],
        "Pos Group": table["pos_group"],
        "Games": table["total_games"].astype(int),
        "Mins": table["minutes_played_total"].astype(int),
        f"Total {label}": table["total_val"].round(2),
        "Total Rank": table[f"tot_{rank_s}"],
        "Total %ile": table[f"tot_{pct_s}"].round(1),
        "Per 80": table["p80_val"].round(2),
        "Per 80 Rank": table[f"p80_all_{rank_s}"],
        "Per 80 %ile": table[f"p80_all_{pct_s}"].round(1),
        qual: table["p80_qual_val"].round(2),
        f"{qual} Rank": table[f"p80_qual_{rank_s}"],
        f"{qual} Comp %ile": table["p80_qual_comp_pct"].round(1),
        f"{qual} Unit %ile": table["p80_qual_unit_pct"].round(1),
        f"{qual} Pos %ile": table["p80_qual_pos_pct"].round(1),
    })
    show_table(
        view,
        {
            "Total Rank": rank_col("Total Rank"),
            "Per 80 Rank": rank_col("Per 80 Rank"),
            f"{qual} Rank": rank_col(f"{qual} Rank"),
        },
        height=620,
    )
    if stat in LOWER_IS_BETTER:
        st.caption(f"{label}: rank 1 means the most, and a higher percentile also means more. Lower is better for this stat.")
