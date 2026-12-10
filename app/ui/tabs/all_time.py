"""Tab 6: All-Time Career Similarity & Career Head-to-Head."""

from __future__ import annotations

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
from rugby_platform.config import LOWER_IS_BETTER, POSITION_PLURALS, RADAR_STATS, STAT_LABELS
from ui.cards import mirrored_html
from ui.charts import radar_figure
from ui.tables import show_chart, show_table


@st.cache_data(show_spinner="Building career profiles...")
def _cached_career_table(
    _df: pd.DataFrame, _feat_df: pd.DataFrame, _arch: pd.DataFrame, scope: str, min_mins: int, signature: str
):
    return build_career_table(_df, _feat_df, _arch, scope, min_mins)


def tab_all_time(
    df: pd.DataFrame, feat_df: pd.DataFrame, arch: pd.DataFrame, directory: pd.DataFrame, min_mins: int, signature: str
) -> None:
    st.subheader("All-Time Career Similarity")
    st.caption(
        "Combines all of a player's qualifying seasons into one career profile, then finds the closest careers. "
        "Seasons are adjusted for era and weighted by minutes, so a big season counts for more than a short one."
    )
    labels = directory["label"].tolist()
    default = directory.index[directory["player_name"] == "Ardie Savea"]
    c1, c2, c3, c4 = st.columns([2.2, 1, 1.1, 1.1])
    pick = c1.selectbox("Player", labels, index=int(default[0]) if len(default) else 0, key="at_player")
    scope = c2.selectbox("Career in", ["Super Rugby", "NPC", "Both"], key="at_scope")
    floor = c3.number_input("Minimum career minutes", 0, 10000, 1500, 100, key="at_floor")
    body_weight = c4.slider("Body type weight", 0.0, 0.40, 0.15, 0.05, key="at_body")
    c_opt1, c_opt2 = st.columns(2)
    weight = c_opt1.slider("Per-80 weight (rest is totals)", 0.5, 1.0, 0.8, 0.05, key="at_weight")
    same_role = c_opt2.checkbox("Same position only", value=True, key="at_role")

    pid = directory.loc[directory["label"] == pick, "player_id"].iloc[0]
    career, profile = _cached_career_table(df, feat_df, arch, scope, min_mins, signature)
    hit = career.index[career["player_id"] == pid]
    if len(hit) == 0:
        st.warning(f"He has no {scope} seasons loaded. Try another competition.")
        return
    position = int(hit[0])
    row = career.iloc[position]
    role = row.get("primary_role")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Career in data", f"{int(row['first'])}–{int(row['last'])}")
    c2.metric("Seasons", int(row["seasons"]))
    c3.metric("Games", f"{int(row['total_games'])}")
    c4.metric("Minutes", f"{int(row['minutes_played_total']):,}")
    detail = f"{row['pos_group']} · {row['team_name']}"
    if isinstance(role, str):
        detail += f" · Career role: {short_arch(role)} ({row[role]:.0f}% of his role blend)"
    st.caption(detail)
    if row["minutes_played_total"] < floor:
        st.warning(f"He has under {floor:,} career minutes here, so his profile is based on a small sample.")

    vec = career_vector(career, profile, position)
    args = dict(exclude=pid, min_career=floor, same_role=same_role, p80_weight=weight, body_weight=body_weight)
    matches = find_similar_careers(career, profile, vec, row["pos_group"], top_n=25, **args)
    if matches.empty:
        st.warning("No qualifying careers. Lower the minimum career minutes.")
        return
    st.markdown("##### Closest careers from each era")
    era_frames = []
    for label, lo, hi in CAREER_ERAS:
        part = find_similar_careers(career, profile, vec, row["pos_group"], band=(lo, hi), top_n=3, **args)
        if not part.empty:
            era_frames.append(part.assign(Era=label))
    if era_frames:
        eras = pd.concat(era_frames, ignore_index=True)
        cols = ["Era", "Player", "Career", "Team", "Role", "Similarity %", "Closest On (Them vs Target: career per 80, percentile)", "Biggest Gap"]
        show_table(eras[cols])
    st.markdown("##### Overall closest careers")
    show_table(matches.drop(columns=["player_id"]), height=430)

    st.markdown("##### Career head-to-head")
    names = {i: f"{r['Player']} · {r['Career']} · {r['Team']}" for i, r in matches.iterrows()}
    chosen = st.selectbox("Compare with", list(names), format_func=names.get, key=f"at_cmp_{pid}_{scope}")
    other_id = matches.at[chosen, "player_id"]
    other_position = int(career.index[career["player_id"] == other_id][0])
    other = career.iloc[other_position]
    pool_idx = career.index[
        (career["minutes_played_total"] >= floor) & ((career["pos_group"] == row["pos_group"]) if same_role else True)
    ].tolist()
    group = POSITION_PLURALS.get(row["pos_group"], "players") if same_role else "players"
    rows_a = career_rows(career, profile, position, pool_idx, group)
    rows_b = career_rows(career, profile, other_position, pool_idx, group)
    name_a = f"{row['player_name']} · {int(row['first'])}–{int(row['last'])}"
    name_b = f"{other['player_name']} · {int(other['first'])}–{int(other['last'])}"
    html, wins_a, wins_b = mirrored_html(name_a, name_b, rows_a, rows_b, list(CAREER_SECTIONS), CAREER_SECTIONS)
    st.markdown(html, unsafe_allow_html=True)
    st.caption(f"{row['player_name']} leads on {wins_a} stats and {other['player_name']} on {wins_b}.")
    spokes = [s for s in RADAR_STATS.get(row["pos_group"], RADAR_STATS["Loose Forward"]) if f"{s}__p80_pct" in profile.columns]
    a, b, shown = [], [], []
    for stat in spokes:
        pa, pb = profile.iloc[position][f"{stat}__p80_pct"], profile.iloc[other_position][f"{stat}__p80_pct"]
        if pd.isna(pa) or pd.isna(pb):
            continue
        flip = stat in LOWER_IS_BETTER
        a.append(round((1 - pa if flip else pa) * 100, 1))
        b.append(round((1 - pb if flip else pb) * 100, 1))
        shown.append(STAT_LABELS.get(stat, stat))
    if len(shown) >= 3:
        show_chart(radar_figure([(name_a, a), (name_b, b)], shown))
