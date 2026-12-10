"""Tab 2: Social Card Studio (Silver Fern Almanac 1080x1350 Portrait & 1080x1920 Story PNGs)."""

from __future__ import annotations

import numpy as np
import pandas as pd
import streamlit as st

from rugby_platform.analytics import (
    find_similar,
    first_since_records,
    honours_and_combos,
    scout_summary,
    scouting_rows,
    target_vector,
)
from rugby_platform.analytics.social_cards import (
    breakout_stat_jumps,
    render_breakout_card,
    render_only_one_card,
    render_spotlight_card,
    render_then_vs_now_card,
    render_top5_card,
)
from rugby_platform.analytics.social_templates import extract_ovr_metrics, strongest_hook
from rugby_platform.config import SIMILARITY_CORE_FEATURES
from ui.tables import season_label
from ui.theme import almanac_callout_html

TEMPLATES = [
    "Spotlight (The Hook)",
    "Breakout (Last Year vs This Year)",
    "Only One (Rare Combo / First-Since)",
    "Then vs Now (Legend / Twin Split)",
    "Top 5 Leaderboard",
]


def _slug(text: object) -> str:
    return str(text).lower().replace(" ", "_").replace("/", "_")


def _resolve_active_row(df: pd.DataFrame, directory: pd.DataFrame) -> pd.Series:
    active_rid = st.session_state.get("active_row_id")
    if active_rid and active_rid in set(df["row_id"]):
        default_pid = df.loc[df["row_id"] == active_rid, "player_id"].iloc[0]
    else:
        hr = directory[directory["player_name"] == "Hunter Rice"]
        default_pid = hr["player_id"].iloc[0] if not hr.empty else directory["player_id"].iloc[0]

    labels = directory["label"].tolist()
    default_idx = int(directory.index[directory["player_id"] == default_pid][0])
    c1, c2 = st.columns([2.2, 1.4])
    pick = c1.selectbox("Featured player", labels, index=default_idx, key="soc_player")
    pid = directory.loc[directory["label"] == pick, "player_id"].iloc[0]
    career = df[df["player_id"] == pid].sort_values(["year", "competition"], ascending=[False, False])
    opts = career["row_id"].tolist()
    names = {r["row_id"]: f"{season_label(r)} · {r['team_name']}" for _, r in career.iterrows()}
    rid_idx = opts.index(active_rid) if (active_rid in opts and pid == default_pid) else 0
    chosen_rid = c2.selectbox("Season", opts, index=rid_idx, format_func=names.get, key=f"soc_season_{pid}")
    st.session_state["active_row_id"] = chosen_rid
    return df[df["row_id"] == chosen_rid].iloc[0]


def _render_preview(png: bytes, title: str, file_name: str, caption: str, aspect: str, key: str) -> None:
    dims = "1080x1920" if aspect == "story" else "1080x1350"
    c1, c2 = st.columns([1.0, 1.0])
    with c1:
        st.image(png, caption=f"{title} ({dims})", width=380 if aspect == "story" else 450)
    with c2:
        st.download_button(f"Download {dims} PNG", data=png, file_name=file_name, mime="image/png", key=f"dl_{key}")
        st.markdown("##### Ready-to-Post Caption")
        st.text_area("Copy IG / LinkedIn caption", value=caption, height=220, key=f"cap_{key}")


def _prior_season_row(df: pd.DataFrame, row: pd.Series) -> pd.Series | None:
    cand = df[
        (df["player_id"] == row["player_id"])
        & (df["year"] < row["year"])
        & (df["minutes_played_total"] >= 80)
    ].sort_values(["year", "competition"], ascending=[False, False])
    same_comp = cand[cand["competition"] == row["competition"]]
    pool = same_comp if not same_comp.empty else cand
    return pool.iloc[0] if not pool.empty else None


def _render_top5_mode(df: pd.DataFrame, row: pd.Series, min_mins: int, aspect: str) -> None:
    c1, c2, c3, c4 = st.columns(4)
    comps = sorted(df["competition"].unique().tolist()) + ["Both"]
    comp = c1.selectbox("Competition", comps, index=comps.index(row["competition"]), key="soc_t5_comp")
    yrs = sorted(df["year"].unique().tolist(), reverse=True)
    yr = c2.selectbox("Season", yrs, index=yrs.index(int(row["year"])), key="soc_t5_yr")
    pos_opts = ["All Positions"] + sorted(df["pos_group"].unique().tolist())
    pos = c3.selectbox("Position", pos_opts, index=pos_opts.index(row["pos_group"]), key="soc_t5_pos")
    metric_map = {
        "Sports OVR": ("sports_ovr" if "sports_ovr" in df.columns else "impact_rating", "Sports OVR"),
        "Impact Rating": ("impact_rating", "Impact Rating"),
        "Per-80 Impact": ("rating_per80", "Per-80 Impact"),
        "All-Time %ile": ("all_time_pos_pct" if "all_time_pos_pct" in df.columns else "rating_pct", "All-Time %ile"),
    }
    m_lbl = c4.selectbox("Rank By", list(metric_map), key="soc_t5_metric")
    stat_col, stat_lbl = metric_map[m_lbl]

    pool = df[(df["year"] == yr) & (df["minutes_played_total"] >= min_mins)].copy()
    if comp != "Both":
        pool = pool[pool["competition"] == comp]
    if pos != "All Positions":
        pool = pool[pool["pos_group"] == pos]
    if stat_col == "sports_ovr" and "sports_ovr" not in pool.columns:
        pool["sports_ovr"] = np.clip(74.0 + 8.0 * (pool["impact_rating"].fillna(50.0) - 50.0) / 15.0, 55.0, 99.0)
    leaders = pool.sort_values(stat_col, ascending=False).head(5)
    if leaders.empty:
        st.html(almanac_callout_html("No Leaders", "No qualifying players match this filter.", tone="alert"))
        return

    title = f"{yr} {comp if comp != 'Both' else 'SR & NPC'} · Top 5 {pos}"
    sub = f"Ranked by {stat_lbl} · Min {min_mins} mins · Era-Adjusted Gold Archive"
    png = render_top5_card(leaders, title, sub, stat_label=stat_lbl, stat_col=stat_col, highlight_player_id=row["player_id"], aspect=aspect)
    names = "\n".join(f"{i + 1}. {r['player_name']} ({r['team_name']})" for i, (_, r) in enumerate(leaders.iterrows()))
    cap = f"{title}\n{sub}\n\n{names}\n\n#SuperRugby #NPC #RugbyAnalytics #NZRugby"
    _render_preview(png, title, f"top5_{yr}_{_slug(pos)}_{aspect}.png", cap, aspect, "t5")


def tab_social_studio(
    df: pd.DataFrame,
    feat_df: pd.DataFrame,
    role_df: pd.DataFrame,
    directory: pd.DataFrame,
    min_mins: int,
    row: pd.Series | None = None,
) -> None:
    st.subheader("Social Card Studio (Silver Fern Almanac Export)")
    st.caption("Generates 1080x1350 Portrait and 1080x1920 IG Story PNG graphics from Gold marts.")

    if row is None:
        row = _resolve_active_row(df, directory)

    c_mode, c_asp = st.columns([2.2, 1.2])
    mode = c_mode.selectbox("Story Template", TEMPLATES, key="soc_mode")
    asp_lbl = c_asp.radio("Format", ["Portrait (1080x1350)", "IG Story (1080x1920)"], horizontal=True, key="soc_aspect")
    aspect = "story" if "1080x1920" in asp_lbl else "portrait"

    if mode == "Top 5 Leaderboard":
        _render_top5_mode(df, row, min_mins, aspect)
        return

    dossier = scout_summary(df, feat_df, role_df, row, min_mins)
    honours, combos = honours_and_combos(df, row, min_mins)
    records = first_since_records(df, row, min_mins)
    m = extract_ovr_metrics(row, dossier)
    slug_p = _slug(row["player_name"])

    if mode == "Spotlight (The Hook)":
        png = render_spotlight_card(row, dossier, honours, records, aspect=aspect)
        hook = strongest_hook(row, dossier, honours, records, combos)
        bullets = "\n".join(f"- {s['label']}: {s['value']:.2f}/80 ({s['pct']:.0f}th %ile)" for s in dossier["strengths"][:3])
        cap = (
            f"{row['player_name']} ({int(row['year'])} {row['team_name']}) · OVR {m['ovr']:.0f} ({m['all_time_pct']:.0f}th All-Time)\n"
            f"{hook}\n\n{bullets}\n\n#SuperRugby #NPC #RugbyAnalytics #NZRugby"
        )
        _render_preview(png, f"{row['player_name']} {season_label(row)}", f"{slug_p}_{int(row['year'])}_spotlight_{aspect}.png", cap, aspect, "spot")
        return

    if mode == "Breakout (Last Year vs This Year)":
        prev = _prior_season_row(df, row)
        if prev is None:
            st.html(almanac_callout_html("No Prior Season", f"No earlier season found for {row['player_name']}. Pick a player with >=2 seasons.", tone="alert"))
            return
        jumps = breakout_stat_jumps(prev, row, limit=7 if aspect == "story" else 5)
        png = render_breakout_card(row, prev, dossier, stat_jumps=jumps, aspect=aspect)
        pm = extract_ovr_metrics(prev)
        top_j = "\n".join(f"- {lbl}: {v0:.2f} -> {v1:.2f}/80 ({d:+.2f})" for lbl, v0, v1, d in jumps[:3])
        cap = (
            f"BREAKOUT WATCH: {row['player_name']} ({int(prev['year'])} -> {int(row['year'])})\n"
            f"Sports OVR {pm['ovr']:.0f} -> {m['ovr']:.0f} | Per-80 {pm['per80']:.0f} -> {m['per80']:.0f}\n\n{top_j}\n\n#SuperRugby #NPC #RugbyAnalytics"
        )
        _render_preview(png, f"{row['player_name']} Breakout", f"{slug_p}_{int(row['year'])}_breakout_{aspect}.png", cap, aspect, "brk")
        return

    if mode == "Only One (Rare Combo / First-Since)":
        png = render_only_one_card(row, dossier, records, combos=combos, aspect=aspect)
        hook = strongest_hook(row, dossier, pd.DataFrame(), records, combos=combos)
        cap = (
            f"ONLY ONE: {row['player_name']} ({int(row['year'])} {row['competition']})\n"
            f"{hook}\nSports OVR {m['ovr']:.0f} · {m['sample']}\n\n#SuperRugby #NPC #RugbyAnalytics"
        )
        _render_preview(png, f"{row['player_name']} Only One", f"{slug_p}_{int(row['year'])}_only_one_{aspect}.png", cap, aspect, "only")
        return

    vec = target_vector(df, feat_df, [row["row_id"]], SIMILARITY_CORE_FEATURES)
    twins = find_similar(
        df, feat_df, vec, row["pos_group"], unit=row["unit"], exclude_player=row["player_id"],
        comp="Both", min_mins=max(min_mins, 300), scope_mode="Fluid Cluster", body_weight=0.20, top_n=10,
    )
    if twins.empty:
        st.html(almanac_callout_html("No Match Found", "No qualifying comparison twin found for this season.", tone="alert"))
        return
    options = {r["row_id"]: f"{r['Player']} ({r['Season']} {r['Comp']} - {r['Match Strength']} {r['Similarity %']}%)" for _, r in twins.iterrows()}
    picked_rid = st.selectbox("Compare against", list(options), format_func=options.get, key=f"soc_twin_{row['row_id']}")
    twin_meta = twins[twins["row_id"] == picked_rid].iloc[0]
    other = df[df["row_id"] == picked_rid].iloc[0]
    ra = {r["stat"]: r for r in scouting_rows(df, row, "Position", min_mins)}
    rb = {r["stat"]: r for r in scouting_rows(df, other, "Position", min_mins)}
    shared = [(ra[s]["label"], rb[s]["value"], rb[s]["pct"], ra[s]["value"], ra[s]["pct"]) for s in SIMILARITY_CORE_FEATURES if s in ra and s in rb]
    png_split = render_then_vs_now_card(other, row, twin_meta["Match Strength"], float(twin_meta["Similarity %"]), shared, aspect=aspect)
    cap = (
        f"THEN vs NOW: {other['player_name']} ({int(other['year'])}) vs {row['player_name']} ({int(row['year'])})\n"
        f"{twin_meta['Match Strength']} ({twin_meta['Similarity %']}% similarity)\n\n#SuperRugby #NPC #RugbyAnalytics"
    )
    _render_preview(png_split, f"{other['player_name']} vs {row['player_name']}", f"{_slug(other['player_name'])}_vs_{slug_p}_{aspect}.png", cap, aspect, "tvn")
