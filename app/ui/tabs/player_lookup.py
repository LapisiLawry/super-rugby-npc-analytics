"""Tab 1: Scout Dossier (Strengths / Weaknesses / Twins / #1 Honours / NPC->SR Projection)."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from rugby_platform.analytics import (
    cohort_pool,
    compute_season_rankings_and_percentiles,
    find_similar,
    first_since_records,
    honours_and_combos,
    project_npc_to_super_rugby,
    radar_percentile,
    scout_summary,
    scouting_rows,
    short_arch,
    target_vector,
)
from rugby_platform.config import (
    ALL_TRACKED_STATS,
    ARCHETYPES,
    HOOKER_ONLY_STATS,
    RADAR_STATS,
    RATING_PER80_SHARE,
    SCOUT_SECTIONS,
    SIMILARITY_CORE_FEATURES,
    STAT_LABELS,
)
from rugby_platform.pipeline.jersey_history import player_jersey_summary
from ui.cards import mirrored_html, player_masthead_html, rating_card, scout_ledger_html, scouting_html
from ui.charts import radar_figure
from ui.tables import rank_col, season_label, show_chart, show_table
from ui.theme import ALERT, almanac_callout_html, club_colour


def season_options(df: pd.DataFrame, pid: str) -> tuple[list[str], dict[str, str]]:
    career = df[df["player_id"] == pid].sort_values(["year", "competition"], ascending=[False, False])
    names = {r["row_id"]: f"{season_label(r)} · {r['team_name']}" for _, r in career.iterrows()}
    return career["row_id"].tolist(), names


def player_picker(df: pd.DataFrame, directory: pd.DataFrame) -> tuple[pd.Series, pd.Series | None, str]:
    jump_rid = st.session_state.pop("otw_jump_row_id", None)
    if jump_rid and jump_rid in set(df["row_id"]):
        jump_pid = df.loc[df["row_id"] == jump_rid, "player_id"].iloc[0]
        jump_lbl = directory.loc[directory["player_id"] == jump_pid, "label"].iloc[0]
        st.session_state["pl_player"] = jump_lbl
        st.session_state[f"pl_season_{jump_pid}"] = jump_rid

    labels = directory["label"].tolist()
    default = directory.index[directory["player_name"] == "Hunter Rice"]
    if len(default) == 0:
        default = directory.index[directory["player_name"] == "Peter Lakai"]
    c1, c2, c3 = st.columns([2.4, 1.4, 1.0])
    pick = c1.selectbox(
        "Search player", labels, index=int(default[0]) if len(default) else 0, key="pl_player",
        help="Every Opta spelling of a name is included, so searching Dan Carter finds Daniel Carter.",
    )
    pid = directory.loc[directory["label"] == pick, "player_id"].iloc[0]
    options, names = season_options(df, pid)
    row_id = c2.selectbox("Season", options, format_func=names.get, key=f"pl_season_{pid}")
    cohort = c3.radio("Percentiles against", ["Position", "Forwards/Backs", "Whole Comp"], key="pl_cohort")
    row = df[df["row_id"] == row_id].iloc[0]
    st.session_state["active_row_id"] = row["row_id"]

    c1, c2, _ = st.columns([2.4, 1.4, 1.0])
    none_opt = "None"
    versus = c1.selectbox("Compare against", [none_opt] + labels, key="pl_compare",
                          help="Shows both players on a mirrored percentile report.")
    if versus == none_opt:
        c2.selectbox("Their season", ["Pick a player first"], disabled=True, key="pl_cmp_season_off")
        return row, None, cohort
    other_id = directory.loc[directory["label"] == versus, "player_id"].iloc[0]
    options, names = season_options(df, other_id)
    same_season = [o for o in options if o.split("|")[:2] == row_id.split("|")[:2]]
    start = options.index(same_season[0]) if same_season else 0
    other_rid = c2.selectbox("Their season", options, index=start, format_func=names.get, key=f"pl_cmp_season_{other_id}_{row_id}")
    return row, df[df["row_id"] == other_rid].iloc[0], cohort


def _render_scout_summary(dossier: dict, row: pd.Series, studio_page: object | None = None) -> None:
    c_hdr, c_btn = st.columns([3.5, 1.3], vertical_alignment="bottom")
    c_hdr.markdown("#### 10-Second Scout Summary")
    if studio_page is not None and c_btn.button("Open in Social Card Studio", key="pl_open_studio", width="stretch"):
        st.session_state["active_row_id"] = row["row_id"]
        st.session_state["studio_row_id"] = row["row_id"]
        st.session_state["studio_template"] = "Spotlight (The Hook)"
        st.switch_page(studio_page)
    st.html(scout_ledger_html(dossier))

    drivers = dossier["drivers"]
    ovr_val = row.get("sports_ovr")
    at_pct = row.get("all_time_pos_pct")
    ovr_txt = f"<strong>Sports OVR {float(ovr_val):.0f}</strong>" if pd.notna(ovr_val) else ""
    at_txt = f" ({float(at_pct):.0f}th all-time %ile)" if pd.notna(at_pct) else ""
    lead = f"{ovr_txt}{at_txt} · " if ovr_txt else ""
    pos_txt = ", ".join(f"{d['area']} ({d['pct']:.0f}th)" for d in drivers["positives"]) or "None >=60th"
    neg_txt = ", ".join(f"{d['area']} ({d['pct']:.0f}th)" for d in drivers["negatives"]) or "None <45th"
    st.html(
        almanac_callout_html(
            "Rating Explainer",
            f"{lead}{drivers['volume_note']}<br><strong>Top positive areas:</strong> {pos_txt} | <strong>Drags:</strong> {neg_txt}",
        )
    )


def archetype_panel(row: pd.Series, arch: pd.DataFrame) -> None:
    if row.name not in arch.index:
        return
    a = arch.loc[row.name]
    st.markdown("#### Loose forward role")
    shares = sorted(((name, a[name]) for name in ARCHETYPES), key=lambda x: -x[1])
    c1, c2 = st.columns([1, 1.4])
    c1.metric("Primary role", short_arch(shares[0][0]))
    c1.caption(f"{shares[0][1]:.0f}% of his role blend. Secondary: {short_arch(shares[1][0])} ({shares[1][1]:.0f}%)")
    fig = go.Figure(
        go.Bar(
            x=[s[1] for s in shares][::-1], y=[s[0] for s in shares][::-1], orientation="h",
            marker_color=club_colour(row["team_name"]), text=[f"{s[1]:.0f}%" for s in shares][::-1], textposition="auto",
        )
    )
    fig.update_layout(height=190, margin=dict(l=0, r=10, t=0, b=0), xaxis=dict(range=[0, 100], visible=False))
    with c2:
        show_chart(fig)


def comparison_panel(
    df: pd.DataFrame, row: pd.Series, other: pd.Series, cohort: str, min_mins: int, is_suggestion: bool
) -> None:
    st.markdown("#### Radar comparison")
    if is_suggestion:
        st.caption(f"Showing his closest match, {other['player_name']} {season_label(other)}. Use Compare against to choose someone else.")
    stats = RADAR_STATS.get(row["pos_group"], RADAR_STATS["Loose Forward"])
    a, b, spokes, table, skipped = [], [], [], [], []
    for stat in stats:
        pa, pb = radar_percentile(df, row, stat, cohort, min_mins), radar_percentile(df, other, stat, cohort, min_mins)
        if pd.isna(pa) or pd.isna(pb):
            skipped.append(STAT_LABELS.get(stat, stat))
            continue
        a.append(round(pa, 1))
        b.append(round(pb, 1))
        spokes.append(STAT_LABELS.get(stat, stat))
        table.append({
            "Stat": STAT_LABELS.get(stat, stat),
            f"{row['player_name']} /80": round(row[f"{stat}_p80"], 2),
            f"{row['player_name']} %ile": round(pa),
            f"{other['player_name']} /80": round(other[f"{stat}_p80"], 2),
            f"{other['player_name']} %ile": round(pb),
        })
    if len(spokes) < 3:
        st.info("These two seasons don't share enough recorded stats for a radar.")
        return
    c1, c2 = st.columns([1.1, 1])
    ca = club_colour(row["team_name"])
    cb = club_colour(other["team_name"])
    pair_cols = [ca, cb if cb != ca else ALERT]
    with c1:
        show_chart(
            radar_figure(
                [(f"{row['player_name']} {season_label(row)}", a), (f"{other['player_name']} {season_label(other)}", b)],
                spokes,
                colours=pair_cols,
            )
        )
    with c2:
        show_table(pd.DataFrame(table))
    note = "Each player is measured against his own season, so eras stay fair. Further out is better on every spoke."
    if skipped:
        note += f" Left out because one season has no record of it: {', '.join(skipped)}."
    st.caption(note)


def full_stat_table(df: pd.DataFrame, row: pd.Series, min_mins: int) -> None:
    season = df[(df["competition"] == row["competition"]) & (df["year"] == row["year"])]
    rows = []
    for stat in ALL_TRACKED_STATS:
        if stat in HOOKER_ONLY_STATS and row["pos_group"] != "Hooker":
            continue
        if pd.isna(row[stat]) or (season[stat].fillna(0) == 0).all():
            continue
        ranks = compute_season_rankings_and_percentiles(season, stat, min_mins)
        me = ranks[ranks["player_id"] == row["player_id"]].iloc[0]
        rows.append({
            "Statistic": STAT_LABELS.get(stat, stat), "Season Total": round(me["total_val"], 1),
            "Comp Rank": me["tot_comp_rank"], "Total Comp %ile": round(me["tot_comp_pct"], 1),
            "Per 80": round(me["p80_val"], 2), "Per 80 Comp %ile": round(me["p80_all_comp_pct"], 1),
            f"≥{min_mins}m Comp %ile": me["p80_qual_comp_pct"], f"≥{min_mins}m Unit %ile": me["p80_qual_unit_pct"],
            f"≥{min_mins}m Pos %ile": me["p80_qual_pos_pct"],
        })
    show_table(pd.DataFrame(rows).round(1), {"Comp Rank": rank_col("Comp Rank")})


def tab_player(
    df: pd.DataFrame, feat_df: pd.DataFrame, arch: pd.DataFrame, role_df: pd.DataFrame,
    trans_df: pd.DataFrame, min_mins: int, row: pd.Series, other: pd.Series | None, cohort: str,
    *, jersey_df: pd.DataFrame | None = None, studio_page: object | None = None,
) -> None:
    dossier = scout_summary(df, feat_df, role_df, row, min_mins)
    jsplit = player_jersey_summary(jersey_df, str(row["row_id"]))
    st.html(player_masthead_html(row, dossier, jersey_summary=jsplit))
    if row["minutes_played_total"] < min_mins:
        st.html(almanac_callout_html("Small Sample", f"Under {min_mins} minutes, so per-80 numbers should be read with caution.", tone="alert"))

    _render_scout_summary(dossier, row, studio_page=studio_page)

    if other is None:
        st.markdown(rating_card(df, row), unsafe_allow_html=True)
    else:
        c1, c2 = st.columns(2)
        c1.markdown(rating_card(df, row), unsafe_allow_html=True)
        c2.markdown(rating_card(df, other), unsafe_allow_html=True)
    st.caption(
        f"Sports OVR (55-99, average ~74) sits alongside All-Time Competition Position %ile and the 50-centered "
        f"Impact Index (50 + 15z; {RATING_PER80_SHARE:.0%} per 80, {1 - RATING_PER80_SHARE:.0%} season total)."
    )

    with st.expander("Why He's Special: #1 & Top-3 Honours, Rare 2-Stat Combos & Records", expanded=True):
        honours_df, combos_df = honours_and_combos(df, row, min_mins)
        records = first_since_records(df, row, min_mins)
        for rec in records:
            st.html(almanac_callout_html("Archive Record", rec, tone="elite"))
        c_left, c_right = st.columns([1.1, 1])
        with c_left:
            st.markdown("**#1 to #3 Ranks (Min 5 Events, Zero Shared Zeros)**")
            show_table(honours_df, height=240) if not honours_df.empty else st.caption("No top-3 honours meeting minimum event guards.")
        with c_right:
            st.markdown("**Rare 2-Stat Combo Clubs (>=80th %ile on Both)**")
            show_table(combos_df, height=240) if not combos_df.empty else st.caption("No qualifying 2-stat combo clubs this season.")

    t_scout, t_radar, t_proj, t_full = st.tabs(["Scouting Report", "Radar & Twins", "NPC to SR", "Full Stats"])
    rows = scouting_rows(df, row, cohort, min_mins)
    pool = cohort_pool(df, row, cohort, min_mins)
    with t_scout:
        archetype_panel(row, arch)
        if other is None:
            if rows:
                st.markdown(scouting_html(rows), unsafe_allow_html=True)
                st.caption(f"Percentile against {len(pool)} players with at least {min_mins} minutes in {season_label(row)}.")
            else:
                st.info("No qualified players to compare with this season.")
        else:
            chosen = st.multiselect("Sections", list(SCOUT_SECTIONS), default=list(SCOUT_SECTIONS), key="pl_sections")
            other_rows = scouting_rows(df, other, cohort, min_mins)
            name_a, name_b = f"{row['player_name']} · {season_label(row)}", f"{other['player_name']} · {season_label(other)}"
            if not rows or not other_rows:
                st.info("One of these seasons has no qualified players to compare with.")
            else:
                html_m, wins_a, wins_b = mirrored_html(name_a, name_b, rows, other_rows, chosen, color_a=club_colour(row["team_name"]), color_b=club_colour(other["team_name"]))
                st.markdown(html_m, unsafe_allow_html=True)
                other_pool = cohort_pool(df, other, cohort, min_mins)
                st.caption(f"{row['player_name']} leads on {wins_a} stats and {other['player_name']} on {wins_b} ({len(pool)} vs {len(other_pool)} qualifiers).")

    with t_radar:
        if other is None:
            vec = target_vector(df, feat_df, [row["row_id"]], SIMILARITY_CORE_FEATURES)
            best = find_similar(df, feat_df, vec, row["pos_group"], unit=row["unit"], exclude_player=row["player_id"], comp="Both", scope_mode="Fluid Cluster", body_weight=0.20, min_mins=min_mins, top_n=1)
            if not best.empty:
                comparison_panel(df, row, df[df["row_id"] == best.iloc[0]["row_id"]].iloc[0], cohort, min_mins, True)
            else:
                st.info("No qualifying fluid twins found for a radar overlay.")
        else:
            comparison_panel(df, row, other, cohort, min_mins, False)

    with t_proj:
        if row["competition"] == "NPC" and not trans_df.empty:
            proj = project_npc_to_super_rugby(df, trans_df, row, min_mins=min_mins)
            show_table(proj, height=340) if not proj.empty else st.caption("Not enough recorded stats to project Super Rugby rates.")
        else:
            st.caption("NPC-to-Super Rugby translation projections appear here whenever an NPC season is selected.")

    with t_full:
        full_stat_table(df, row, min_mins)
