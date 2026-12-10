"""Tab 8: Loose Forward Role Archetypes & Legend Replacement Finder."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from rugby_platform.analytics import find_similar, short_arch, target_vector
from rugby_platform.config import ARCHETYPES, LEGENDS, MODERN_START_YEAR, SIMILARITY_CORE_FEATURES
from ui.tables import season_label, show_table


def tab_legends(
    df: pd.DataFrame, feat_df: pd.DataFrame, arch: pd.DataFrame, directory: pd.DataFrame, min_mins: int
) -> None:
    st.subheader("Loose forward roles by season")
    c1, c2 = st.columns(2)
    comp = c1.selectbox("Competition", ["Super Rugby", "NPC"], key="arch_comp")
    years = sorted(df[df["competition"] == comp]["year"].unique(), reverse=True)
    if years:
        year = c2.selectbox("Season", years, key="arch_yr")
        rows = df[
            (df["competition"] == comp)
            & (df["year"] == year)
            & (df["pos_group"] == "Loose Forward")
            & (df["minutes_played_total"] >= min_mins)
        ]
        table = rows[["player_name", "team_name", "minutes_played_total"]].join(arch)
        view = pd.DataFrame({
            "Player": table["player_name"],
            "Team": table["team_name"],
            "Mins": table["minutes_played_total"].astype(int),
            "Primary Role": table["primary"].map(short_arch),
            "Secondary Role": table["secondary"].map(short_arch),
        })
        for name in ARCHETYPES:
            view[short_arch(name) + " %"] = table[name].round(0)
        show_table(view.sort_values(["Primary Role", "Player"]), height=380)

    st.markdown("---")
    st.subheader("Legend replacement finder")
    c1, c2, c3 = st.columns([1.6, 1.2, 1.1])
    preset = c1.selectbox("Blueprint", list(LEGENDS) + ["Custom player"], key="leg_preset")
    first, last = int(df["year"].min()), int(df["year"].max())
    lo, hi = c2.slider("Search seasons", first, last, (max(first, MODERN_START_YEAR), last), key="leg_years")
    scope = c3.selectbox("Search in", ["Super Rugby", "NPC", "Both"], key="leg_scope")

    if preset == "Custom player":
        c1, c2 = st.columns([2, 2])
        pick = c1.selectbox("Player", directory["label"].tolist(), key="leg_player")
        pid = directory.loc[directory["label"] == pick, "player_id"].iloc[0]
        career = df[df["player_id"] == pid].sort_values("year", ascending=False)
        names = {r["row_id"]: season_label(r) for _, r in career.iterrows()}
        chosen = c2.multiselect(
            "Seasons to blend", career["row_id"].tolist(), default=career["row_id"].tolist()[:1],
            format_func=names.get, key=f"leg_seasons_{pid}",
        )
        weights, blueprint_name, pos = None, pick.split(" · ")[0], career["pos_group"].iloc[0] if len(career) else "Loose Forward"
    else:
        legend, seasons, weights = LEGENDS[preset]
        rows = df[(df["player_name"] == legend) & (df["competition"] == "Super Rugby") & df["year"].isin(seasons)]
        chosen, blueprint_name, pos = rows["row_id"].tolist(), legend, "Loose Forward"
        pid = rows["player_id"].iloc[0] if len(rows) else None
        if len(rows):
            st.caption(f"Blueprint seasons loaded: {', '.join(str(y) for y in sorted(rows['year']))}, averaged by minutes.")
    if not chosen:
        st.info("That blueprint's seasons aren't loaded.")
        return
    vec = target_vector(df, feat_df, chosen, SIMILARITY_CORE_FEATURES)
    results = find_similar(
        df, feat_df, vec, pos, exclude_player=pid, comp=None if scope == "Both" else scope,
        min_mins=min_mins, year_range=(lo, hi), p80_weight=0.85, custom_weights=weights, top_n=20,
    )
    if results.empty:
        st.warning("No qualifying seasons in that window.")
        return
    roles = pd.Series(df.index, index=df["row_id"])
    results.insert(
        3, "Primary Role", [short_arch(arch.loc[roles[r], "primary"]) if roles[r] in arch.index else "" for r in results["row_id"]]
    )
    st.markdown(f"##### Closest to {blueprint_name}")
    show_table(results.drop(columns=["row_id", "Position"]), height=500)
