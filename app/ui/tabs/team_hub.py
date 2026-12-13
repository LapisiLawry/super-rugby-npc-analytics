"""Tab: Team & Franchise Hub (Team Identity Quadrant, Lineup & Squad Snapshot)."""

from __future__ import annotations

import html

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from rugby_platform.analytics import XV_POSITIONS, filter_jersey_pool
from ui.tables import rank_col, show_chart, show_table
from ui.theme import (
    FONT_MONO,
    HAIRLINE,
    INK,
    MUTED,
    NEUTRAL,
    SURFACE,
    almanac_callout_html,
    club_colour,
)


def _franchise_kpi_strip(team_name: str, t_row: pd.Series, squad: pd.DataFrame) -> str:
    club = club_colour(team_name)
    ovr_col = "sports_ovr" if "sports_ovr" in squad.columns else "impact_rating"
    avg_ovr = float(squad[ovr_col].mean()) if not squad.empty else 0.0
    items = [
        ("Qualifiers", str(len(squad))),
        ("Avg OVR", f"{avg_ovr:.0f}"),
        ("Tries", f"{int(t_row['tries'])}"),
        ("m / Carry", f"{float(t_row['metres_per_carry']):.2f}"),
        ("Tackle %", f"{float(t_row['tackle_pct']):.1f}%"),
        ("Lineout %", f"{float(t_row['lineout_success_pct']):.1f}%"),
    ]
    cells = "".join(
        f"<div style='padding:8px 10px;border-left:1px solid {HAIRLINE}'>"
        f"<div style='font-size:10px;text-transform:uppercase;letter-spacing:.07em;color:{MUTED}'>{k}</div>"
        f"<div style='font-family:{FONT_MONO};font-size:19px;font-weight:600;color:{INK}'>{v}</div></div>"
        for k, v in items
    )
    return (
        f"<div style='background:{SURFACE};border:1px solid {HAIRLINE};border-left:4px solid {club};margin:8px 0 12px'>"
        f"<div style='padding:6px 12px;font-size:11px;font-weight:600;color:{club};border-bottom:1px solid {HAIRLINE}'>"
        f"{html.escape(team_name)} · Scoring Rank #{int(t_row['scoring_rank'])} · {int(t_row['total_games'])} Games</div>"
        f"<div style='display:grid;grid-template-columns:repeat(6,1fr)'>{cells}</div></div>"
    )


def _quadrant_chart(ts: pd.DataFrame, x_col: str, x_lbl: str, y_col: str, y_lbl: str) -> None:
    fig = go.Figure()
    for _, r in ts.iterrows():
        col = club_colour(r["team_name"])
        fig.add_trace(
            go.Scatter(
                x=[r[x_col]], y=[r[y_col]], mode="markers+text", text=[r["team_name"]],
                textposition="top center", textfont=dict(size=11, color=INK),
                marker=dict(size=14, color=col, line=dict(width=1, color=SURFACE)),
                name=r["team_name"], showlegend=False,
                hovertemplate=(
                    f"<b>{r['team_name']}</b><br>{x_lbl}: %{{x:.2f}}<br>{y_lbl}: %{{y:.1f}}%<br>"
                    f"Tries: {int(r['tries'])} · Points: {int(r['points'])}<extra></extra>"
                ),
            )
        )
    mx, my = float(ts[x_col].median()), float(ts[y_col].median())
    fig.add_vline(x=mx, line_dash="dot", line_color=NEUTRAL, opacity=0.8)
    fig.add_hline(y=my, line_dash="dot", line_color=NEUTRAL, opacity=0.8)
    x_span = max(float(ts[x_col].max() - ts[x_col].min()), 0.5)
    y_span = max(float(ts[y_col].max() - ts[y_col].min()), 2.0)
    for tx, ty, lbl in (
        (ts[x_col].max() - x_span * 0.03, ts[y_col].max() + y_span * 0.08, "DOMINANT TWO-WAY"),
        (ts[x_col].min() + x_span * 0.03, ts[y_col].max() + y_span * 0.08, "DEFENSIVE FORTRESS"),
        (ts[x_col].max() - x_span * 0.03, ts[y_col].min() - y_span * 0.08, "ATTACK-HEAVY"),
        (ts[x_col].min() + x_span * 0.03, ts[y_col].min() - y_span * 0.08, "REBUILDING"),
    ):
        fig.add_annotation(x=tx, y=ty, text=lbl, showarrow=False, font=dict(size=10, color=MUTED))
    fig.update_layout(
        height=460,
        margin=dict(l=64, r=25, t=28, b=58),
        xaxis=dict(title=dict(text=x_lbl, standoff=14), automargin=True),
        yaxis=dict(title=dict(text=y_lbl, standoff=14), automargin=True),
    )
    show_chart(fig)


def _starting_xv_table(
    squad_all: pd.DataFrame, comp: str, year: int, team: str, jersey_df: pd.DataFrame | None
) -> tuple[pd.DataFrame, str]:
    ovr_col = "sports_ovr" if "sports_ovr" in squad_all.columns else "impact_rating"
    if jersey_df is not None and not jersey_df.empty:
        sub = jersey_df[
            (jersey_df["competition"] == comp)
            & (jersey_df["year"] == year)
            & (jersey_df["team_name"] == team)
            & (jersey_df["shirt_number"].between(1, 15))
            & (jersey_df["games_at_position"] >= 1)
        ].sort_values(["games_at_position", "minutes_at_position"], ascending=[False, False])
        if not sub.empty:
            ovr_map = squad_all.set_index("row_id")[ovr_col].to_dict()
            rows, used = [], set()
            for j in range(1, 16):
                cands = sub[(sub["shirt_number"] == j) & (~sub["player_name"].isin(used))]
                if cands.empty:
                    cands = sub[sub["shirt_number"] == j]
                if cands.empty:
                    continue
                pick = cands.iloc[0]
                used.add(str(pick["player_name"]))
                ovr_v = ovr_map.get(str(pick["row_id"]))
                rows.append({
                    "Jersey": f"#{j} {XV_POSITIONS[j]['label']}",
                    "Player": pick["player_name"],
                    "Starts": int(pick["games_at_position"]),
                    "Shirt Mins": int(pick["minutes_at_position"]),
                    "Sports OVR": round(float(ovr_v), 0) if ovr_v is not None and pd.notna(ovr_v) else None,
                    "Source": "Match Lineups" if str(pick.get("source", "")) == "match_lineups" else "Opta Shirt",
                })
            if rows:
                return pd.DataFrame(rows), "Primary XV by most match-day starts in shirts #1-#15."

    rows, used_pids = [], set()
    for j in range(1, 16):
        pool, _ = filter_jersey_pool(squad_all, j, jersey_df=jersey_df)
        pool = pool[~pool["player_id"].isin(used_pids)].sort_values([ovr_col, "minutes_played_total"], ascending=[False, False])
        if pool.empty:
            continue
        p = pool.iloc[0]
        used_pids.add(p["player_id"])
        rows.append({
            "Jersey": f"#{j} {XV_POSITIONS[j]['label']}",
            "Player": p["player_name"],
            "Starts": int(p["total_games"]),
            "Shirt Mins": int(p["minutes_played_total"]),
            "Sports OVR": round(float(p[ovr_col]), 0),
            "Source": "Best OVR Fit",
        })
    return pd.DataFrame(rows), "Estimated Best XV from top qualifying OVR per position (no lineup table for this slice)."


def tab_team_hub(
    df: pd.DataFrame,
    team_seasons: pd.DataFrame,
    min_mins: int,
    *,
    jersey_df: pd.DataFrame | None = None,
    role_df: pd.DataFrame | None = None,
    dossier_page: object | None = None,
) -> None:
    st.subheader("Team & Franchise Hub")
    if team_seasons.empty:
        st.info("Team season mart not found.")
        return

    c1, c2, c3, c4 = st.columns([1.1, 0.9, 1.3, 1.3])
    comp = c1.selectbox("Competition", ["Super Rugby", "NPC"], key="th_comp")
    ts_comp = team_seasons[team_seasons["competition"] == comp]
    years = sorted(ts_comp["year"].unique().tolist(), reverse=True)
    if not years:
        st.info("No team seasons loaded for this competition.")
        return
    year = int(c2.selectbox("Season", years, key="th_yr"))
    ts = ts_comp[ts_comp["year"] == year].copy()
    ts["tries_per_game"] = ts["tries"] / ts["total_games"].clip(lower=1)

    x_opts = {"Metres / Carry": ("metres_per_carry", "Metres / Carry"), "Tries / Game": ("tries_per_game", "Tries / Game")}
    y_opts = {"Tackle %": ("tackle_pct", "Tackle %"), "Ruck Retention %": ("ruck_retention_pct", "Ruck Retention %")}
    x_pick = c3.selectbox("Attack X-Axis", list(x_opts), key="th_x")
    y_pick = c4.selectbox("Defence / Breakdown Y-Axis", list(y_opts), key="th_y")
    _quadrant_chart(ts, *x_opts[x_pick], *y_opts[y_pick])

    ts_sorted = ts.sort_values("scoring_rank")
    teams = ts_sorted["team_name"].tolist()
    picked_team = st.selectbox("Inspect Franchise", teams, key="th_team")
    t_row = ts_sorted[ts_sorted["team_name"] == picked_team].iloc[0]

    squad_all = df[(df["competition"] == comp) & (df["year"] == year) & (df["team_name"].apply(lambda t: picked_team in str(t).split(" / ")))].copy()
    qual = squad_all[squad_all["minutes_played_total"] >= min_mins].copy()
    st.html(_franchise_kpi_strip(picked_team, t_row, qual))

    ovr_col = "sports_ovr" if "sports_ovr" in qual.columns else "impact_rating"
    c_mvp, c_u24 = st.columns(2)
    with c_mvp:
        if not qual.empty:
            mvp = qual.sort_values([ovr_col, "rating_per80"], ascending=[False, False]).iloc[0]
            tag = str(role_df.at[mvp.name, "player_type_tag"]) if (role_df is not None and mvp.name in role_df.index) else ""
            st.html(
                almanac_callout_html(
                    "Team MVP",
                    f"<b>{html.escape(str(mvp['player_name']))}</b> ({mvp['pos_group']}) · "
                    f"Sports OVR <b>{float(mvp[ovr_col]):.0f}</b> · {int(mvp['minutes_played_total'])} mins"
                    + (f" · {html.escape(tag)}" if tag else ""),
                    tone="elite",
                )
            )
            if dossier_page is not None and st.button("Open MVP Dossier", key="th_open_mvp"):
                st.session_state["otw_jump_row_id"] = mvp["row_id"]
                st.session_state["active_row_id"] = mvp["row_id"]
                st.switch_page(dossier_page)
    with c_u24:
        u24 = squad_all[(squad_all["age"].notna()) & (squad_all["age"] < 24.0) & (squad_all["minutes_played_total"] >= min(min_mins, 160))]
        if not u24.empty:
            kid = u24.sort_values(["rating_per80", ovr_col], ascending=[False, False]).iloc[0]
            st.html(
                almanac_callout_html(
                    "Top U24 Prospect",
                    f"<b>{html.escape(str(kid['player_name']))}</b> ({kid['pos_group']}, Age {kid['age']:.1f}) · "
                    f"Per-80 <b>{float(kid['rating_per80']):.0f}</b> · OVR {float(kid[ovr_col]):.0f} · {int(kid['minutes_played_total'])}m",
                    tone="neutral",
                )
            )
            if dossier_page is not None and st.button("Open Prospect Dossier", key="th_open_u24"):
                st.session_state["otw_jump_row_id"] = kid["row_id"]
                st.session_state["active_row_id"] = kid["row_id"]
                st.switch_page(dossier_page)
        else:
            st.html(almanac_callout_html("Top U24 Prospect", "No qualifying U24 players with DOB loaded in this squad.", tone="neutral"))

    xv_df, xv_note = _starting_xv_table(squad_all, comp, year, picked_team, jersey_df)
    st.markdown(f"##### {picked_team} {year} Lineup / Best XV")
    st.caption(xv_note)
    show_table(xv_df, height=380)

    with st.expander("Full Competition Team Efficiency Ledger"):
        tbl = ts_sorted[["scoring_rank", "team_name", "total_games", "tries", "metres_per_carry", "tackle_pct", "ruck_retention_pct", "lineout_success_pct"]].rename(
            columns={
                "scoring_rank": "Rank", "team_name": "Team", "total_games": "Games",
                "tries": "Tries", "metres_per_carry": "m/Carry", "tackle_pct": "Tackle %",
                "ruck_retention_pct": "Ruck %", "lineout_success_pct": "Lineout %",
            }
        )
        show_table(tbl, {"Rank": rank_col("Rank")}, height=380)
