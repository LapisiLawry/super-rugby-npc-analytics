"""Tab: Ones To Watch XV (Interactive 1-15 Pitch, Top 10, 3-Tier Prospect Ladder & Verdict Card)."""

from __future__ import annotations

import html

import pandas as pd
import streamlit as st

from rugby_platform.analytics import XV_POSITIONS, build_otw_board, build_scout_narrative, scout_summary
from rugby_platform.pipeline.jersey_history import player_jersey_summary
from ui.otw_card import DIAMOND, PITCH_CSS, PRODIGY, otw_player_card_html
from ui.theme import FONT_MONO, HAIRLINE, INK, MUTED, OCHRE, POUNAMU, SURFACE, almanac_callout_html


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


def pitch_summary_html(jersey_meta: dict, top_list: list[dict], otw_list: list[dict]) -> str:
    """Compact Almanac summary strip beneath the XV pitch showing tier & Freak counts."""
    pr_n = sum(1 for p in otw_list if p.get("otw_tier") == "Prodigy")
    rs_n = sum(1 for p in otw_list if p.get("otw_tier") == "Rising Star")
    dm_n = sum(1 for p in otw_list if p.get("otw_tier") == "Diamond Prospect")
    otw_n = sum(1 for p in otw_list if p.get("otw_tier") == "One To Watch")
    frk_n = len({p["player_id"] for p in top_list + otw_list if p.get("freak_tag")})
    return (
        f"<div style='background:{SURFACE};border:1px solid {HAIRLINE};border-top:2px solid {INK};padding:12px 14px;margin-top:10px'>"
        f"<div style='font-size:10px;font-weight:700;letter-spacing:.08em;text-transform:uppercase;color:{MUTED};margin-bottom:6px'>"
        f"Jersey Depth Snapshot · {html.escape(jersey_meta['label'])}</div>"
        f"<div style='display:grid;grid-template-columns:repeat(5,1fr);gap:6px;font-family:{FONT_MONO};font-size:11px'>"
        f"<div><b style='font-size:17px;color:{PRODIGY}'>{pr_n}</b><br><span style='color:{MUTED};font-size:9.5px'>👑 PRODIGY</span></div>"
        f"<div><b style='font-size:17px;color:{OCHRE}'>{rs_n}</b><br><span style='color:{MUTED};font-size:9.5px'>⭐ TOP 25%</span></div>"
        f"<div><b style='font-size:17px;color:{DIAMOND}'>{dm_n}</b><br><span style='color:{MUTED};font-size:9.5px'>💎 DIAMOND</span></div>"
        f"<div><b style='font-size:17px;color:{POUNAMU}'>{otw_n}</b><br><span style='color:{MUTED};font-size:9.5px'>OTW</span></div>"
        f"<div><b style='font-size:17px;color:{INK}'>{frk_n}</b><br><span style='color:{MUTED};font-size:9.5px'>★ FREAKS</span></div>"
        f"</div></div>"
    )


def _tier_prefix(tier: str, prefix: str, idx: int) -> str:
    slug = "prodigy" if tier == "Prodigy" else "rising" if tier == "Rising Star" else "diamond" if tier == "Diamond Prospect" else "otw"
    return f"tier_{slug}_{prefix}_{idx}"


@st.cache_data(show_spinner="Scouting Ones To Watch XV...")
def _cached_otw_board(
    _df: pd.DataFrame, _feat_df: pd.DataFrame, _role_df: pd.DataFrame, _arch: pd.DataFrame, _jersey_df: pd.DataFrame | None,
    comp: str, year: int, jersey: int, min_mins: int, sig: str,
) -> dict:
    return build_otw_board(
        _df, _feat_df, _role_df, _arch, competition=comp, year=year, jersey=jersey, min_mins=min_mins, top_n=10, jersey_df=_jersey_df
    )


def tab_ones_to_watch(
    df: pd.DataFrame, feat_df: pd.DataFrame, role_df: pd.DataFrame, arch: pd.DataFrame,
    directory: pd.DataFrame, min_mins: int, dossier_page: object | None = None, jersey_df: pd.DataFrame | None = None,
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
            "👑 Prodigy = Top 25% + U24 Diamond · ⭐ Top 25% (<=24.5y) · 💎 Diamond = U24, 3+ signals (>=250m, P80>=50, max 3) · Green = OTW."
        )

    sig = f"{len(df)}:{comp}:{year}:{active_jersey}:{min_mins}:v7:{0 if jersey_df is None else len(jersey_df)}"
    board = _cached_otw_board(df, feat_df, role_df, arch, jersey_df, comp, year, active_jersey, min_mins, sig)
    top_list, otw_list = board["top_performers"], board["ones_to_watch"]
    if board["pool_note"]:
        st.caption(board["pool_note"])

    col_pitch, col_lists, col_card = st.columns([1.30, 1.12, 1.28], gap="medium")

    with col_pitch:
        st.markdown("##### XV Pitch Map")
        render_xv_pitch(active_jersey, key_prefix="otw_pos", state_key="otw_jersey", sel_key="otw_selected_row_id")
        st.html(pitch_summary_html(jmeta, top_list, otw_list))

    all_rids = {p["row_id"] for p in top_list} | {p["row_id"] for p in otw_list}
    selected_rid = st.session_state.get("otw_selected_row_id")
    if selected_rid not in all_rids:
        selected_rid = otw_list[0]["row_id"] if otw_list else (top_list[0]["row_id"] if top_list else None)
        st.session_state["otw_selected_row_id"] = selected_rid

    with col_lists:
        rs_cut, qual_n = board.get("rs_cutoff", 0), board.get("qual_pool_n", 0)
        st.caption(
            f"👑 Prodigy · ⭐ Top {rs_cut} of {qual_n} · 💎 U24 Diamond (3+ sigs, >=250m, P80>=50, max 3) · Green = OTW · ★ Freak"
        )
        with st.container(key="otw-lists-otw"):
            st.markdown(f"##### Top 10 Performers (Min {min_mins}m)")
            if not top_list:
                st.caption("No qualified performers in this jersey filter.")
            for idx, item in enumerate(top_list):
                star = " ★" if item.get("freak_tag") else ""
                tier = item.get("otw_tier", "")
                tag_txt = " · 👑 PRODIGY" if tier == "Prodigy" else (" · ⭐" if tier == "Rising Star" else (" · 💎" if tier == "Diamond Prospect" else (" · OTW" if tier else "")))
                imp = float(item.get("impact_rating", 50.0) or 50.0)
                raw_ovr = item.get("sports_ovr")
                ovr = float(raw_ovr) if pd.notna(raw_ovr) else float(max(55.0, min(99.0, 74.0 + 8.0 * (imp - 50.0) / 15.0)))
                lbl = f"#{item['rank']} {item['player_name']}{star} · {item['team_name']} · OVR {ovr:.0f}{tag_txt}"
                box_key = _tier_prefix(tier, "top", idx) if tier else f"top_plain_{idx}"
                with st.container(key=box_key):
                    if st.button(
                        lbl, key=f"otw_top_{item['row_id']}",
                        type="primary" if item["row_id"] == selected_rid else "secondary", width="stretch",
                    ):
                        st.session_state["otw_selected_row_id"] = item["row_id"]
                        st.rerun()

            st.markdown("##### Ones To Watch (Prospect Pool)")
            if not otw_list:
                st.caption("No emerging OTW prospects met criteria in this pool.")
            for idx, item in enumerate(otw_list):
                age_txt = f"{item['age']:.0f}y" if item.get("age") is not None else "-"
                tier = item.get("otw_tier", "One To Watch")
                prefix = "👑 " if tier == "Prodigy" else ("⭐ " if tier == "Rising Star" else ("💎 " if tier == "Diamond Prospect" else ""))
                lbl = (
                    f"{prefix}{item['player_name']} ({age_txt}, {item['minutes']}m) · "
                    f"{item.get('signal_count', 0)}/{item.get('signal_total', 5)} signals · P80 {item['rating_per80']:.0f}"
                )
                with st.container(key=_tier_prefix(tier, "otw", idx)):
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
        jsplit = (otw_meta or {}).get("jersey_split") or next((p.get("jersey_split", "") for p in top_list if p["row_id"] == selected_rid), "") or player_jersey_summary(jersey_df, str(row["row_id"]))
        dossier = scout_summary(df, feat_df, role_df, row, min_mins)
        narrative = build_scout_narrative(row, dossier, otw_meta)
        st.html(otw_player_card_html(df, row, dossier, narrative, otw_meta, jersey_split=jsplit))
        if st.button("Open Full Scout Dossier", key="otw_open_dossier", width="stretch"):
            st.session_state["otw_jump_row_id"] = row["row_id"]
            st.session_state["active_row_id"] = row["row_id"]
            if dossier_page is not None:
                st.switch_page(dossier_page)
