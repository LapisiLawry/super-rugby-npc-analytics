"""Tab: Universal Roles Explorer & All-Position Legend Blueprints."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from rugby_platform.analytics import find_similar, radar_percentile, short_arch, target_vector
from rugby_platform.config import (
    ARCHETYPES,
    LEGENDS,
    MODERN_START_YEAR,
    RADAR_STATS,
    SIMILARITY_CORE_FEATURES,
    STAT_LABELS,
)
from ui.charts import radar_figure
from ui.tables import season_label, show_chart, show_table
from ui.theme import ALERT, club_colour


def _legend_radar(df: pd.DataFrame, ref_row: pd.Series, heir_row: pd.Series, legend_label: str, min_mins: int) -> None:
    stats = RADAR_STATS.get(ref_row["pos_group"], RADAR_STATS["Loose Forward"])
    a, b, spokes = [], [], []
    for stat in stats:
        pa = radar_percentile(df, ref_row, stat, "Position", min_mins)
        pb = radar_percentile(df, heir_row, stat, "Position", min_mins)
        if pd.isna(pa) or pd.isna(pb):
            continue
        a.append(round(pa, 1))
        b.append(round(pb, 1))
        spokes.append(STAT_LABELS.get(stat, stat))
    if len(spokes) < 3:
        st.info("Not enough shared spokes to draw a blueprint radar.")
        return
    ca, cb = club_colour(ref_row["team_name"]), club_colour(heir_row["team_name"])
    show_chart(
        radar_figure(
            [(f"{legend_label} ({int(ref_row['year'])})", a), (f"{heir_row['player_name']} {season_label(heir_row)}", b)],
            spokes,
            colours=[ca, cb if cb != ca else ALERT],
        )
    )


def _render_role_explorer(
    df: pd.DataFrame, arch: pd.DataFrame, role_df: pd.DataFrame | None, min_mins: int, dossier_page: object | None
) -> None:
    st.subheader("Playstyle & Role Explorer (All Positions)")
    c1, c2, c3, c4 = st.columns([1.2, 1.0, 1.3, 1.2], vertical_alignment="bottom")
    comp = c1.selectbox("Competition", ["Super Rugby", "NPC", "Both"], key="arch_comp")
    pool = df if comp == "Both" else df[df["competition"] == comp]
    years = sorted(pool["year"].unique().tolist(), reverse=True)
    if not years:
        return
    year = c2.selectbox("Season", years, key="arch_yr")
    pos_opts = ["All Positions"] + sorted(pool["pos_group"].unique().tolist())
    pos = c3.selectbox("Position Group", pos_opts, key="arch_pos")
    freaks_only = c4.checkbox("Statistical Freaks Only", value=False, key="arch_freaks")

    rows = pool[(pool["year"] == year) & (pool["minutes_played_total"] >= min_mins)].copy()
    if pos != "All Positions":
        rows = rows[rows["pos_group"] == pos]
    if rows.empty:
        st.info("No qualifying players in this filter.")
        return

    if role_df is not None and not role_df.empty:
        joined = rows.join(role_df.reindex(rows.index), rsuffix="_role")
        if freaks_only and "freak_tag" in joined.columns:
            joined = joined[joined["freak_tag"].fillna("") == "Statistical Freak"]
        if joined.empty:
            st.info("No Statistical Freaks matched this slice.")
            return
        ovr_col = "sports_ovr" if "sports_ovr" in joined.columns else "impact_rating"
        view = pd.DataFrame({
            "row_id": joined["row_id"],
            "Player": joined["player_name"],
            "Team": joined["team_name"],
            "Pos": joined["pos_group"],
            "Mins": joined["minutes_played_total"].astype(int),
            "OVR": joined[ovr_col].round(0).astype(int),
            "Player Type": joined.get("player_type_tag", pd.Series("", index=joined.index)).fillna(""),
            "Plays Like": joined.get("plays_like_label", pd.Series("", index=joined.index)).fillna(""),
            "Badge": joined.get("freak_tag", pd.Series("", index=joined.index)).fillna(""),
        })
        if pos == "Loose Forward":
            a_sub = arch.reindex(joined.index)
            view["Primary Archetype"] = a_sub["primary"].map(short_arch).fillna("")
            view["Secondary Archetype"] = a_sub["secondary"].map(short_arch).fillna("")
        view = view.sort_values(["OVR", "Mins"], ascending=[False, False]).reset_index(drop=True)
        disp = view.drop(columns=["row_id"])
        event = show_table(disp, height=340, key="arch_roles_tbl", on_select="rerun", selection_mode="single-row")
        sel = event.selection.rows if hasattr(event, "selection") else []
        if dossier_page is not None and sel:
            picked_rid = str(view.iloc[sel[0]]["row_id"])
            if st.button(f"Open {view.iloc[sel[0]]['Player']} in Scout Dossier", key="arch_open_dossier"):
                st.session_state["otw_jump_row_id"] = picked_rid
                st.session_state["active_row_id"] = picked_rid
                st.switch_page(dossier_page)
        return

    lf_rows = rows[rows["pos_group"] == "Loose Forward"][["player_name", "team_name", "minutes_played_total"]].join(arch)
    view = pd.DataFrame({
        "Player": lf_rows["player_name"], "Team": lf_rows["team_name"],
        "Mins": lf_rows["minutes_played_total"].astype(int),
        "Primary Role": lf_rows["primary"].map(short_arch), "Secondary Role": lf_rows["secondary"].map(short_arch),
    })
    for name in ARCHETYPES:
        view[short_arch(name) + " %"] = lf_rows[name].round(0)
    show_table(view.sort_values(["Primary Role", "Player"]), height=340)


def tab_legends(
    df: pd.DataFrame,
    feat_df: pd.DataFrame,
    arch: pd.DataFrame,
    directory: pd.DataFrame,
    min_mins: int,
    role_df: pd.DataFrame | None = None,
    *,
    dossier_page: object | None = None,
) -> None:
    _render_role_explorer(df, arch, role_df, min_mins, dossier_page)

    st.markdown("---")
    st.subheader("All-Position Legend Blueprint Finder")
    c1, c2, c3 = st.columns([1.8, 1.2, 1.1])
    preset = c1.selectbox("Blueprint", list(LEGENDS) + ["Custom player"], key="leg_preset")
    first, last = int(df["year"].min()), int(df["year"].max())
    lo, hi = c2.slider("Search seasons", first, last, (max(first, MODERN_START_YEAR), last), key="leg_years")
    scope = c3.selectbox("Search in", ["Both", "Super Rugby", "NPC"], key="leg_scope")

    if preset == "Custom player":
        p1, p2 = st.columns([2, 2])
        pick = p1.selectbox("Player", directory["label"].tolist(), key="leg_player")
        pid = directory.loc[directory["label"] == pick, "player_id"].iloc[0]
        career = df[df["player_id"] == pid].sort_values("year", ascending=False)
        names = {r["row_id"]: season_label(r) for _, r in career.iterrows()}
        chosen = p2.multiselect("Seasons to blend", career["row_id"].tolist(), default=career["row_id"].tolist()[:1], format_func=names.get, key=f"leg_seasons_{pid}")
        weights, blueprint_name = None, pick.split(" · ")[0]
        rows = df[df["row_id"].isin(chosen)]
        pos = str(career["pos_group"].iloc[0]) if len(career) else "Loose Forward"
    else:
        legend, seasons, weights = LEGENDS[preset]
        rows = df[(df["player_name"] == legend) & (df["competition"] == "Super Rugby") & df["year"].isin(seasons)]
        chosen, blueprint_name = rows["row_id"].tolist(), legend
        pos = str(rows["pos_group"].iloc[0]) if len(rows) else "Loose Forward"
        pid = rows["player_id"].iloc[0] if len(rows) else None
        if len(rows):
            st.caption(f"Blueprint seasons loaded ({pos}): {', '.join(str(y) for y in sorted(rows['year']))}, weighted by minutes.")

    if not chosen:
        st.info("That blueprint's seasons aren't loaded.")
        return

    vec = target_vector(df, feat_df, chosen, SIMILARITY_CORE_FEATURES)
    results = find_similar(
        df, feat_df, vec, pos, exclude_player=pid, comp=None if scope == "Both" else scope,
        min_mins=min_mins, year_range=(lo, hi), p80_weight=0.85, scope_mode="Fluid Cluster",
        body_weight=0.15, custom_weights=weights, top_n=20,
    )
    if results.empty:
        st.warning("No qualifying seasons in that window.")
        return

    if role_df is not None and not role_df.empty:
        idx_map = pd.Series(df.index, index=df["row_id"])
        tags = [str(role_df.loc[idx_map[r], "player_type_tag"]) if r in idx_map and idx_map[r] in role_df.index else "" for r in results["row_id"]]
        results.insert(3, "Player Type", tags)

    st.markdown(f"##### Closest modern fits to {blueprint_name} (click any row for radar)")
    c_tbl, c_rad = st.columns([1.3, 1.0])
    with c_tbl:
        disp = results.drop(columns=["row_id"]).reset_index(drop=True)
        event = show_table(disp, height=440, key="leg_matches_tbl", on_select="rerun", selection_mode="single-row")
    sel = event.selection.rows if hasattr(event, "selection") else []
    heir_rid = str(results.iloc[sel[0] if sel else 0]["row_id"])
    ref_row = rows.sort_values("minutes_played_total", ascending=False).iloc[0]
    heir_row = df[df["row_id"] == heir_rid].iloc[0]
    with c_rad:
        _legend_radar(df, ref_row, heir_row, blueprint_name, min_mins)
