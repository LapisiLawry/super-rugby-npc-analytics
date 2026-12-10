"""Tab 5: Cross-Era Season Similarity."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from rugby_platform.analytics import best_by_era, find_similar, target_vector
from rugby_platform.config import MODERN_START_YEAR, SIMILARITY_CORE_FEATURES, SIMILARITY_MODERN_FEATURES
from ui.tables import season_label, show_table


def tab_similarity(df: pd.DataFrame, feat_df: pd.DataFrame, min_mins: int, row: pd.Series) -> None:
    st.markdown(f"### Closest matches to {row['player_name']} - {season_label(row)}")
    st.caption(
        "Change the player on the Player Lookup tab. Stats are compared to each player's own season and position, so a strong "
        "tackler in 2015 matches a strong tackler in 2026 even though tackle counts have risen."
    )
    c1, c2, c3, c4 = st.columns([1.5, 1, 1, 1.2])
    can_modern = row["year"] >= MODERN_START_YEAR
    mode = c1.radio(
        "Stats to compare",
        ["All eras: shared core stats", "2023+ only: full modern stats"],
        key="sim_mode",
        disabled=not can_modern,
        index=0,
        help="Modern stats don't exist in older seasons, so this needs a 2023+ season and only searches 2023+.",
    )
    modern = can_modern and mode.startswith("2023")
    same_role = c2.checkbox(f"{row['pos_group']}s only", value=True, key="sim_role")
    distinct = c2.checkbox("Best season per player", value=True, key="sim_distinct")
    include_self = c3.checkbox("Include his other seasons", value=False, key="sim_self")
    weight = c4.slider("Per-80 weight (rest is totals)", 0.5, 1.0, 0.8, 0.05, key="sim_weight")

    vec = target_vector(df, feat_df, [row["row_id"]], SIMILARITY_CORE_FEATURES + SIMILARITY_MODERN_FEATURES)
    args = dict(
        exclude_player=None if include_self else row["player_id"],
        comp=row["competition"],
        min_mins=min_mins,
        same_role=same_role,
        modern_only=modern,
        p80_weight=weight,
        one_per_player=distinct,
    )
    matches = find_similar(df, feat_df, vec, row["pos_group"], top_n=26, **args)
    if include_self:
        matches = matches[matches["row_id"] != row["row_id"]].head(25)
    if matches.empty:
        st.warning("No qualifying matches found.")
        return
    if not modern:
        st.markdown("##### Best matches in each era")
        eras = best_by_era(df, feat_df, vec, row["pos_group"], **args)
        if include_self:
            eras = eras[eras["row_id"] != row["row_id"]]
        cols = ["Era", "Player", "Season", "Team", "Similarity %", "Closest On (Them vs Target: per 80, percentile)", "Biggest Gap"]
        show_table(eras[cols] if not eras.empty else eras)
    st.markdown("##### Overall closest")
    show_table(matches.drop(columns=["row_id"]).head(25), height=500)
    st.caption("If a season never recorded a stat, it counts as a typical gap on that stat, never as a zero.")
