"""Career-level similarity engine & head-to-head comparison renderer (used inside Similarity Engine)."""

from __future__ import annotations

import html

import pandas as pd
import streamlit as st

from rugby_platform.analytics import (
    CAREER_ERAS,
    CAREER_SECTIONS,
    build_career_table,
    career_rows,
    career_vector,
    find_similar_careers,
    short_arch,
)
from rugby_platform.config import (
    DEFAULT_FLUID_CLUSTER,
    FLUID_CLUSTERS,
    LOWER_IS_BETTER,
    POSITION_PLURALS,
    RADAR_STATS,
    STAT_LABELS,
)
from ui.cards import mirrored_html
from ui.charts import radar_figure
from ui.tables import show_chart, show_table
from ui.theme import ALERT, FONT_MONO, HAIRLINE, INK, MUTED, SURFACE, club_colour


@st.cache_data(show_spinner="Building career profiles...")
def _cached_career_table(
    _df: pd.DataFrame, _feat_df: pd.DataFrame, _arch: pd.DataFrame, scope: str, min_mins: int, signature: str
):
    return build_career_table(_df, _feat_df, _arch, scope, min_mins)


def _career_strip_html(row: pd.Series, role: object) -> str:
    club = club_colour(row.get("team_name"))
    role_txt = f" · {short_arch(role)} ({row[role]:.0f}%)" if isinstance(role, str) else ""
    items = [
        ("Career Span", f"{int(row['first'])}-{int(row['last'])}"),
        ("Seasons", str(int(row["seasons"]))),
        ("Matches", str(int(row["total_games"]))),
        ("Career Mins", f"{int(row['minutes_played_total']):,}"),
    ]
    cells = "".join(
        f"<div style='padding:8px 12px;border-left:1px solid {HAIRLINE}'>"
        f"<div style='font-size:10px;text-transform:uppercase;letter-spacing:.07em;color:{MUTED}'>{k}</div>"
        f"<div style='font-family:{FONT_MONO};font-size:20px;font-weight:600;color:{INK}'>{v}</div></div>"
        for k, v in items
    )
    return (
        f"<div style='background:{SURFACE};border:1px solid {HAIRLINE};border-left:4px solid {club};margin:8px 0 12px'>"
        f"<div style='padding:6px 12px;font-size:11px;color:{MUTED};border-bottom:1px solid {HAIRLINE}'>"
        f"{html.escape(str(row['pos_group']))} · {html.escape(str(row['team_name']))}{html.escape(role_txt)}</div>"
        f"<div style='display:grid;grid-template-columns:repeat(4,1fr)'>{cells}</div></div>"
    )


def _peak_row_id(df: pd.DataFrame, player_id: str, scope: str) -> str | None:
    sub = df[df["player_id"] == player_id]
    if scope != "Both":
        sub = sub[sub["competition"] == scope]
    if sub.empty:
        return None
    col = "sports_ovr" if "sports_ovr" in sub.columns else "impact_rating"
    return str(sub.sort_values([col, "minutes_played_total"], ascending=[False, False]).iloc[0]["row_id"])


def tab_all_time(
    df: pd.DataFrame,
    feat_df: pd.DataFrame,
    arch: pd.DataFrame,
    directory: pd.DataFrame,
    min_mins: int,
    signature: str,
    *,
    studio_page: object | None = None,
) -> None:
    labels = directory["label"].tolist()
    default = directory.index[directory["player_name"] == "Ardie Savea"]
    c1, c2, c3, c4 = st.columns([2.2, 1.0, 1.3, 0.9], vertical_alignment="bottom")
    pick = c1.selectbox("Target Player", labels, index=int(default[0]) if len(default) else 0, key="at_player")
    scope = c2.selectbox("Career Pool", ["Super Rugby", "NPC", "Both"], key="at_scope")
    pos_scope = c3.selectbox("Position Scope", ["Fluid Cluster", "Same Position", "Any Position"], key="at_pos_scope")
    with c4.popover("Tune Engine", width="stretch"):
        floor = st.number_input("Minimum career minutes", 0, 10000, 1500, 100, key="at_floor")
        body_weight = st.slider("Body type weight", 0.0, 0.40, 0.15, 0.05, key="at_body")
        weight = st.slider("Per-80 weight (rest is totals)", 0.5, 1.0, 0.8, 0.05, key="at_weight")

    pid = directory.loc[directory["label"] == pick, "player_id"].iloc[0]
    career, profile = _cached_career_table(df, feat_df, arch, scope, min_mins, signature)
    hit = career.index[career["player_id"] == pid]
    if len(hit) == 0:
        st.warning(f"No {scope} seasons loaded for this player. Try switching Career Pool.")
        return
    position = int(hit[0])
    row = career.iloc[position]
    st.html(_career_strip_html(row, row.get("primary_role")))
    if row["minutes_played_total"] < floor:
        st.warning(f"Under {floor:,} career minutes here, so this career profile is based on a small sample.")

    vec = career_vector(career, profile, position)
    same_role = pos_scope == "Same Position"
    cluster = FLUID_CLUSTERS.get(DEFAULT_FLUID_CLUSTER.get(row["pos_group"], ""), {row["pos_group"]})
    args = dict(exclude=pid, min_career=floor, same_role=same_role, p80_weight=weight, body_weight=body_weight)
    matches = find_similar_careers(career, profile, vec, row["pos_group"], top_n=60, **args)
    if pos_scope == "Fluid Cluster" and not matches.empty:
        pos_map = career.set_index("player_id")["pos_group"].to_dict()
        matches = matches[matches["player_id"].map(pos_map).isin(cluster)]
    matches = matches.head(25)
    if matches.empty:
        st.warning("No qualifying careers. Lower minimum career minutes inside Tune Engine.")
        return

    st.markdown("##### Closest careers from each era")
    era_frames = []
    for label, lo, hi in CAREER_ERAS:
        part = find_similar_careers(career, profile, vec, row["pos_group"], band=(lo, hi), top_n=6, **args)
        if pos_scope == "Fluid Cluster" and not part.empty:
            pos_map = career.set_index("player_id")["pos_group"].to_dict()
            part = part[part["player_id"].map(pos_map).isin(cluster)]
        if not part.empty:
            era_frames.append(part.head(3).assign(Era=label))
    if era_frames:
        eras = pd.concat(era_frames, ignore_index=True)
        cols = ["Era", "Player", "Career", "Team", "Role", "Similarity %", "Closest On (Them vs Target: career per 80, percentile)", "Biggest Gap"]
        show_table(eras[cols])

    st.markdown("##### Overall closest careers (click a row to compare)")
    disp = matches.drop(columns=["player_id"]).reset_index(drop=True)
    event = show_table(disp, height=400, key="at_matches_tbl", on_select="rerun", selection_mode="single-row")
    sel_rows = event.selection.rows if hasattr(event, "selection") else []
    pick_pos = sel_rows[0] if sel_rows else 0
    other_id = str(matches.iloc[pick_pos]["player_id"])
    other_position = int(career.index[career["player_id"] == other_id][0])
    other = career.iloc[other_position]

    hdr_l, hdr_r = st.columns([3.2, 1.3], vertical_alignment="bottom")
    hdr_l.markdown(f"##### Career head-to-head: {row['player_name']} vs {other['player_name']}")
    if studio_page is not None and hdr_r.button("Send Peak Seasons to Social Studio", key="at_send_studio", width="stretch"):
        r_a, r_b = _peak_row_id(df, pid, scope), _peak_row_id(df, other_id, scope)
        if r_a and r_b:
            st.session_state["active_row_id"] = r_a
            st.session_state["studio_row_id"] = r_a
            st.session_state["studio_cmp_row_id"] = r_b
            st.session_state["studio_template"] = "Then vs Now (Legend / Twin Split)"
            st.switch_page(studio_page)

    pool_idx = career.index[
        (career["minutes_played_total"] >= floor) & ((career["pos_group"] == row["pos_group"]) if same_role else True)
    ].tolist()
    group = POSITION_PLURALS.get(row["pos_group"], "players") if same_role else "players"
    rows_a = career_rows(career, profile, position, pool_idx, group)
    rows_b = career_rows(career, profile, other_position, pool_idx, group)
    name_a = f"{row['player_name']} · {int(row['first'])}-{int(row['last'])}"
    name_b = f"{other['player_name']} · {int(other['first'])}-{int(other['last'])}"
    c_radar, c_mirror = st.columns([1.0, 1.25])
    with c_radar:
        spokes = [s for s in RADAR_STATS.get(row["pos_group"], RADAR_STATS["Loose Forward"]) if f"{s}__p80_pct" in profile.columns]
        a_v, b_v, shown = [], [], []
        for stat in spokes:
            pa, pb = profile.iloc[position][f"{stat}__p80_pct"], profile.iloc[other_position][f"{stat}__p80_pct"]
            if pd.isna(pa) or pd.isna(pb):
                continue
            flip = stat in LOWER_IS_BETTER
            a_v.append(round((1 - pa if flip else pa) * 100, 1))
            b_v.append(round((1 - pb if flip else pb) * 100, 1))
            shown.append(STAT_LABELS.get(stat, stat))
        if len(shown) >= 3:
            ca, cb = club_colour(row["team_name"]), club_colour(other["team_name"])
            show_chart(radar_figure([(name_a, a_v), (name_b, b_v)], shown, colours=[ca, cb if cb != ca else ALERT]))
    with c_mirror:
        html_m, wins_a, wins_b = mirrored_html(
            name_a, name_b, rows_a, rows_b, list(CAREER_SECTIONS), CAREER_SECTIONS,
            color_a=club_colour(row["team_name"]), color_b=club_colour(other["team_name"]),
        )
        st.markdown(html_m, unsafe_allow_html=True)
        st.caption(f"{row['player_name']} leads on {wins_a} stats and {other['player_name']} on {wins_b}.")
