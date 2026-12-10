"""Cross-era similarity, all-time career similarity, career trajectory, and legend replacement tabs."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from rugby_platform.analytics import (
    CAREER_ERAS,
    CAREER_SECTIONS,
    best_by_era,
    build_career_table,
    career_rows,
    career_vector,
    cohort_pool,
    find_similar,
    find_similar_careers,
    percentile_against,
    short_arch,
    target_vector,
)
from rugby_platform.config import (
    ARCHETYPES,
    LEGENDS,
    LOWER_IS_BETTER,
    MODERN_START_YEAR,
    POSITION_PLURALS,
    RADAR_STATS,
    SIMILARITY_CORE_FEATURES,
    SIMILARITY_MODERN_FEATURES,
    STAT_LABELS,
)
from ui.components import mirrored_html, radar_figure, season_label, show_chart, show_table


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
    c1, c2, c3, c4 = st.columns([2.2, 1, 1.2, 1.2])
    pick = c1.selectbox("Player", labels, index=int(default[0]) if len(default) else 0, key="at_player")
    scope = c2.selectbox("Career in", ["Super Rugby", "NPC", "Both"], key="at_scope")
    floor = c3.number_input("Minimum career minutes", 0, 10000, 1500, 100, key="at_floor")
    weight = c4.slider("Per-80 weight (rest is totals)", 0.5, 1.0, 0.8, 0.05, key="at_weight")
    same_role = st.checkbox("Same position only", value=True, key="at_role")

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
    args = dict(exclude=pid, min_career=floor, same_role=same_role, p80_weight=weight)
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


def tab_career(df: pd.DataFrame, directory: pd.DataFrame, min_mins: int, arch: pd.DataFrame) -> None:
    st.subheader("Career trajectory")
    labels = directory["label"].tolist()
    default = directory.index[directory["player_name"] == "Ardie Savea"]
    c1, c2, c3 = st.columns([1.8, 1.2, 2])
    pick = c1.selectbox("Player", labels, index=int(default[0]) if len(default) else 0, key="car_player")
    metric = c2.selectbox(
        "Plot",
        ["Position percentile (per 80)", "Whole comp percentile (per 80)", "Per 80 rate", "Season total"],
        key="car_metric",
    )
    stats = c3.multiselect(
        "Stats",
        SIMILARITY_CORE_FEATURES + SIMILARITY_MODERN_FEATURES,
        default=["carries", "metres", "tackles", "turnovers_won", "defenders_beaten"],
        format_func=lambda x: STAT_LABELS.get(x, x),
        key="car_stats",
    )
    pid = directory.loc[directory["label"] == pick, "player_id"].iloc[0]
    history = df[df["player_id"] == pid].sort_values(["year", "competition"])
    points, summary = [], []
    for _, row in history.iterrows():
        entry = {
            "Year": int(row["year"]),
            "Comp": row["competition"],
            "Team": row["team_name"],
            "Pos Group": row["pos_group"],
            "Games": int(row["total_games"]),
            "Mins": int(row["minutes_played_total"]),
        }
        if row.name in arch.index:
            entry["Primary Role"] = short_arch(arch.loc[row.name, "primary"])
        for stat in stats:
            col, label = f"{stat}_p80", STAT_LABELS.get(stat, stat)
            comp_pool = cohort_pool(df, row, "Whole Comp", min_mins)
            pos_pool = cohort_pool(df, row, "Position", min_mins)
            comp_pct = percentile_against(comp_pool[col], row[col])
            pos_pct = percentile_against(pos_pool[col], row[col])
            value = {
                "Position percentile (per 80)": pos_pct,
                "Whole comp percentile (per 80)": comp_pct,
                "Per 80 rate": row[col],
                "Season total": row[stat],
            }[metric]
            points.append({"Season": season_label(row), "Competition": row["competition"], "Stat": label, "Value": value})
            entry[f"{label} /80"] = round(row[col], 2) if pd.notna(row[col]) else None
            entry[f"{label} Pos %ile"] = round(pos_pct) if pd.notna(pos_pct) else None
        summary.append(entry)
    plot = pd.DataFrame(points).dropna(subset=["Value"]) if points else pd.DataFrame()
    if not plot.empty:
        fig = px.line(plot, x="Season", y="Value", color="Stat", symbol="Competition", markers=True)
        fig.update_xaxes(categoryorder="array", categoryarray=[season_label(r) for _, r in history.iterrows()])
        if "percentile" in metric:
            fig.update_yaxes(range=[0, 102])
        fig.update_layout(margin=dict(l=10, r=10, t=20, b=10), height=420)
        show_chart(fig)
    show_table(pd.DataFrame(summary))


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
            "Seasons to blend", career["row_id"].tolist(), default=career["row_id"].tolist()[:1], format_func=names.get, key=f"leg_seasons_{pid}"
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
        df,
        feat_df,
        vec,
        pos,
        exclude_player=pid,
        comp=None if scope == "Both" else scope,
        min_mins=min_mins,
        year_range=(lo, hi),
        p80_weight=0.85,
        custom_weights=weights,
        top_n=20,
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
