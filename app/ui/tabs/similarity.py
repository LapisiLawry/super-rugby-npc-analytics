"""Tab 3: Cross-Era & Fluid Similarity (Body Type, Age, Shape vs Level, Cross-Comp)."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from rugby_platform.analytics import best_by_era, find_similar, target_vector
from rugby_platform.config import (
    DEFAULT_FLUID_CLUSTER,
    FLUID_CLUSTERS,
    MODERN_START_YEAR,
    SIMILARITY_CORE_FEATURES,
    SIMILARITY_MODERN_FEATURES,
)
from ui.tables import season_label, show_table
from ui.tabs.player_lookup import season_options


def tab_similarity(df: pd.DataFrame, feat_df: pd.DataFrame, directory: pd.DataFrame, min_mins: int) -> None:
    st.subheader("Cross-Era & Fluid Similarity Engine")
    st.caption(
        "Compare players across competitions (NPC <-> Super Rugby), fluid position clusters (10/15 playmakers, back three), "
        "physical frame (height + weight), and age windows."
    )

    labels = directory["label"].tolist()
    default_idx = directory.index[directory["player_name"] == "Hunter Rice"]
    c1, c2 = st.columns([2.2, 1.4])
    pick = c1.selectbox("Target player", labels, index=int(default_idx[0]) if len(default_idx) else 0, key="sim_player")
    pid = directory.loc[directory["label"] == pick, "player_id"].iloc[0]
    opts, names = season_options(df, pid)
    rid = c2.selectbox("Target season", opts, format_func=names.get, key=f"sim_season_{pid}")
    row = df[df["row_id"] == rid].iloc[0]

    c1, c2, c3, c4 = st.columns([1.3, 1.4, 1.1, 1.2])
    comp_scope = c1.selectbox("Search competition", ["Both", "Super Rugby", "NPC"], index=0, key="sim_comp")
    scope_mode = c2.selectbox(
        "Position scope",
        ["Fluid Cluster", "Exact Role", "Unit (All Backs/Forwards)", "Whole Competition"],
        index=0,
        key="sim_scope",
    )
    cluster_name = None
    if scope_mode == "Fluid Cluster":
        default_cl = DEFAULT_FLUID_CLUSTER.get(row["pos_group"], list(FLUID_CLUSTERS)[0])
        cluster_opts = list(FLUID_CLUSTERS)
        cluster_name = c3.selectbox("Fluid cluster", cluster_opts, index=cluster_opts.index(default_cl), key="sim_cluster")
    else:
        c3.selectbox("Fluid cluster", ["N/A"], disabled=True, key="sim_cluster_off")

    match_mode = c4.radio("Match mode", ["Plays like & as well as", "Plays like (shape only)"], key="sim_style")
    style_only = match_mode.startswith("Plays like (")

    c1, c2, c3, c4 = st.columns([1.3, 1.1, 1.1, 1.2])
    can_modern = row["year"] >= MODERN_START_YEAR
    stat_set = c1.radio("Stats", ["All eras (14 core)", "2023+ modern (22)"], disabled=not can_modern, key="sim_stats")
    modern = can_modern and stat_set.startswith("2023")
    body_weight = c2.slider("Body type weight", 0.0, 0.40, 0.20, 0.05, key="sim_body")
    cand_mins = c3.slider("Min candidate mins", 200, 800, max(min_mins, 400), 50, key="sim_cmins")
    max_age = c4.slider("Max candidate age", 20, 40, 40, 1, key="sim_age", help="Filter for young prospects (e.g. <= 23).")

    c1, c2, c3 = st.columns(3)
    distinct = c1.checkbox("Best season per player", value=True, key="sim_distinct")
    include_self = c2.checkbox("Include his other seasons", value=False, key="sim_self")
    p80_weight = c3.slider("Per-80 weight (rest is totals)", 0.5, 1.0, 0.8, 0.05, key="sim_p80w")

    vec = target_vector(df, feat_df, [row["row_id"]], SIMILARITY_CORE_FEATURES + SIMILARITY_MODERN_FEATURES)
    args = dict(
        unit=row["unit"],
        exclude_player=None if include_self else row["player_id"],
        comp=comp_scope,
        min_mins=cand_mins,
        scope_mode=scope_mode,
        custom_cluster=cluster_name,
        age_range=(16.0, float(max_age)) if max_age < 40 else None,
        modern_only=modern,
        p80_weight=p80_weight,
        body_weight=body_weight,
        style_only=style_only,
        one_per_player=distinct,
    )
    matches = find_similar(df, feat_df, vec, row["pos_group"], top_n=26, **args)
    if include_self and not matches.empty:
        matches = matches[matches["row_id"] != row["row_id"]].head(25)
    if matches.empty:
        st.warning("No qualifying matches found. Try widening the min minutes or age filter.")
        return

    if not modern:
        st.markdown(f"##### Best {season_label(row)} matches in each era")
        eras = best_by_era(df, feat_df, vec, row["pos_group"], **args)
        if include_self and not eras.empty:
            eras = eras[eras["row_id"] != row["row_id"]]
        cols = ["Era", "Player", "Season", "Comp", "Team", "Position", "Frame", "Sample", "Match Strength", "Similarity %", "Closest On (Them vs Target: per 80, percentile)"]
        show_table(eras[cols] if not eras.empty else eras)

    st.markdown("##### Overall closest matches")
    show_table(matches.drop(columns=["row_id"]).head(25), height=500)
    st.caption(
        "Scores reflect both statistical profile and physical frame (height + weight). "
        "Match Strength bands calibrate compressed percentages against the candidate pool."
    )
