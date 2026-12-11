"""Tab: Statistical Freaks XV (Click Any Jersey 1-15 to Inspect Only Statistical Freak Seasons)."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from rugby_platform.analytics import (
    XV_POSITIONS,
    build_freaks_board,
    build_scout_narrative,
    scout_summary,
)
from ui.otw_card import PITCH_CSS, otw_player_card_html
from ui.tabs.ones_to_watch import render_xv_pitch
from ui.theme import almanac_callout_html


def tab_freaks_xv(
    df: pd.DataFrame,
    feat_df: pd.DataFrame,
    role_df: pd.DataFrame,
    arch: pd.DataFrame,
    directory: pd.DataFrame,
    min_mins: int,
    dossier_page: object | None = None,
) -> None:
    st.html(PITCH_CSS)
    st.subheader("Statistical Freaks XV")

    years = ["All Seasons"] + sorted(df["year"].dropna().astype(int).unique().tolist(), reverse=True)
    c_comp, c_yr, c_info = st.columns([1.4, 1.0, 2.4], vertical_alignment="bottom")
    comp = c_comp.selectbox("Competition", ["Super Rugby", "NPC", "Both"], index=0, key="frk_comp")
    year = c_yr.selectbox("Season", years, index=0, key="frk_year")

    active_jersey = int(st.session_state.get("frk_jersey", 8))
    jmeta = XV_POSITIONS[active_jersey]
    board = build_freaks_board(df, role_df, arch, competition=comp, year=year, jersey=active_jersey, top_n=12)
    freaks = board["freaks"]
    with c_info:
        st.caption(
            f"Jersey **#{active_jersey} {jmeta['label']}** · **{board['total_freaks']} Statistical Freak** "
            f"seasons in {year} ({comp}). Per-80 dominance qualifiers only."
        )
    if board["pool_note"]:
        st.caption(board["pool_note"])

    col_pitch, col_list, col_card = st.columns([1.30, 1.12, 1.28], gap="medium")

    with col_pitch:
        st.markdown("##### Statistical Freaks Pitch Map")
        render_xv_pitch(active_jersey, key_prefix="frk_pos", state_key="frk_jersey", sel_key="frk_selected_row_id")

    all_rids = {f["row_id"] for f in freaks}
    selected_rid = st.session_state.get("frk_selected_row_id")
    if selected_rid not in all_rids:
        selected_rid = freaks[0]["row_id"] if freaks else None
        st.session_state["frk_selected_row_id"] = selected_rid

    with col_list:
        with st.container(key="otw-lists-frk"):
            st.markdown(f"##### Statistical Freaks Only ({board['total_freaks']})")
            if not freaks:
                st.caption("No Statistical Freak seasons qualified at this jersey in the selected slice. Switch to All Seasons or Both.")
            for idx, item in enumerate(freaks):
                lbl = (
                    f"#{item['rank']} {item['player_name']} · '{str(item['year'])[2:]} {item['team_name']} · "
                    f"OVR {item['sports_ovr']:.0f} ({item['all_time_pos_pct']:.0f}th AT)"
                )
                with st.container(key=f"freak_row_{idx}"):
                    if st.button(
                        lbl,
                        key=f"frk_btn_{item['row_id']}",
                        type="primary" if item["row_id"] == selected_rid else "secondary",
                        width="stretch",
                    ):
                        st.session_state["frk_selected_row_id"] = item["row_id"]
                        st.rerun()

    with col_card:
        st.markdown("##### Freak Spotlight Card")
        if not selected_rid:
            st.html(almanac_callout_html("No Freaks In Filter", "Try 'All Seasons' or 'Both' competitions for historical outliers.", tone="neutral"))
            return
        row = df[df["row_id"] == selected_rid].iloc[0]
        dossier = scout_summary(df, feat_df, role_df, row, min_mins)
        narrative = build_scout_narrative(row, dossier)
        st.html(otw_player_card_html(df, row, dossier, narrative))
        if st.button("Open Full Scout Dossier", key="frk_open_dossier", width="stretch"):
            st.session_state["otw_jump_row_id"] = row["row_id"]
            st.session_state["active_row_id"] = row["row_id"]
            if dossier_page is not None:
                st.switch_page(dossier_page)
