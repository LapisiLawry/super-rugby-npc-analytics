"""Tab 2: Impact Rating Rankings & Average Radar."""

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
    "Halfback", "First Five", "Midfield", "Outside Back", "Full Back", "Wing",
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
    note = "Further out is better on every spoke, and the scale is percentile. Percentile compares him with the same group as the average."
    if skipped:
        note += f" Not recorded that season: {', '.join(skipped)}."
    st.caption(note)


def tab_rankings(df: pd.DataFrame, min_mins: int) -> None:
    c1, c2, c3 = st.columns(3)
    comp = c1.selectbox("Competition", ["Super Rugby", "NPC"], key="rk_comp")
    years = sorted(df[df["competition"] == comp]["year"].unique(), reverse=True)
    if not years:
        st.info("No seasons loaded for this competition.")
        return
    year = c2.selectbox("Season (actual year)", years, key="rk_yr")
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
    view = pd.DataFrame({
        "Rank": range(1, len(rated) + 1),
        "Player": rated["player_name"],
        "Team": rated["team_name"],
        "Position": rated["rating_group"],
        "Games": rated["total_games"].astype(int),
        "Mins": rated["minutes_played_total"].astype(int),
        "Impact Rating": rated["impact_rating"].round(1),
        "Per 80": rated["rating_per80"].round(1),
        "Season Total": rated["rating_total"].round(1),
        "Team Value %": rated["team_value_share"].round(1),
    })
    config = {
        "Rank": rank_col("Rank"),
        "Impact Rating": pct_col("Impact Rating"),
        "Per 80": pct_col("Per 80"),
        "Season Total": pct_col("Season Total"),
        "Team Value %": pct_col("Team Value %"),
    }
    clicked = clickable_table(view, config, f"rk_table_{comp}_{year}_{position}", min(38 + 35 * len(view), 490))
    st.caption(
        f"Click a player to see his radar. Players with at least {min_mins} minutes. "
        "Ratings are measured within each position, so with All Positions a 70 means the same standing at any position."
    )
    row = rated.iloc[clicked if clicked is not None and clicked < len(rated) else 0]
    st.markdown(f"#### {row['player_name']} against the average")
    average = st.radio("Average of", list(RANKING_AVERAGES), horizontal=True, key="rk_avg")
    st.markdown(rating_card(df, row), unsafe_allow_html=True)
    average_radar(df, row, RANKING_AVERAGES[average], min_mins)
