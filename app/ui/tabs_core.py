"""Core leaderboard, impact rankings, player lookup, and graph explorer tabs."""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from rugby_platform.analytics import (
    cohort_pool,
    compute_season_rankings_and_percentiles,
    find_similar,
    percentile_against,
    radar_percentile,
    scouting_rows,
    short_arch,
    target_vector,
)
from rugby_platform.config import (
    ALL_TRACKED_STATS,
    ARCHETYPES,
    LOWER_IS_BETTER,
    POSITION_PLURALS,
    RADAR_STATS,
    RATE_OR_PCT_STATS,
    RATING_PER80_SHARE,
    SCOUT_SECTIONS,
    SIMILARITY_CORE_FEATURES,
    STAT_LABELS,
)
from ui.components import (
    clickable_table,
    mirrored_html,
    pct_col,
    radar_figure,
    rank_col,
    rating_card,
    scouting_html,
    season_label,
    show_chart,
    show_table,
    venn_figure,
)

RANKING_POSITIONS = [
    "All Positions", "Prop", "Hooker", "Lock", "Loose Forward",
    "Halfback", "First Five", "Midfield", "Outside Back", "Full Back", "Wing",
]
RANKING_AVERAGES = {"His position": "Position", "Whole competition": "Whole Comp"}
PROFILE_AXES = {
    "impact_rating": "Impact Rating",
    "rating_per80": "Rating: Per 80",
    "rating_total": "Rating: Season Total",
    "team_value_share": "Team Value Share %",
    "age": "Age",
    "height_cm": "Height (cm)",
    "weight_kg": "Weight (kg)",
    "total_games": "Games",
    "minutes_played_total": "Minutes",
}
VALUE_TYPES = ["Per 80", "Season total", "Position percentile"]


def rating_table(season: pd.DataFrame) -> None:
    rated = season[season["rating_qualified"].fillna(False)].sort_values("impact_rating", ascending=False)
    view = pd.DataFrame({
        "Rank": range(1, len(rated) + 1),
        "Player": rated["player_name"],
        "Team": rated["team_name"],
        "Pos Group": rated["pos_group"],
        "Mins": rated["minutes_played_total"].astype(int),
        "Impact Rating": rated["impact_rating"].round(1),
        "Per 80": rated["rating_per80"].round(1),
        "Season Total": rated["rating_total"].round(1),
        "Team Value %": rated["team_value_share"].round(1),
    })
    show_table(view, {"Rank": rank_col("Rank")}, height=420)


def average_radar(df: pd.DataFrame, row: pd.Series, average: str, min_mins: int) -> None:
    pool = cohort_pool(df, row, "Whole Comp", min_mins)
    if average == "Position":
        pool = pool[pool["rating_group"] == row["rating_group"]]
        group = POSITION_PLURALS.get(row["rating_group"], "players")
        label = f"Average of {len(pool)} {group}"
    else:
        label = f"Average of {len(pool)} players"
    player, typical, spokes, table, skipped = [], [], [], [], []
    for stat in RADAR_STATS.get(row["pos_group"], RADAR_STATS["Loose Forward"]):
        name, col = STAT_LABELS.get(stat, stat), f"{stat}_p80"
        values = pool[col].dropna()
        value = row.get(col, np.nan)
        if values.empty or pd.isna(value) or (values == 0).all():
            skipped.append(name)
            continue
        mean = values.mean()
        pct, avg_pct = percentile_against(values, value), percentile_against(values, mean)
        if stat in LOWER_IS_BETTER:
            pct, avg_pct = 100 - pct, 100 - avg_pct
        player.append(round(pct, 1))
        typical.append(round(avg_pct, 1))
        spokes.append(name)
        table.append({"Stat": name, "Player /80": round(value, 2), "Average /80": round(mean, 2), "Percentile": round(pct)})
    if len(spokes) < 3:
        st.info("Not enough stats were recorded that season for a radar.")
        return
    left, right = st.columns([1.1, 1])
    with left:
        show_chart(radar_figure([(f"{row['player_name']} {season_label(row)}", player), (label, typical)], spokes))
    with right:
        show_table(pd.DataFrame(table))
    note = "Further out is better on every spoke, and the scale is percentile. Percentile compares him with the same group as the average."
    if skipped:
        note += f" Not recorded that season: {', '.join(skipped)}."
    st.caption(note)


def tab_rankings(df: pd.DataFrame, min_mins: int) -> None:
    c1, c2, c3 = st.columns(3)
    comp = c1.selectbox("Competition", ["Super Rugby", "NPC"], key="rk_comp")
    years = sorted(df[df["competition"] == comp]["year"].unique(), reverse=True)
    if not years:
        st.info("No seasons loaded for this competition.")
        return
    year = c2.selectbox("Season (actual year)", years, key="rk_yr")
    position = c3.selectbox("Position", RANKING_POSITIONS, key="rk_pos")
    rated = df[(df["competition"] == comp) & (df["year"] == year) & df["rating_qualified"].fillna(False)]
    if position in ("Full Back", "Wing"):
        rated = rated[rated["rating_group"] == position]
    elif position != "All Positions":
        rated = rated[rated["pos_group"] == position]
    rated = rated.sort_values("impact_rating", ascending=False)
    if rated.empty:
        st.info(f"No players at this position reached {min_mins} minutes that season.")
        return
    view = pd.DataFrame({
        "Rank": range(1, len(rated) + 1),
        "Player": rated["player_name"],
        "Team": rated["team_name"],
        "Position": rated["rating_group"],
        "Games": rated["total_games"].astype(int),
        "Mins": rated["minutes_played_total"].astype(int),
        "Impact Rating": rated["impact_rating"].round(1),
        "Per 80": rated["rating_per80"].round(1),
        "Season Total": rated["rating_total"].round(1),
        "Team Value %": rated["team_value_share"].round(1),
    })
    config = {
        "Rank": rank_col("Rank"),
        "Impact Rating": pct_col("Impact Rating"),
        "Per 80": pct_col("Per 80"),
        "Season Total": pct_col("Season Total"),
        "Team Value %": pct_col("Team Value %"),
    }
    clicked = clickable_table(view, config, f"rk_table_{comp}_{year}_{position}", min(38 + 35 * len(view), 490))
    st.caption(
        f"Click a player to see his radar. Players with at least {min_mins} minutes. "
        "Ratings are measured within each position, so with All Positions a 70 means the same standing at any position."
    )
    row = rated.iloc[clicked if clicked is not None and clicked < len(rated) else 0]
    st.markdown(f"#### {row['player_name']} against the average")
    average = st.radio("Average of", list(RANKING_AVERAGES), horizontal=True, key="rk_avg")
    st.markdown(rating_card(df, row), unsafe_allow_html=True)
    average_radar(df, row, RANKING_AVERAGES[average], min_mins)


def tab_leaderboard(df: pd.DataFrame, min_mins: int) -> None:
    c1, c2, c3, c4 = st.columns([1.2, 1, 1.5, 1.3])
    comp = c1.selectbox("Competition", ["Super Rugby", "NPC"], key="lb_comp")
    years = sorted(df[df["competition"] == comp]["year"].unique(), reverse=True)
    if not years:
        st.info("No seasons loaded for this competition.")
        return
    year = c2.selectbox("Season (actual year)", years, key="lb_yr")
    season = df[(df["competition"] == comp) & (df["year"] == year)]
    stats = [s for s in ALL_TRACKED_STATS + ["lineout_actions"] if season[s].notna().any() and (season[s].fillna(0) != 0).any()]
    stat = c3.selectbox(
        "Stat to rank",
        stats,
        index=stats.index("tackles") if "tackles" in stats else 0,
        format_func=lambda x: STAT_LABELS.get(x, x),
        key="lb_stat",
    )
    cohort = c4.selectbox(
        "Compare against",
        [
            "Whole Competition", "Unit: Forwards", "Unit: Backs", "Pos: Loose Forward",
            "Pos: Lock", "Pos: Prop", "Pos: Hooker", "Pos: Halfback", "Pos: First Five",
            "Pos: Midfield", "Pos: Outside Back",
        ],
        key="lb_cohort",
    )
    if st.checkbox("Show Impact Rating leaderboard for this season", key="lb_rating"):
        rating_table(season)
    table = compute_season_rankings_and_percentiles(season, stat, min_mins)
    if cohort.startswith("Unit: "):
        table, rank_s, pct_s = table[table["unit"] == cohort[6:]], "unit_rank", "unit_pct"
    elif cohort.startswith("Pos: "):
        table, rank_s, pct_s = table[table["pos_group"] == cohort[5:]], "pos_rank", "pos_pct"
    else:
        rank_s, pct_s = "comp_rank", "comp_pct"

    qual = f"Per 80 (≥{min_mins}m)"
    mode = st.radio("Sort by", ["Season Total", "Per 80 (All Players)", f"{qual} Qualifiers"], horizontal=True, key="lb_mode")
    if mode == "Season Total":
        table = table.sort_values("total_val", ascending=False)
    elif mode.startswith("Per 80 (All"):
        table = table.sort_values("p80_val", ascending=False)
    else:
        table = table[table["minutes_played_total"] >= min_mins].sort_values("p80_qual_val", ascending=False)

    label = STAT_LABELS.get(stat, stat)
    view = pd.DataFrame({
        "Player": table["player_name"],
        "Team": table["team_name"],
        "Pos Group": table["pos_group"],
        "Games": table["total_games"].astype(int),
        "Mins": table["minutes_played_total"].astype(int),
        f"Total {label}": table["total_val"].round(2),
        "Total Rank": table[f"tot_{rank_s}"],
        "Total %ile": table[f"tot_{pct_s}"].round(1),
        "Per 80": table["p80_val"].round(2),
        "Per 80 Rank": table[f"p80_all_{rank_s}"],
        "Per 80 %ile": table[f"p80_all_{pct_s}"].round(1),
        qual: table["p80_qual_val"].round(2),
        f"{qual} Rank": table[f"p80_qual_{rank_s}"],
        f"{qual} Comp %ile": table["p80_qual_comp_pct"].round(1),
        f"{qual} Unit %ile": table["p80_qual_unit_pct"].round(1),
        f"{qual} Pos %ile": table["p80_qual_pos_pct"].round(1),
    })
    show_table(
        view,
        {
            "Total Rank": rank_col("Total Rank"),
            "Per 80 Rank": rank_col("Per 80 Rank"),
            f"{qual} Rank": rank_col(f"{qual} Rank"),
        },
        height=620,
    )
    if stat in LOWER_IS_BETTER:
        st.caption(f"{label}: rank 1 means the most, and a higher percentile also means more. Lower is better for this stat.")


def season_options(df: pd.DataFrame, pid: str) -> tuple[list[str], dict[str, str]]:
    career = df[df["player_id"] == pid].sort_values(["year", "competition"], ascending=[False, False])
    names = {r["row_id"]: f"{season_label(r)} · {r['team_name']}" for _, r in career.iterrows()}
    return career["row_id"].tolist(), names


def player_picker(df: pd.DataFrame, directory: pd.DataFrame) -> tuple[pd.Series, pd.Series | None, str]:
    labels = directory["label"].tolist()
    default = directory.index[directory["player_name"] == "Peter Lakai"]
    c1, c2, c3 = st.columns([2.4, 1.4, 1.0])
    pick = c1.selectbox(
        "Search player",
        labels,
        index=int(default[0]) if len(default) else 0,
        key="pl_player",
        help="Every Opta spelling of a name is included, so searching Dan Carter finds Daniel Carter.",
    )
    pid = directory.loc[directory["label"] == pick, "player_id"].iloc[0]
    options, names = season_options(df, pid)
    row_id = c2.selectbox("Season", options, format_func=names.get, key=f"pl_season_{pid}")
    cohort = c3.radio("Percentiles against", ["Position", "Forwards/Backs", "Whole Comp"], key="pl_cohort")
    row = df[df["row_id"] == row_id].iloc[0]

    c1, c2, _ = st.columns([2.4, 1.4, 1.0])
    none_opt = "None"
    versus = c1.selectbox(
        "Compare against",
        [none_opt] + labels,
        key="pl_compare",
        help="Shows both players on a mirrored percentile report.",
    )
    if versus == none_opt:
        c2.selectbox("Their season", ["Pick a player first"], disabled=True, key="pl_cmp_season_off")
        return row, None, cohort
    other_id = directory.loc[directory["label"] == versus, "player_id"].iloc[0]
    options, names = season_options(df, other_id)
    same_season = [o for o in options if o.split("|")[:2] == row_id.split("|")[:2]]
    start = options.index(same_season[0]) if same_season else 0
    other_rid = c2.selectbox("Their season", options, index=start, format_func=names.get, key=f"pl_cmp_season_{other_id}_{row_id}")
    return row, df[df["row_id"] == other_rid].iloc[0], cohort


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
            x=[s[1] for s in shares][::-1],
            y=[s[0] for s in shares][::-1],
            orientation="h",
            marker_color="#1f6f8b",
            text=[f"{s[1]:.0f}%" for s in shares][::-1],
            textposition="auto",
        )
    )
    fig.update_layout(height=190, margin=dict(l=0, r=10, t=0, b=0), xaxis=dict(range=[0, 100], visible=False))
    with c2:
        show_chart(fig)
    notes = ["This measures the shape of his game, not how good he is."]
    if a["no_turnovers"]:
        notes.append("Turnovers weren't recorded this season, so a Breakdown Fetcher can't be identified properly.")
    if row["minutes_played_total"] < 300:
        notes.append("Under 300 minutes, so treat this as a rough guide.")
    st.caption(" ".join(notes))


def comparison_panel(
    df: pd.DataFrame, row: pd.Series, other: pd.Series, cohort: str, min_mins: int, is_suggestion: bool
) -> None:
    st.markdown("#### Radar comparison")
    if is_suggestion:
        st.caption(f"Showing his closest match, {other['player_name']} {season_label(other)}. Use Compare against to choose someone else.")
    stats = RADAR_STATS.get(row["pos_group"], RADAR_STATS["Loose Forward"])
    a, b, spokes, table, skipped = [], [], [], [], []
    for stat in stats:
        pa = radar_percentile(df, row, stat, cohort, min_mins)
        pb = radar_percentile(df, other, stat, cohort, min_mins)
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
    with c1:
        show_chart(
            radar_figure(
                [(f"{row['player_name']} {season_label(row)}", a), (f"{other['player_name']} {season_label(other)}", b)],
                spokes,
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
        if pd.isna(row[stat]) or (season[stat].fillna(0) == 0).all():
            continue
        ranks = compute_season_rankings_and_percentiles(season, stat, min_mins)
        me = ranks[ranks["player_id"] == row["player_id"]].iloc[0]
        rows.append({
            "Statistic": STAT_LABELS.get(stat, stat),
            "Season Total": round(me["total_val"], 1),
            "Comp Rank": me["tot_comp_rank"],
            "Total Comp %ile": round(me["tot_comp_pct"], 1),
            "Per 80": round(me["p80_val"], 2),
            "Per 80 Comp %ile": round(me["p80_all_comp_pct"], 1),
            f"≥{min_mins}m Comp %ile": me["p80_qual_comp_pct"],
            f"≥{min_mins}m Unit %ile": me["p80_qual_unit_pct"],
            f"≥{min_mins}m Pos %ile": me["p80_qual_pos_pct"],
        })
    show_table(pd.DataFrame(rows).round(1), {"Comp Rank": rank_col("Comp Rank")})


def tab_player(
    df: pd.DataFrame,
    feat_df: pd.DataFrame,
    arch: pd.DataFrame,
    min_mins: int,
    row: pd.Series,
    other: pd.Series | None,
    cohort: str,
) -> None:
    st.markdown(f"### {row['player_name']} - {season_label(row)} ({row['team_name']})")
    extra = f" · Also listed as {row['all_names']}" if row["all_names"] else ""
    st.caption(
        f"{row['pos_group']} ({row['raw_position']}) · {int(row['total_games'])} games · "
        f"{int(row['minutes_played_total'])} minutes ({row['minutes_played_total'] / 80:.1f} 80s){extra}"
    )
    if row["minutes_played_total"] < min_mins:
        st.warning(
            f"Under {min_mins} minutes, so his per-80 numbers are a small sample. Percentiles compare him with qualified players."
        )
    if other is None:
        st.markdown(rating_card(df, row), unsafe_allow_html=True)
    else:
        c1, c2 = st.columns(2)
        c1.markdown(rating_card(df, row), unsafe_allow_html=True)
        c2.markdown(rating_card(df, other), unsafe_allow_html=True)
    st.caption(
        f"50 is an average qualified player at his position that season. {RATING_PER80_SHARE:.0%} per 80, {1 - RATING_PER80_SHARE:.0%} season total. "
        "Fullbacks and wings are rated separately. Bars show each area as a percentile, and the small number is how much that area counts for his position. "
        "Strengths count extra, tackle and carry volume allow for his team's workload, and errors are per involvement."
    )
    archetype_panel(row, arch)
    if other is not None and other.name in arch.index:
        role = arch.loc[other.name]
        st.caption(
            f"{other['player_name']} {season_label(other)}: {short_arch(role['primary'])} "
            f"({role[role['primary']]:.0f}%), then {short_arch(role['secondary'])}."
        )

    rows = scouting_rows(df, row, cohort, min_mins)
    pool = cohort_pool(df, row, cohort, min_mins)
    if other is None:
        st.markdown("#### Scouting report")
        if rows:
            st.markdown(scouting_html(rows), unsafe_allow_html=True)
            st.caption(
                f"Percentile against {len(pool)} players with at least {min_mins} minutes in {season_label(row)}. "
                "Hover over a number or bar to see his rank. A longer bar is always better: * marks stats where a lower number is better, so those bars are flipped."
            )
        else:
            st.info("No qualified players to compare with this season.")
    else:
        st.markdown("#### Head-to-head percentiles")
        chosen = st.multiselect("Sections", list(SCOUT_SECTIONS), default=list(SCOUT_SECTIONS), key="pl_sections")
        other_rows = scouting_rows(df, other, cohort, min_mins)
        name_a = f"{row['player_name']} · {season_label(row)}"
        name_b = f"{other['player_name']} · {season_label(other)}"
        if not rows or not other_rows:
            st.info("One of these seasons has no qualified players to compare with.")
        else:
            html, wins_a, wins_b = mirrored_html(name_a, name_b, rows, other_rows, chosen)
            st.markdown(html, unsafe_allow_html=True)
            other_pool = cohort_pool(df, other, cohort, min_mins)
            notes = [
                f"{row['player_name']} leads on {wins_a} stats and {other['player_name']} on {wins_b}.",
                f"Each player is ranked against his own season: {len(pool)} and {len(other_pool)} players with at least {min_mins} minutes.",
                "Per-80 values are on the outside, percentiles next to the bars. Hover over a number or bar to see his rank. Longer is always better: * marks flipped stats. n/r means not recorded that season.",
            ]
            if cohort == "Position" and row["pos_group"] != other["pos_group"]:
                notes.append(f"They play different positions ({row['pos_group']}, {other['pos_group']}), so each is ranked against his own position.")
            if row["competition"] != other["competition"]:
                notes.append("These seasons are from different competitions, so the percentiles aren't directly comparable.")
            if other["minutes_played_total"] < min_mins:
                notes.append(f"{other['player_name']} is under {min_mins} minutes, so his numbers are a small sample.")
            st.caption(" ".join(notes))

    if other is None:
        vec = target_vector(df, feat_df, [row["row_id"]], SIMILARITY_CORE_FEATURES)
        best = find_similar(
            df, feat_df, vec, row["pos_group"], exclude_player=row["player_id"], comp=row["competition"], min_mins=min_mins, top_n=1
        )
        if not best.empty:
            comparison_panel(df, row, df[df["row_id"] == best.iloc[0]["row_id"]].iloc[0], cohort, min_mins, True)
    else:
        comparison_panel(df, row, other, cohort, min_mins, False)
    if st.checkbox("Show full season stats, ranks and percentiles", key="pl_full"):
        full_stat_table(df, row, min_mins)


def season_position_percentile(df: pd.DataFrame, col: str, min_mins: int) -> pd.Series:
    out = pd.Series(np.nan, index=df.index, dtype=float)
    for _, grp in df.groupby(["competition", "year", "pos_group"]):
        ref = np.sort(grp.loc[grp["minutes_played_total"] >= min_mins, col].dropna().to_numpy(dtype=float))
        if len(ref) == 0:
            continue
        vals = grp[col].to_numpy(dtype=float)
        pct = (np.searchsorted(ref, vals, "left") + np.searchsorted(ref, vals, "right")) / 2 / len(ref) * 100
        pct[np.isnan(vals)] = np.nan
        out.loc[grp.index] = pct
    return out


def axis_series(df: pd.DataFrame, stat: str, kind: str, min_mins: int) -> tuple[pd.Series, str]:
    if stat in PROFILE_AXES:
        return df[stat], PROFILE_AXES[stat]
    label = STAT_LABELS.get(stat, stat)
    if stat in RATE_OR_PCT_STATS:
        if kind == "Position percentile":
            return season_position_percentile(df, stat, min_mins), f"{label} (position percentile)"
        return df[stat], label
    if kind == "Per 80":
        return df[f"{stat}_p80"], f"{label} per 80"
    if kind == "Season total":
        return df[stat], f"{label} (season total)"
    return season_position_percentile(df, f"{stat}_p80", min_mins), f"{label} per 80 (position percentile)"


def relationship_text(r: float, n: int) -> str:
    size = abs(r)
    if n < 10:
        return f"Only {n} players, so don't read much into the trend."
    strength = "very strong" if size >= 0.8 else "strong" if size >= 0.6 else "moderate" if size >= 0.4 else "weak" if size >= 0.2 else "almost no"
    if size < 0.2:
        return f"Almost no straight-line link between these stats (r = {r:.2f})."
    direction = "rise together" if r > 0 else "move in opposite directions"
    return f"A {strength} link: these stats {direction} (r = {r:.2f}). That shows a pattern, not cause and effect."


def graph_filters(df: pd.DataFrame, arch: pd.DataFrame, min_mins: int) -> pd.DataFrame:
    sr_years = df[df["competition"] == "Super Rugby"]["year"]
    latest = int(sr_years.max()) if len(sr_years) else int(df["year"].max())
    first, last = int(df["year"].min()), int(df["year"].max())
    with st.expander("Filters", expanded=True):
        c1, c2, c3, c4 = st.columns(4)
        comps = c1.multiselect("Competition", ["Super Rugby", "NPC"], default=["Super Rugby"], key="gr_comp")
        years = c2.slider("Seasons", first, last, (latest, latest), key="gr_years") if first < last else (first, last)
        positions = c3.multiselect("Position", sorted(df["pos_group"].unique()), key="gr_pos", placeholder="All positions")
        units = c4.multiselect("Forwards/Backs", sorted(df["unit"].unique()), key="gr_unit", placeholder="All")
        c1, c2, c3, c4 = st.columns(4)
        ages = df["age"].dropna()
        age_lo, age_hi = (int(ages.min()), int(np.ceil(ages.max()))) if len(ages) else (18, 40)
        age_range = c1.slider("Age on 1 July", age_lo, age_hi, (age_lo, age_hi), key="gr_age")
        minutes = c2.slider("Minimum minutes", 0, 1800, min_mins, 20, key="gr_mins")
        teams = c3.multiselect("Team", sorted(t for t in df["team_name"].unique() if " / " not in t), key="gr_team", placeholder="All teams")
        roles = c4.multiselect("Loose forward role", [short_arch(a) for a in ARCHETYPES], key="gr_role", placeholder="All roles")
        c1, c2, c3, c4 = st.columns(4)
        h = df["height_cm"].dropna()
        w = df["weight_kg"].dropna()
        h_lo, h_hi = (int(h.min()), int(h.max())) if len(h) else (160, 210)
        w_lo, w_hi = (int(w.min()), int(w.max())) if len(w) else (70, 140)
        height = c1.slider("Height (cm)", h_lo, h_hi, (h_lo, h_hi), key="gr_h")
        weight = c2.slider("Weight (kg)", w_lo, w_hi, (w_lo, w_hi), key="gr_w")
        games = c3.slider("Minimum games", 0, 20, 0, key="gr_g")
        keep_unknown = c4.checkbox(
            "Keep players with unknown age, height or weight",
            value=True,
            key="gr_unknown",
            help="Applies when an age, height or weight filter is narrowed. Older and lesser-known players often have no details listed.",
        )

    view = df.copy()
    view["_role"] = view.index.map(lambda i: short_arch(arch.at[i, "primary"]) if i in arch.index else "")
    mask = view["competition"].isin(comps) & view["year"].between(*years) & (view["minutes_played_total"] >= minutes) & (view["total_games"] >= games)
    if positions:
        mask &= view["pos_group"].isin(positions)
    if units:
        mask &= view["unit"].isin(units)
    if teams:
        mask &= view["team_name"].apply(lambda t: any(x in t.split(" / ") for x in teams))
    if roles:
        mask &= view["_role"].isin(roles)

    def within(col: str, low_high: tuple[int, int], full: tuple[int, int]) -> pd.Series:
        if tuple(low_high) == tuple(full):
            return pd.Series(True, index=view.index)
        ok = view[col].between(*low_high)
        return ok | view[col].isna() if keep_unknown else ok

    mask &= within("age", age_range, (age_lo, age_hi))
    mask &= within("height_cm", height, (h_lo, h_hi))
    mask &= within("weight_kg", weight, (w_lo, w_hi))
    return view[mask]


def venn_view(df: pd.DataFrame, arch: pd.DataFrame, min_mins: int) -> None:
    stats = [s for s in ALL_TRACKED_STATS + ["lineout_actions"] if s not in RATE_OR_PCT_STATS]
    fmt = lambda k: STAT_LABELS.get(k, k)  # noqa: E731
    defaults = ["tackles", "carries", "turnovers_won"]
    c1, c2, c3, c4, c5 = st.columns([1.4, 1.4, 1.4, 1, 0.9])
    picks = [
        box.selectbox(f"Stat {n + 1}", stats, index=stats.index(defaults[n]), format_func=fmt, key=f"vn_{n}")
        for n, box in enumerate((c1, c2, c3))
    ]
    kind = c4.radio("All three as", ["Per 80", "Season total"], key="vn_kind")
    top_n = c5.number_input("Top", 5, 100, 25, 5, key="vn_top")
    filtered = graph_filters(df, arch, min_mins)
    if len(set(picks)) < 3:
        st.warning("Pick three different stats.")
        return
    per80 = kind == "Per 80"
    columns = [f"{s}_p80" if per80 else s for s in picks]
    suffix = " per 80" if per80 else ""
    labels = [f"{fmt(s)}{suffix}" for s in picks]

    ranks, empty = {}, []
    for stat, col, label in zip(picks, columns, labels):
        values = filtered[col].where(filtered[col] > 0)
        if values.notna().sum() == 0:
            empty.append(label)
        ranks[stat] = values.rank(ascending=False, method="min")
    if empty:
        st.warning(f"No recorded numbers for {', '.join(empty)} in this selection. Check the seasons and filters.")
        return

    member = pd.DataFrame({s: ranks[s] <= top_n for s in picks})
    in_any = filtered[member.any(axis=1)]
    multi = filtered["year"].nunique() > 1 or filtered["competition"].nunique() > 1

    def tag(row: pd.Series) -> str:
        if not multi:
            return row["player_name"]
        short = " NPC" if filtered["competition"].nunique() > 1 and row["competition"] == "NPC" else ""
        return f"{row['player_name']} '{str(row['year'])[2:]}{short}"

    regions: dict[tuple[int, ...], list] = {}
    rows = []
    for idx, row in in_any.iterrows():
        key = tuple(n for n, s in enumerate(picks) if member.at[idx, s])
        regions.setdefault(key, []).append((sum(ranks[picks[n]][idx] for n in key) / len(key), tag(row)))
        record = {
            "Lists": len(key),
            "Player": row["player_name"],
            "Season": int(row["year"]),
            "Competition": row["competition"],
            "Team": row["team_name"],
            "Position": row["pos_group"],
            "Age": row["age"],
            "Mins": int(row["minutes_played_total"]),
        }
        for stat, col, label in zip(picks, columns, labels):
            record[label] = round(row[col], 2) if pd.notna(row[col]) else None
            record[f"{fmt(stat)} Rank"] = ranks[stat][idx]
        record["_avg"] = np.nanmean([ranks[s][idx] for s in picks])
        rows.append(record)
    regions_sorted = {k: [name for _, name in sorted(v)] for k, v in regions.items()}
    show_chart(venn_figure(labels, regions_sorted))

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Players considered", f"{len(filtered):,}")
    c2.metric("In at least one list", f"{len(in_any):,}")
    c3.metric("In two lists", f"{sum(len(v) for k, v in regions_sorted.items() if len(k) == 2):,}")
    c4.metric("In all three", f"{len(regions_sorted.get((0, 1, 2), [])):,}")

    if rows:
        table = pd.DataFrame(rows).sort_values(["Lists", "_avg"], ascending=[False, True]).drop(columns=["_avg"])
        config = {f"{fmt(s)} Rank": rank_col(f"{fmt(s)} Rank") for s in picks}
        st.download_button("Download this data as CSV", table.to_csv(index=False).encode("utf-8-sig"), "venn_data.csv", "text/csv", key="vn_csv")
        show_table(table, config, height=420)


def tab_graph(df: pd.DataFrame, arch: pd.DataFrame, directory: pd.DataFrame, min_mins: int) -> None:
    st.subheader("Graph Explorer")
    chart = st.radio("Chart", ["Scatter plot", "Venn diagram"], horizontal=True, key="gr_chart")
    if chart == "Venn diagram":
        venn_view(df, arch, min_mins)
        return
    stat_keys = list(PROFILE_AXES) + ALL_TRACKED_STATS + ["lineout_actions"]
    fmt = lambda k: PROFILE_AXES.get(k, STAT_LABELS.get(k, k))  # noqa: E731
    c1, c2, c3, c4 = st.columns([1.5, 1, 1.5, 1])
    x_stat = c1.selectbox("X axis", stat_keys, index=stat_keys.index("tackles"), format_func=fmt, key="gr_x")
    x_kind = c2.selectbox("X value", VALUE_TYPES, key="gr_xk", disabled=x_stat in PROFILE_AXES)
    y_stat = c3.selectbox("Y axis", stat_keys, index=stat_keys.index("carries"), format_func=fmt, key="gr_y")
    y_kind = c4.selectbox("Y value", VALUE_TYPES, key="gr_yk", disabled=y_stat in PROFILE_AXES)
    filtered = graph_filters(df, arch, min_mins)

    c1, c2, c3, c4 = st.columns([1.2, 1, 2, 1])
    colour_by = c1.selectbox("Colour by", ["Position", "Forwards/Backs", "Team", "Season", "Competition", "Loose forward role", "None"], key="gr_colour")
    label_n = c2.slider("Label top players", 0, 30, 10, key="gr_label", help="Labels the players furthest from the middle of the chart.")
    marked = c3.multiselect("Highlight players", directory["label"].tolist(), key="gr_mark")
    guides = c4.checkbox("Median lines", value=True, key="gr_median")
    trend = c4.checkbox("Trend line", value=False, key="gr_trend")

    x_values, x_label = axis_series(df, x_stat, x_kind, min_mins)
    y_values, y_label = axis_series(df, y_stat, y_kind, min_mins)
    filtered = filtered.assign(_x=x_values.reindex(filtered.index), _y=y_values.reindex(filtered.index))
    plot = filtered.dropna(subset=["_x", "_y"]).copy()
    dropped = len(filtered) - len(plot)
    if len(plot) < 2:
        st.info("Fewer than two players match. Widen the filters, or check that both stats were recorded in those seasons.")
        return

    plot["Competition"] = plot["competition"]
    colour_cols = {
        "Position": "pos_group",
        "Forwards/Backs": "unit",
        "Team": "team_name",
        "Competition": "competition",
        "Loose forward role": "_role",
    }
    plot["_season"] = plot["year"].astype(str)
    colour = None if colour_by == "None" else "_season" if colour_by == "Season" else colour_cols[colour_by]
    plot["_age"] = plot["age"].map(lambda a: "unknown" if pd.isna(a) else f"{a:.1f}")
    fig = px.scatter(
        plot,
        x="_x",
        y="_y",
        color=colour,
        custom_data=["player_name", "team_name", "year", "competition", "pos_group", "minutes_played_total", "_age"],
        labels={
            "_x": x_label, "_y": y_label, "pos_group": "Position", "unit": "Unit",
            "team_name": "Team", "competition": "Competition", "_role": "Role", "_season": "Season",
        },
    )
    fig.update_traces(
        marker=dict(size=9, opacity=0.72, line=dict(width=0.5, color="rgba(255,255,255,.7)")),
        hovertemplate="<b>%{customdata[0]}</b><br>%{customdata[1]} · %{customdata[2]} %{customdata[3]}<br>"
        "%{customdata[4]} · %{customdata[5]:.0f} mins · age %{customdata[6]}<br>"
        + x_label
        + ": %{x:.2f}<br>"
        + y_label
        + ": %{y:.2f}<extra></extra>",
    )

    med_x, med_y = plot["_x"].median(), plot["_y"].median()
    if guides:
        fig.add_vline(x=med_x, line_dash="dot", line_color="gray", opacity=0.7)
        fig.add_hline(y=med_y, line_dash="dot", line_color="gray", opacity=0.7)
    varied = plot["_x"].std() > 0 and plot["_y"].std() > 0
    r = float(np.corrcoef(plot["_x"], plot["_y"])[0, 1]) if varied else np.nan
    if trend and varied:
        slope, intercept = np.polyfit(plot["_x"], plot["_y"], 1)
        xs = np.array([plot["_x"].min(), plot["_x"].max()])
        fig.add_trace(
            go.Scatter(x=xs, y=slope * xs + intercept, mode="lines", name="Trend", hoverinfo="skip", line=dict(color="#333", width=2, dash="dash"))
        )

    if varied and label_n:
        spread = ((plot["_x"] - med_x) / plot["_x"].std()) ** 2 + ((plot["_y"] - med_y) / plot["_y"].std()) ** 2
        top = plot.loc[spread.nlargest(label_n).index]
        multi = plot["year"].nunique() > 1
        texts = top["player_name"] + (" " + top["year"].astype(str).str[2:].radd("'") if multi else "")
        fig.add_trace(
            go.Scatter(
                x=top["_x"], y=top["_y"], mode="text", text=texts, textposition="top center",
                textfont=dict(size=11), showlegend=False, hoverinfo="skip",
            )
        )
    if marked:
        ids = directory.loc[directory["label"].isin(marked), "player_id"]
        spot = plot[plot["player_id"].isin(ids)]
        if len(spot):
            multi = plot["year"].nunique() > 1
            texts = spot["player_name"] + (" " + spot["year"].astype(str).str[2:].radd("'") if multi else "")
            fig.add_trace(
                go.Scatter(
                    x=spot["_x"], y=spot["_y"], mode="markers+text", text=texts, textposition="top center",
                    name="Highlighted", hoverinfo="skip", textfont=dict(size=13, color="#b5301f"),
                    marker=dict(size=15, color="rgba(0,0,0,0)", line=dict(width=2.5, color="#b5301f")),
                )
            )
        missing = sorted(set(directory.loc[directory["label"].isin(marked), "player_name"]) - set(spot["player_name"]))
        if missing:
            st.caption(f"Not in this view: {', '.join(missing)}. Check the filters and seasons.")
    fig.update_layout(height=640, margin=dict(l=10, r=10, t=20, b=10), xaxis_title=x_label, yaxis_title=y_label, legend=dict(title=None))
    show_chart(fig)

    both_high = int(((plot["_x"] >= med_x) & (plot["_y"] >= med_y)).sum())
    c1, c2, c3 = st.columns(3)
    c1.metric("Players plotted", f"{len(plot):,}")
    c2.metric("Correlation (r)", f"{r:.2f}" if varied else "n/a")
    c3.metric("Above median on both", f"{both_high:,}")
    notes = [relationship_text(r, len(plot))] if varied else []
    if dropped:
        notes.append(f"{dropped} filtered players aren't shown because one of these stats wasn't recorded for their season.")
    st.caption(" ".join(notes))

    table = pd.DataFrame({
        "Player": plot["player_name"],
        "Season": plot["year"],
        "Competition": plot["competition"],
        "Team": plot["team_name"],
        "Position": plot["pos_group"],
        "Age": plot["age"],
        "Mins": plot["minutes_played_total"].astype(int),
        x_label: plot["_x"].round(2),
        y_label: plot["_y"].round(2),
    })
    if x_label == y_label:
        table = table.loc[:, ~table.columns.duplicated()]
    st.download_button("Download this data as CSV", table.to_csv(index=False).encode("utf-8-sig"), "graph_data.csv", "text/csv", key="gr_csv")
    show_table(table.sort_values(y_label, ascending=False), height=380)
