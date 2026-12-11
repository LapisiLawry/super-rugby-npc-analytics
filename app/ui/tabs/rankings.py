"""Tab: Unified Player OVR Rankings & Single-Stat Leaders."""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from rugby_platform.analytics import (
    XV_POSITIONS,
    cohort_pool,
    compute_season_rankings_and_percentiles,
    filter_jersey_pool,
    percentile_against,
)
from rugby_platform.config import (
    ALL_TRACKED_STATS,
    HOOKER_ONLY_STATS,
    LOWER_IS_BETTER,
    POSITION_PLURALS,
    RADAR_STATS,
    STAT_LABELS,
)
from ui.cards import rating_card
from ui.charts import radar_figure
from ui.tables import clickable_table, pct_col, rank_col, season_label, show_chart, show_table
from ui.theme import HAIRLINE, INK, MUTED, club_colour

RANKING_POSITIONS = [
    "All Positions", "Prop", "Hooker", "Lock", "Loose Forward",
    "Halfback", "First Five", "Midfield", "Wing", "Full Back", "Outside Back",
] + [f"#{j} {XV_POSITIONS[j]['label']}" for j in range(1, 16)]
RANKING_AVERAGES = {"His position": "Position", "Whole competition": "Whole Comp"}


def average_radar(df: pd.DataFrame, row: pd.Series, average: str, min_mins: int) -> None:
    pool = cohort_pool(df, row, "Whole Comp", min_mins)
    if average == "Position":
        pool = pool[pool["rating_group"] == row["rating_group"]]
        label = f"Average of {len(pool)} {POSITION_PLURALS.get(row['rating_group'], 'players')}"
    else:
        label = f"Average of {len(pool)} players"
    player, typical, spokes, table = [], [], [], []
    for stat in RADAR_STATS.get(row["pos_group"], RADAR_STATS["Loose Forward"]):
        name, col = STAT_LABELS.get(stat, stat), f"{stat}_p80"
        values = pool[col].dropna()
        value = row.get(col, np.nan)
        if values.empty or pd.isna(value) or (values == 0).all():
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
        show_chart(
            radar_figure(
                [(f"{row['player_name']} {season_label(row)}", player), (label, typical)],
                spokes,
                colours=[club_colour(row["team_name"]), MUTED],
            )
        )
    with right:
        show_table(pd.DataFrame(table))


def _filter_slice(df: pd.DataFrame, comp: str, year: int, position: str, team: str, jersey_df: pd.DataFrame | None) -> tuple[pd.DataFrame, str]:
    sub = df[(df["competition"] == comp) & (df["year"] == year)].copy()
    note = ""
    if team != "All Teams":
        sub = sub[sub["team_name"].apply(lambda t: team in str(t).split(" / "))]
    if position.startswith("#"):
        j_num = int(position.split(" ")[0][1:])
        sub, note = filter_jersey_pool(sub, j_num, jersey_df=jersey_df)
    elif position in ("Full Back", "Wing"):
        sub = sub[sub["rating_group"] == position]
    elif position != "All Positions":
        sub = sub[sub["pos_group"] == position]
    return sub, note


def _render_stat_leaders(season_all: pd.DataFrame, filtered: pd.DataFrame, position: str, min_mins: int) -> None:
    hide_hooker = position not in ("All Positions", "Hooker", "#2 Hooker")
    stats = [
        s for s in ALL_TRACKED_STATS + ["lineout_actions"]
        if s in season_all.columns and season_all[s].notna().any() and (season_all[s].fillna(0) != 0).any()
        and not (hide_hooker and s in HOOKER_ONLY_STATS)
    ]
    c1, c2 = st.columns([1.6, 2.0])
    stat = c1.selectbox(
        "Statistic", stats, index=stats.index("tackles") if "tackles" in stats else 0,
        format_func=lambda x: STAT_LABELS.get(x, x), key="rk_stat",
    )
    sort_mode = c2.radio(
        "Leaderboard Basis", [f"Per 80 (>={min_mins}m)", "Season Total", "Per 80 (All Players)"], horizontal=True, key="rk_stat_mode"
    )
    ranked = compute_season_rankings_and_percentiles(season_all, stat, min_mins)
    ranked = ranked[ranked["row_id"].isin(set(filtered["row_id"]))].copy()
    col_map = {"Season Total": "total_val", "Per 80 (All Players)": "p80_val"}
    val_col = col_map.get(sort_mode, "p80_qual_val")
    if sort_mode.startswith("Per 80 (>="):
        ranked = ranked[ranked["minutes_played_total"] >= min_mins]
    ranked = ranked.dropna(subset=[val_col])
    lower_better = stat in LOWER_IS_BETTER
    ranked = ranked.sort_values([val_col, "minutes_played_total"], ascending=[lower_better, False]).reset_index(drop=True)
    if ranked.empty:
        st.info("No players matched this stat filter.")
        return

    lbl = STAT_LABELS.get(stat, stat)
    if lower_better:
        st.caption(f"{lbl}: lower is better (sorted ascending among qualifiers).")
    top10 = ranked.head(10)
    fig = go.Figure(
        go.Bar(
            x=top10[val_col].round(2),
            y=[f"{r['player_name']} ({r['team_name']})" for _, r in top10.iterrows()],
            orientation="h",
            marker_color=[club_colour(t) for t in top10["team_name"]],
            text=[f"{v:.2f}" if "Per 80" in sort_mode else f"{v:.0f}" for v in top10[val_col]],
            textposition="outside",
        )
    )
    fig.update_layout(
        height=340,
        margin=dict(l=10, r=45, t=12, b=10),
        yaxis=dict(autorange="reversed", showgrid=False),
        xaxis=dict(title=f"{lbl} ({sort_mode})", gridcolor=HAIRLINE),
        font=dict(color=INK),
    )
    show_chart(fig)

    view = pd.DataFrame({
        "Rank": range(1, len(ranked) + 1),
        "Player": ranked["player_name"],
        "Team": ranked["team_name"],
        "Pos": ranked["pos_group"],
        "Mins": ranked["minutes_played_total"].astype(int),
        lbl: ranked[val_col].round(2),
    })
    show_table(view, {"Rank": rank_col("Rank")}, height=440)


def tab_rankings(
    df: pd.DataFrame,
    team_seasons: pd.DataFrame,
    min_mins: int,
    *,
    jersey_df: pd.DataFrame | None = None,
    role_df: pd.DataFrame | None = None,
) -> None:
    st.subheader("Rankings & Leaders")
    view_mode = st.radio("View", ["Player OVR Rankings", "Stat Leaders"], horizontal=True, key="rk_mode")
    c1, c2, c3, c4 = st.columns([1.1, 0.9, 1.3, 1.1])
    comp = c1.selectbox("Competition", ["Super Rugby", "NPC"], key="rk_comp")
    comp_df = df[df["competition"] == comp]
    years = sorted(comp_df["year"].unique(), reverse=True)
    if not years:
        st.info("No seasons loaded for this competition.")
        return
    year = c2.selectbox("Season", years, key="rk_yr")
    position = c3.selectbox("Position / Jersey", RANKING_POSITIONS, key="rk_pos")
    teams = ["All Teams"] + sorted(t for t in comp_df[comp_df["year"] == year]["team_name"].unique() if " / " not in t)
    team = c4.selectbox("Team", teams, key="rk_team")

    season_all = comp_df[comp_df["year"] == year]
    filtered, note = _filter_slice(df, comp, int(year), position, team, jersey_df)
    if note:
        st.caption(note)

    if view_mode == "Stat Leaders":
        _render_stat_leaders(season_all, filtered, position, min_mins)
        return

    rated = filtered[filtered["rating_qualified"].fillna(False)].copy()
    if rated.empty:
        st.info(f"No players at this filter reached {min_mins} minutes in {year} {comp}.")
        return
    sort_col = "sports_ovr" if "sports_ovr" in rated.columns else "impact_rating"
    rated = rated.sort_values([sort_col, "rating_per80"], ascending=[False, False]).reset_index(drop=True)
    ovr_vals = rated["sports_ovr"] if "sports_ovr" in rated.columns else (74.0 + 8.0 * (rated["impact_rating"] - 50.0) / 15.0).clip(55.0, 99.0)
    at_vals = rated["all_time_pos_pct"].round(0) if "all_time_pos_pct" in rated.columns else np.nan
    tags = role_df.reindex(rated.index)["player_type_tag"].fillna("") if (role_df is not None and "player_type_tag" in role_df.columns) else ""
    view = pd.DataFrame({
        "Rank": range(1, len(rated) + 1),
        "Player": rated["player_name"],
        "Team": rated["team_name"],
        "Pos": rated["rating_group"],
        "Mins": rated["minutes_played_total"].astype(int),
        "Sports OVR": ovr_vals.round(0),
        "Impact": rated["impact_rating"].round(1),
        "Per 80": rated["rating_per80"].round(1),
        "All-Time %": at_vals,
        "Player Type": tags,
    })
    config = {
        "Rank": rank_col("Rank"),
        "Sports OVR": st.column_config.NumberColumn("Sports OVR", format="%.0f"),
        "Impact": pct_col("Impact"),
        "Per 80": pct_col("Per 80"),
        "All-Time %": st.column_config.NumberColumn("All-Time %", format="%.0f"),
    }
    clicked = clickable_table(view, config, f"rk_tbl_{comp}_{year}_{position}_{team}", min(38 + 35 * len(view), 470))
    st.caption(f"Click any row for his Rating Card and Average Radar (minimum {min_mins} mins).")
    row = rated.iloc[clicked if clicked is not None and clicked < len(rated) else 0]
    st.markdown(f"#### {row['player_name']} against the average")
    average = st.radio("Compare against", list(RANKING_AVERAGES), horizontal=True, key="rk_avg")
    st.markdown(rating_card(df, row), unsafe_allow_html=True)
    average_radar(df, row, RANKING_AVERAGES[average], min_mins)
