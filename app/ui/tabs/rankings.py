"""Tab 6: Impact Rating Rankings, Average Radar & Gold Team Efficiency Mart."""

from __future__ import annotations

import numpy as np
import pandas as pd
import streamlit as st

from rugby_platform.analytics import cohort_pool, percentile_against
from rugby_platform.config import LOWER_IS_BETTER, POSITION_PLURALS, RADAR_STATS, STAT_LABELS
from ui.cards import rating_card
from ui.charts import radar_figure
from ui.tables import clickable_table, pct_col, rank_col, season_label, show_chart, show_table

RANKING_POSITIONS = [
    "All Positions", "Prop", "Hooker", "Lock", "Loose Forward",
    "Halfback", "First Five", "Midfield", "Wing", "Full Back", "Outside Back",
]
RANKING_AVERAGES = {"His position": "Position", "Whole competition": "Whole Comp"}


def average_radar(df: pd.DataFrame, row: pd.Series, average: str, min_mins: int) -> None:
    pool = cohort_pool(df, row, "Whole Comp", min_mins)
    if average == "Position":
        pool = pool[pool["rating_group"] == row["rating_group"]]
        group = POSITION_PLURALS.get(row["rating_group"], "players")
        label = f"Average of {len(pool)} {group}"
    else:
        label = f"Average of {len(pool)} players"
    player, typical, spokes, table, skipped = [], [], [], [], []
    for stat in RADAR_STATS.get(row["pos_group"], RADAR_STATS["Loose Forward"]):
        name, col = STAT_LABELS.get(stat, stat), f"{stat}_p80"
        values = pool[col].dropna()
        value = row.get(col, np.nan)
        if values.empty or pd.isna(value) or (values == 0).all():
            skipped.append(name)
            continue
        mean = values.mean()
        pct, avg_pct = percentile_against(values, value), percentile_against(values, mean)
        if stat in LOWER_IS_BETTER:
            pct, avg_pct = 100 - pct, 100 - avg_pct
        player.append(round(pct, 1))
        typical.append(round(avg_pct, 1))
        spokes.append(name)
        table.append({"Stat": name, "Player /80": round(value, 2), "Average /80": round(mean, 2), "Percentile": round(pct)})
    if len(spokes) < 3:
        st.info("Not enough stats were recorded that season for a radar.")
        return
    left, right = st.columns([1.1, 1])
    with left:
        show_chart(radar_figure([(f"{row['player_name']} {season_label(row)}", player), (label, typical)], spokes))
    with right:
        show_table(pd.DataFrame(table))


def tab_rankings(df: pd.DataFrame, team_seasons: pd.DataFrame, min_mins: int) -> None:
    view_mode = st.radio("View", ["Player Impact Ratings", "Team Efficiency (Gold Mart)"], horizontal=True, key="rk_mode")
    c1, c2, c3 = st.columns(3)
    comp = c1.selectbox("Competition", ["Super Rugby", "NPC"], key="rk_comp")
    years = sorted(df[df["competition"] == comp]["year"].unique(), reverse=True)
    if not years:
        st.info("No seasons loaded for this competition.")
        return
    year = c2.selectbox("Season (actual year)", years, key="rk_yr")

    if view_mode.startswith("Team"):
        if team_seasons.empty:
            st.info("Team season mart not found.")
            return
        ts = team_seasons[(team_seasons["competition"] == comp) & (team_seasons["year"] == year)].sort_values("scoring_rank")
        show_table(
            ts[["scoring_rank", "team_name", "total_games", "points", "tries", "metres_per_carry",
                "tackle_pct", "ruck_retention_pct", "lineout_success_pct", "scrum_success_pct"]].rename(
                columns={
                    "scoring_rank": "Rank", "team_name": "Team", "total_games": "Games",
                    "points": "Points", "tries": "Tries", "metres_per_carry": "m/Carry",
                    "tackle_pct": "Tackle %", "ruck_retention_pct": "Ruck %",
                    "lineout_success_pct": "Lineout %", "scrum_success_pct": "Scrum %",
                }
            ),
            {"Rank": rank_col("Rank")},
            height=460,
        )
        return

    position = c3.selectbox("Position", RANKING_POSITIONS, key="rk_pos")
    rated = df[(df["competition"] == comp) & (df["year"] == year) & df["rating_qualified"].fillna(False)]
    if position in ("Full Back", "Wing"):
        rated = rated[rated["rating_group"] == position]
    elif position != "All Positions":
        rated = rated[rated["pos_group"] == position]
    rated = rated.sort_values("impact_rating", ascending=False)
    if rated.empty:
        st.info(f"No players at this position reached {min_mins} minutes that season.")
        return
    ovr_vals = (
        rated["sports_ovr"]
        if "sports_ovr" in rated.columns
        else (74.0 + 8.0 * (rated["impact_rating"] - 50.0) / 15.0).clip(55.0, 99.0)
    )
    at_vals = rated["all_time_pos_pct"].round(0) if "all_time_pos_pct" in rated.columns else np.nan
    view = pd.DataFrame({
        "Rank": range(1, len(rated) + 1),
        "Player": rated["player_name"],
        "Team": rated["team_name"],
        "Position": rated["rating_group"],
        "Games": rated["total_games"].astype(int),
        "Mins": rated["minutes_played_total"].astype(int),
        "Sports OVR": ovr_vals.round(0),
        "Impact Index": rated["impact_rating"].round(1),
        "Role %ile": rated["rating_pct"].round(0),
        "All-Time %ile": at_vals,
        "Per 80": rated["rating_per80"].round(1),
        "Season Total": rated["rating_total"].round(1),
        "Team Value %": rated["team_value_share"].round(1),
    })
    config = {
        "Rank": rank_col("Rank"),
        "Sports OVR": st.column_config.NumberColumn("Sports OVR", format="%.0f"),
        "Impact Index": pct_col("Impact Index"),
        "All-Time %ile": st.column_config.NumberColumn("All-Time %ile", format="%.0f"),
        "Per 80": pct_col("Per 80"),
        "Season Total": pct_col("Season Total"),
        "Team Value %": pct_col("Team Value %"),
    }
    clicked = clickable_table(view, config, f"rk_table_{comp}_{year}_{position}", min(38 + 35 * len(view), 490))
    st.caption(f"Click a player to see his radar. Players with at least {min_mins} minutes.")
    row = rated.iloc[clicked if clicked is not None and clicked < len(rated) else 0]
    st.markdown(f"#### {row['player_name']} against the average")
    average = st.radio("Average of", list(RANKING_AVERAGES), horizontal=True, key="rk_avg")
    st.markdown(rating_card(df, row), unsafe_allow_html=True)
    average_radar(df, row, RANKING_AVERAGES[average], min_mins)
