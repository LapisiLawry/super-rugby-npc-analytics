"""Tab: Unified Similarity Engine (Season Match & Full Career Modes)."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from rugby_platform.analytics import best_by_era, find_similar, radar_percentile, target_vector
from rugby_platform.config import (
    DEFAULT_FLUID_CLUSTER,
    FLUID_CLUSTERS,
    MODERN_START_YEAR,
    RADAR_STATS,
    SIMILARITY_CORE_FEATURES,
    SIMILARITY_MODERN_FEATURES,
    STAT_LABELS,
)
from ui.charts import radar_figure
from ui.tables import season_label, show_chart, show_table
from ui.tabs.all_time import tab_all_time
from ui.tabs.player_lookup import season_options
from ui.theme import ALERT, club_colour


def _season_radar_compare(
    df: pd.DataFrame, row: pd.Series, other: pd.Series, min_mins: int, studio_page: object | None
) -> None:
    hdr_l, hdr_r = st.columns([3.2, 1.3], vertical_alignment="bottom")
    hdr_l.markdown(f"##### Side-by-Side Radar: {row['player_name']} vs {other['player_name']} ({int(other['year'])})")
    if studio_page is not None and hdr_r.button("Send to Social Card Studio", key="sim_send_studio", width="stretch"):
        st.session_state["active_row_id"] = row["row_id"]
        st.session_state["studio_row_id"] = row["row_id"]
        st.session_state["studio_cmp_row_id"] = other["row_id"]
        st.session_state["studio_template"] = "Then vs Now (Legend / Twin Split)"
        st.switch_page(studio_page)

    stats = RADAR_STATS.get(row["pos_group"], RADAR_STATS["Loose Forward"])
    a, b, spokes, tbl = [], [], [], []
    for stat in stats:
        pa = radar_percentile(df, row, stat, "Position", min_mins)
        pb = radar_percentile(df, other, stat, "Position", min_mins)
        if pd.isna(pa) or pd.isna(pb):
            continue
        a.append(round(pa, 1))
        b.append(round(pb, 1))
        spokes.append(STAT_LABELS.get(stat, stat))
        tbl.append({
            "Stat": STAT_LABELS.get(stat, stat),
            f"{row['player_name']} /80": round(float(row[f"{stat}_p80"]), 2),
            f"{row['player_name']} %": round(pa),
            f"{other['player_name']} /80": round(float(other[f"{stat}_p80"]), 2),
            f"{other['player_name']} %": round(pb),
        })
    if len(spokes) < 3:
        st.info("Insufficient shared recorded stats to draw a comparison radar.")
        return
    ca, cb = club_colour(row["team_name"]), club_colour(other["team_name"])
    c_rad, c_tbl = st.columns([1.05, 1.0])
    with c_rad:
        show_chart(
            radar_figure(
                [(f"{row['player_name']} {season_label(row)}", a), (f"{other['player_name']} {season_label(other)}", b)],
                spokes,
                colours=[ca, cb if cb != ca else ALERT],
            )
        )
    with c_tbl:
        show_table(pd.DataFrame(tbl))


def _render_season_mode(
    df: pd.DataFrame, feat_df: pd.DataFrame, directory: pd.DataFrame, min_mins: int, studio_page: object | None
) -> None:
    labels = directory["label"].tolist()
    active_rid = st.session_state.get("active_row_id")
    if active_rid and active_rid in set(df["row_id"]):
        def_pid = df.loc[df["row_id"] == active_rid, "player_id"].iloc[0]
        def_idx = int(directory.index[directory["player_id"] == def_pid][0])
    else:
        hr = directory.index[directory["player_name"] == "Hunter Rice"]
        def_pid = directory.loc[hr[0], "player_id"] if len(hr) else directory.loc[0, "player_id"]
        def_idx = int(hr[0]) if len(hr) else 0

    c1, c2, c3, c4, c5 = st.columns([2.0, 1.2, 1.0, 1.0, 0.9], vertical_alignment="bottom")
    pick = c1.selectbox("Target player", labels, index=def_idx, key="sim_player")
    pid = directory.loc[directory["label"] == pick, "player_id"].iloc[0]
    opts, names = season_options(df, pid)
    rid_idx = opts.index(active_rid) if (active_rid in opts and pid == def_pid) else 0
    rid = c2.selectbox("Target season", opts, index=rid_idx, format_func=names.get, key=f"sim_season_{pid}")
    row = df[df["row_id"] == rid].iloc[0]
    st.session_state["active_row_id"] = row["row_id"]

    comp_scope = c3.selectbox("Competition Pool", ["Both", "Super Rugby", "NPC"], index=0, key="sim_comp")
    same_age = c4.checkbox("Same Age (+/- 1 yr)", value=False, key="sim_same_age", disabled=pd.isna(row.get("age")))
    with c5.popover("Tune Engine", width="stretch"):
        scope_mode = st.selectbox(
            "Position scope", ["Fluid Cluster", "Exact Role", "Unit (All Backs/Forwards)", "Whole Competition"], index=0, key="sim_scope"
        )
        default_cl = DEFAULT_FLUID_CLUSTER.get(row["pos_group"], list(FLUID_CLUSTERS)[0])
        cluster_opts = list(FLUID_CLUSTERS)
        cluster_name = st.selectbox("Fluid cluster", cluster_opts, index=cluster_opts.index(default_cl), disabled=(scope_mode != "Fluid Cluster"), key="sim_cluster")
        match_mode = st.radio("Match mode", ["Plays like & as well as", "Plays like (shape only)"], key="sim_style")
        can_modern = row["year"] >= MODERN_START_YEAR
        stat_set = st.radio("Stats", ["All eras (14 core)", "2023+ modern (22)"], disabled=not can_modern, key="sim_stats")
        body_weight = st.slider("Body type weight", 0.0, 0.40, 0.20, 0.05, key="sim_body")
        cand_mins = st.slider("Min candidate mins", 200, 800, max(min_mins, 350), 50, key="sim_cmins")
        max_age = st.slider("Max candidate age", 20, 40, 40, 1, key="sim_age")
        distinct = st.checkbox("Best season per player", value=True, key="sim_distinct")
        include_self = st.checkbox("Include his other seasons", value=False, key="sim_self")
        p80_weight = st.slider("Per-80 weight (rest is totals)", 0.5, 1.0, 0.8, 0.05, key="sim_p80w")

    age_rng = None
    if same_age and pd.notna(row.get("age")):
        a0 = float(row["age"])
        age_rng = (max(16.0, a0 - 1.25), a0 + 1.25)
    elif max_age < 40:
        age_rng = (16.0, float(max_age))

    modern = can_modern and stat_set.startswith("2023")
    vec = target_vector(df, feat_df, [row["row_id"]], SIMILARITY_CORE_FEATURES + SIMILARITY_MODERN_FEATURES)
    args = dict(
        unit=row["unit"], exclude_player=None if include_self else row["player_id"], comp=comp_scope,
        min_mins=cand_mins, scope_mode=scope_mode, custom_cluster=cluster_name if scope_mode == "Fluid Cluster" else None,
        age_range=age_rng, modern_only=modern, p80_weight=p80_weight, body_weight=body_weight,
        style_only=match_mode.startswith("Plays like ("), one_per_player=distinct,
    )
    matches = find_similar(df, feat_df, vec, row["pos_group"], top_n=26, **args)
    if include_self and not matches.empty:
        matches = matches[matches["row_id"] != row["row_id"]].head(25)
    if matches.empty:
        st.warning("No qualifying matches found. Try widening the filters inside Tune Engine.")
        return

    if not modern:
        st.markdown(f"##### Best {season_label(row)} matches in each era")
        eras = best_by_era(df, feat_df, vec, row["pos_group"], **args)
        if include_self and not eras.empty:
            eras = eras[eras["row_id"] != row["row_id"]]
        cols = ["Era", "Player", "Season", "Comp", "Team", "Position", "Frame", "Sample", "Match Strength", "Similarity %", "Closest On (Them vs Target: per 80, percentile)"]
        show_table(eras[cols] if not eras.empty else eras)

    st.markdown("##### Closest matches (click any row to view radar & export)")
    disp = matches.drop(columns=["row_id"]).head(25).reset_index(drop=True)
    event = show_table(disp, height=410, key="sim_matches_tbl", on_select="rerun", selection_mode="single-row")
    sel_rows = event.selection.rows if hasattr(event, "selection") else []
    pick_idx = sel_rows[0] if sel_rows else 0
    picked_rid = matches.iloc[pick_idx]["row_id"]
    other = df[df["row_id"] == picked_rid].iloc[0]
    _season_radar_compare(df, row, other, min_mins, studio_page)


def tab_similarity(
    df: pd.DataFrame,
    feat_df: pd.DataFrame,
    directory: pd.DataFrame,
    min_mins: int,
    arch: pd.DataFrame | None = None,
    cache_key: str = "",
    *,
    studio_page: object | None = None,
) -> None:
    st.subheader("Similarity Engine")
    st.caption("Compare seasons or full careers across competitions, fluid position clusters, age windows, and physical frames.")
    mode = st.radio("Engine Mode", ["Season Match", "Full Career"], horizontal=True, key="sim_engine_mode")
    if mode == "Full Career" and arch is not None:
        tab_all_time(df, feat_df, arch, directory, min_mins, cache_key, studio_page=studio_page)
        return
    _render_season_mode(df, feat_df, directory, min_mins, studio_page)
