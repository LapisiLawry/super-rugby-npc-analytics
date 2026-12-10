"""Tab 7: Player Career Trajectory Over Seasons."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from rugby_platform.analytics import cohort_pool, percentile_against, short_arch
from rugby_platform.config import SIMILARITY_CORE_FEATURES, SIMILARITY_MODERN_FEATURES, STAT_LABELS
from ui.tables import season_label, show_chart, show_table


def tab_career(df: pd.DataFrame, careers_mart: pd.DataFrame, directory: pd.DataFrame, min_mins: int, arch: pd.DataFrame) -> None:
    st.subheader("Career trajectory")
    if not careers_mart.empty:
        with st.expander("All-Time Career Milestones (Gold Mart)"):
            top_c = careers_mart.head(50)[[
                "player_name", "primary_pos_group", "first_year", "last_year", "total_player_seasons",
                "career_games", "career_minutes", "career_tries", "career_carries", "career_metres",
                "career_av_gain", "career_tackles", "career_tackle_pct", "teams",
            ]].rename(columns={
                "player_name": "Player", "primary_pos_group": "Position", "first_year": "First",
                "last_year": "Last", "total_player_seasons": "Seasons", "career_games": "Games",
                "career_minutes": "Minutes", "career_tries": "Tries", "career_carries": "Carries",
                "career_metres": "Metres", "career_av_gain": "m/Carry", "career_tackles": "Tackles",
                "career_tackle_pct": "Tackle %", "teams": "Teams",
            })
            show_table(top_c, height=300)
    labels = directory["label"].tolist()
    default = directory.index[directory["player_name"] == "Ardie Savea"]
    c1, c2, c3 = st.columns([1.8, 1.2, 2])
    pick = c1.selectbox("Player", labels, index=int(default[0]) if len(default) else 0, key="car_player")
    metric = c2.selectbox(
        "Plot",
        ["Position percentile (per 80)", "Whole comp percentile (per 80)", "Per 80 rate", "Season total"],
        key="car_metric",
    )
    stats = c3.multiselect(
        "Stats",
        SIMILARITY_CORE_FEATURES + SIMILARITY_MODERN_FEATURES,
        default=["carries", "metres", "tackles", "turnovers_won", "defenders_beaten"],
        format_func=lambda x: STAT_LABELS.get(x, x),
        key="car_stats",
    )
    pid = directory.loc[directory["label"] == pick, "player_id"].iloc[0]
    history = df[df["player_id"] == pid].sort_values(["year", "competition"])
    points, summary = [], []
    for _, row in history.iterrows():
        entry = {
            "Year": int(row["year"]),
            "Comp": row["competition"],
            "Team": row["team_name"],
            "Pos Group": row["pos_group"],
            "Games": int(row["total_games"]),
            "Mins": int(row["minutes_played_total"]),
        }
        if row.name in arch.index:
            entry["Primary Role"] = short_arch(arch.loc[row.name, "primary"])
        for stat in stats:
            col, label = f"{stat}_p80", STAT_LABELS.get(stat, stat)
            comp_pool = cohort_pool(df, row, "Whole Comp", min_mins)
            pos_pool = cohort_pool(df, row, "Position", min_mins)
            comp_pct = percentile_against(comp_pool[col], row[col])
            pos_pct = percentile_against(pos_pool[col], row[col])
            value = {
                "Position percentile (per 80)": pos_pct,
                "Whole comp percentile (per 80)": comp_pct,
                "Per 80 rate": row[col],
                "Season total": row[stat],
            }[metric]
            points.append({"Season": season_label(row), "Competition": row["competition"], "Stat": label, "Value": value})
            entry[f"{label} /80"] = round(row[col], 2) if pd.notna(row[col]) else None
            entry[f"{label} Pos %ile"] = round(pos_pct) if pd.notna(pos_pct) else None
        summary.append(entry)
    plot = pd.DataFrame(points).dropna(subset=["Value"]) if points else pd.DataFrame()
    if not plot.empty:
        fig = px.line(plot, x="Season", y="Value", color="Stat", symbol="Competition", markers=True)
        fig.update_xaxes(categoryorder="array", categoryarray=[season_label(r) for _, r in history.iterrows()])
        if "percentile" in metric:
            fig.update_yaxes(range=[0, 102])
        fig.update_layout(margin=dict(l=10, r=10, t=20, b=10), height=420)
        show_chart(fig)
    show_table(pd.DataFrame(summary))
