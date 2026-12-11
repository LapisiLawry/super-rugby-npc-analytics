"""Tab: Player Career Trajectory, Age-Curve Overlay & All-Time Career Milestones."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from rugby_platform.analytics import percentile_against, short_arch
from rugby_platform.config import SIMILARITY_CORE_FEATURES, SIMILARITY_MODERN_FEATURES, STAT_LABELS
from ui.tables import season_label, show_chart, show_table

CAREER_SORT_MAP = {
    "Career Minutes": "career_minutes",
    "Career Tries": "career_tries",
    "Career Metres": "career_metres",
    "Career Carries": "career_carries",
    "Career Tackles": "career_tackles",
    "Turnovers Won": "career_turnovers_won",
    "Seasons": "total_player_seasons",
}

PLOT_MODES = [
    "Sports OVR",
    "Per-80 Rating",
    "Impact Index",
    "Position percentile (per 80)",
    "Whole comp percentile (per 80)",
    "Per 80 rate",
    "Season total",
]


def _precompute_pools(df: pd.DataFrame, history: pd.DataFrame, min_mins: int) -> tuple[dict, dict]:
    qual = df[df["minutes_played_total"] >= min_mins]
    needed_comp = set(zip(history["competition"], history["year"]))
    needed_pos = set(zip(history["competition"], history["year"], history["pos_group"]))
    comp_pools = {k: qual[(qual["competition"] == k[0]) & (qual["year"] == k[1])] for k in needed_comp}
    pos_pools = {k: qual[(qual["competition"] == k[0]) & (qual["year"] == k[1]) & (qual["pos_group"] == k[2])] for k in needed_pos}
    return comp_pools, pos_pools


def _build_player_trace(
    df: pd.DataFrame, history: pd.DataFrame, arch: pd.DataFrame, min_mins: int, metric: str, stats: list[str], x_axis: str
) -> tuple[list[dict], list[dict]]:
    comp_pools, pos_pools = _precompute_pools(df, history, min_mins)
    points, summary = [], []
    ovr_col = "sports_ovr" if "sports_ovr" in history.columns else "impact_rating"
    rating_cols = {"Sports OVR": ovr_col, "Per-80 Rating": "rating_per80", "Impact Index": "impact_rating"}

    for _, row in history.iterrows():
        x_val = round(float(row["age"]), 1) if (x_axis == "Player Age" and pd.notna(row.get("age"))) else season_label(row)
        if x_axis == "Player Age" and pd.isna(row.get("age")):
            x_val = None
        entry = {
            "Player": row["player_name"], "Year": int(row["year"]), "Age": round(float(row["age"]), 1) if pd.notna(row.get("age")) else None,
            "Comp": row["competition"], "Team": row["team_name"], "Pos": row["pos_group"], "Mins": int(row["minutes_played_total"]),
            "OVR": round(float(row[ovr_col]), 0) if pd.notna(row.get(ovr_col)) else None,
            "Per 80": round(float(row["rating_per80"]), 1) if pd.notna(row.get("rating_per80")) else None,
        }
        if row.name in arch.index:
            entry["Primary Role"] = short_arch(arch.loc[row.name, "primary"])

        if metric in rating_cols and x_val is not None:
            points.append({
                "X": x_val, "Series": f"{row['player_name']} ({row['competition']})",
                "Player": row["player_name"], "Competition": row["competition"], "Value": row[rating_cols[metric]],
            })
        comp_pool = comp_pools[(row["competition"], row["year"])]
        pos_pool = pos_pools[(row["competition"], row["year"], row["pos_group"])]
        for stat in stats:
            col, label = f"{stat}_p80", STAT_LABELS.get(stat, stat)
            comp_pct = percentile_against(comp_pool[col], row[col])
            pos_pct = percentile_against(pos_pool[col], row[col])
            if metric not in rating_cols and x_val is not None:
                val = {
                    "Position percentile (per 80)": pos_pct,
                    "Whole comp percentile (per 80)": comp_pct,
                    "Per 80 rate": row[col],
                    "Season total": row[stat],
                }[metric]
                points.append({
                    "X": x_val, "Series": f"{row['player_name']} · {label}",
                    "Player": row["player_name"], "Competition": row["competition"], "Value": val,
                })
            entry[f"{label} /80"] = round(row[col], 2) if pd.notna(row[col]) else None
            entry[f"{label} Pos %"] = round(pos_pct) if pd.notna(pos_pct) else None
        summary.append(entry)
    return points, summary


def tab_career(df: pd.DataFrame, careers_mart: pd.DataFrame, directory: pd.DataFrame, min_mins: int, arch: pd.DataFrame) -> None:
    st.subheader("Career Trajectory & Age Curves")
    if not careers_mart.empty:
        with st.expander("All-Time Career Milestones (Gold Mart)"):
            sort_lbl = st.selectbox("Sort Milestones By", list(CAREER_SORT_MAP), key="car_mart_sort")
            top_c = careers_mart.sort_values(CAREER_SORT_MAP[sort_lbl], ascending=False).head(40)[[
                "player_name", "primary_pos_group", "first_year", "last_year", "total_player_seasons",
                "career_minutes", "career_tries", "career_metres", "career_carries", "career_tackles",
                "career_turnovers_won", "teams",
            ]].rename(columns={
                "player_name": "Player", "primary_pos_group": "Position", "first_year": "First",
                "last_year": "Last", "total_player_seasons": "Seasons", "career_minutes": "Minutes",
                "career_tries": "Tries", "career_metres": "Metres", "career_carries": "Carries",
                "career_tackles": "Tackles", "career_turnovers_won": "Turnovers Won", "teams": "Teams",
            })
            show_table(top_c, height=300)

    labels = directory["label"].tolist()
    default = directory.index[directory["player_name"] == "Ardie Savea"]
    c1, c2, c3, c4 = st.columns([1.6, 1.2, 0.9, 1.5])
    pick = c1.selectbox("Player 1", labels, index=int(default[0]) if len(default) else 0, key="car_player")
    metric = c2.selectbox("Plot Metric", PLOT_MODES, key="car_metric")
    x_axis = c3.radio("X-Axis", ["Season", "Player Age"], horizontal=True, key="car_x")
    overlay_pick = c4.selectbox("Compare 2nd Player (Age Curve)", ["None"] + labels, key="car_player2")

    rating_mode = metric in ("Sports OVR", "Per-80 Rating", "Impact Index")
    stat_default = ["carries", "metres", "tackles", "turnovers_won"] if overlay_pick == "None" else ["carries"]
    stats = st.multiselect(
        "Stats to display in ledger" if rating_mode else "Stats to plot",
        SIMILARITY_CORE_FEATURES + SIMILARITY_MODERN_FEATURES,
        default=stat_default,
        format_func=lambda x: STAT_LABELS.get(x, x),
        key="car_stats",
    )

    pid = directory.loc[directory["label"] == pick, "player_id"].iloc[0]
    hist1 = df[df["player_id"] == pid].sort_values(["year", "competition"])
    points, summary = _build_player_trace(df, hist1, arch, min_mins, metric, stats, x_axis)

    if overlay_pick != "None":
        pid2 = directory.loc[directory["label"] == overlay_pick, "player_id"].iloc[0]
        if pid2 != pid:
            hist2 = df[df["player_id"] == pid2].sort_values(["year", "competition"])
            p2, s2 = _build_player_trace(df, hist2, arch, min_mins, metric, stats[:1] if not rating_mode else stats, x_axis)
            points.extend(p2)
            summary.extend(s2)

    plot = pd.DataFrame(points).dropna(subset=["Value", "X"]) if points else pd.DataFrame()
    if not plot.empty:
        fig = px.line(plot, x="X", y="Value", color="Series", symbol="Competition", markers=True)
        if x_axis == "Season":
            ordered_seasons = list(dict.fromkeys(season_label(r) for _, r in hist1.sort_values("year").iterrows()))
            fig.update_xaxes(categoryorder="array", categoryarray=ordered_seasons, title="Season")
        else:
            fig.update_xaxes(title="Age on 1 July")
        if "percentile" in metric:
            fig.update_yaxes(range=[0, 102], title=metric)
        else:
            fig.update_yaxes(title=metric)
        fig.update_layout(margin=dict(l=10, r=10, t=20, b=10), height=420, legend=dict(title=None))
        show_chart(fig)
    elif x_axis == "Player Age":
        st.info("No age data loaded for the selected seasons; switch X-Axis back to Season.")

    show_table(pd.DataFrame(summary))
