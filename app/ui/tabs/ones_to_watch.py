"""Tab: Ones To Watch XV (Interactive 1-15 Rugby Pitch, Top Performers, Dual TOP+OTW & Verdict Card)."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from rugby_platform.analytics import XV_POSITIONS, build_otw_board, build_scout_narrative, scout_summary
from ui.otw_card import PITCH_CSS, otw_player_card_html
from ui.theme import almanac_callout_html


def _pitch_row(
    cols_spec: list[float], jerseys: list[int], active: int, key_prefix: str, state_key: str, sel_key: str
) -> None:
    cols = st.columns(cols_spec, gap="small")
    idx = 0
    for j in jerseys:
        while cols_spec[idx] < 0.8:
            idx += 1
        meta = XV_POSITIONS[j]
        with cols[idx]:
            if st.button(
                f"{j} {meta['code']}",
                key=f"{key_prefix}_{j}",
                type="primary" if active == j else "secondary",
                width="stretch",
                help=meta["label"],
            ):
                st.session_state[state_key] = j
                st.session_state[sel_key] = None
                st.rerun()
        idx += 1


def render_xv_pitch(active_jersey: int, key_prefix: str, state_key: str, sel_key: str) -> None:
    """Render the shared enlarged 1-15 Rugby XV interactive pitch selector."""
    with st.container(key=f"rugby-pitch-{key_prefix}"):
        _pitch_row([1.0, 1.0, 1.0], [1, 2, 3], active_jersey, key_prefix, state_key, sel_key)
        _pitch_row([0.45, 1.0, 1.0, 0.45], [4, 5], active_jersey, key_prefix, state_key, sel_key)
        _pitch_row([1.0, 1.0, 1.0], [6, 8, 7], active_jersey, key_prefix, state_key, sel_key)
        _pitch_row([0.28, 1.0, 0.25, 1.0, 0.28], [9, 10], active_jersey, key_prefix, state_key, sel_key)
        _pitch_row([0.28, 1.0, 0.25, 1.0, 0.28], [12, 13], active_jersey, key_prefix, state_key, sel_key)
        _pitch_row([1.0, 1.0, 1.0], [11, 15, 14], active_jersey, key_prefix, state_key, sel_key)


@st.cache_data(show_spinner="Scouting Ones To Watch XV...")
def _cached_otw_board(
    _df: pd.DataFrame, _feat_df: pd.DataFrame, _role_df: pd.DataFrame, _arch: pd.DataFrame,
    comp: str, year: int, jersey: int, min_mins: int, sig: str,
) -> dict:
    return build_otw_board(
        _df, _feat_df, _role_df, _arch, competition=comp, year=year, jersey=jersey, min_mins=min_mins, top_n=8
    )


def tab_ones_to_watch(
    df: pd.DataFrame, feat_df: pd.DataFrame, role_df: pd.DataFrame, arch: pd.DataFrame,
    directory: pd.DataFrame, min_mins: int, dossier_page: object | None = None,
) -> None:
    st.html(PITCH_CSS)
    st.subheader("Ones To Watch XV")

    years = sorted(df["year"].dropna().astype(int).unique().tolist(), reverse=True)
    c_comp, c_yr, c_info = st.columns([1.4, 0.9, 2.5], vertical_alignment="bottom")
    comp = c_comp.selectbox("Competition", ["Super Rugby", "NPC", "Both"], index=0, key="otw_comp")
    year = c_yr.selectbox("Season", years, index=0, key="otw_year")

    active_jersey = int(st.session_state.get("otw_jersey", 8))
    jmeta = XV_POSITIONS[active_jersey]
    with c_info:
        st.caption(
            f"Selected jersey: **#{active_jersey} {jmeta['label']}** ({year} {comp}). "
            "Gold border marks Dual Top Performer + OTW (e.g. Siale Lauaki, Tahlor Cahill)."
        )

    sig = f"{len(df)}:{comp}:{year}:{active_jersey}:{min_mins}"
    board = _cached_otw_board(df, feat_df, role_df, arch, comp, year, active_jersey, min_mins, sig)
    top_list, otw_list = board["top_performers"], board["ones_to_watch"]
    if board["pool_note"]:
        st.caption(board["pool_note"])

    col_pitch, col_lists, col_card = st.columns([1.30, 1.12, 1.28], gap="medium")

    with col_pitch:
        st.markdown("##### XV Pitch Map")
        render_xv_pitch(active_jersey, key_prefix="otw_pos", state_key="otw_jersey", sel_key="otw_selected_row_id")

    all_rids = {p["row_id"] for p in top_list} | {p["row_id"] for p in otw_list}
    selected_rid = st.session_state.get("otw_selected_row_id")
    if selected_rid not in all_rids:
        selected_rid = otw_list[0]["row_id"] if otw_list else (top_list[0]["row_id"] if top_list else None)
        st.session_state["otw_selected_row_id"] = selected_rid

    with col_lists:
        st.caption("Gold bar = Top Performer + OTW · Green bar = Rising OTW · ★ = Statistical Freak")
        with st.container(key="otw-lists-otw"):
            st.markdown(f"##### Top Performers (Min {min_mins}m)")
            if not top_list:
                st.caption("No qualified performers in this jersey filter.")
            for idx, item in enumerate(top_list):
                star = " ★" if item.get("freak_tag") else ""
                dual_txt = " · TOP+OTW" if item.get("is_dual") else ""
                imp = float(item.get("impact_rating", 50.0) or 50.0)
                raw_ovr = item.get("sports_ovr")
                ovr = float(raw_ovr) if pd.notna(raw_ovr) else float(max(55.0, min(99.0, 74.0 + 8.0 * (imp - 50.0) / 15.0)))
                lbl = f"#{item['rank']} {item['player_name']}{star} · {item['team_name']} · OVR {ovr:.0f}{dual_txt}"
                box_key = f"dual_top_{idx}" if item.get("is_dual") else f"top_plain_{idx}"
                with st.container(key=box_key):
                    if st.button(
                        lbl, key=f"otw_top_{item['row_id']}",
                        type="primary" if item["row_id"] == selected_rid else "secondary", width="stretch",
                    ):
                        st.session_state["otw_selected_row_id"] = item["row_id"]
                        st.rerun()

            st.markdown("##### Ones To Watch (Upside / Dual / Low-Min)")
            if not otw_list:
                st.caption("No emerging OTW prospects met criteria in this pool.")
            for idx, item in enumerate(otw_list):
                age_txt = f"{item['age']:.0f}y" if item.get("age") is not None else "-"
                prefix = "TOP+OTW · " if item.get("is_dual") else ""
                lbl = (
                    f"{item['player_name']} ({age_txt}, {item['minutes']}m) · "
                    f"{prefix}{item['otw_reason']} · P80 {item['rating_per80']:.0f}"
                )
                box_key = f"dual_otw_{idx}" if item.get("is_dual") else f"otw_pure_{idx}"
                with st.container(key=box_key):
                    if st.button(
                        lbl, key=f"otw_pros_{item['row_id']}",
                        type="primary" if item["row_id"] == selected_rid else "secondary", width="stretch",
                    ):
                        st.session_state["otw_selected_row_id"] = item["row_id"]
                        st.rerun()

    with col_card:
        st.markdown("##### Scout Spotlight Card")
        if not selected_rid:
            st.html(almanac_callout_html("No Players", "Select another season or competition to view prospects.", tone="alert"))
            return
        row = df[df["row_id"] == selected_rid].iloc[0]
        otw_meta = next((p for p in otw_list if p["row_id"] == selected_rid), None)
        dossier = scout_summary(df, feat_df, role_df, row, min_mins)
        narrative = build_scout_narrative(row, dossier, otw_meta)
        st.html(otw_player_card_html(df, row, dossier, narrative, otw_meta))
        if st.button("Open Full Scout Dossier", key="otw_open_dossier", width="stretch"):
            st.session_state["otw_jump_row_id"] = row["row_id"]
            st.session_state["active_row_id"] = row["row_id"]
            if dossier_page is not None:
                st.switch_page(dossier_page)
