"""Tab 4: Interactive Scatter & 3-Circle Venn Graph Explorer."""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from rugby_platform.analytics import short_arch
from rugby_platform.config import ALL_TRACKED_STATS, ARCHETYPES, RATE_OR_PCT_STATS, STAT_LABELS
from ui.charts import venn_figure
from ui.tables import rank_col, show_chart, show_table
from ui.theme import ALERT, HAIRLINE, INK, MUTED, NEUTRAL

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
        h, w = df["height_cm"].dropna(), df["weight_kg"].dropna()
        h_lo, h_hi = (int(h.min()), int(h.max())) if len(h) else (160, 210)
        w_lo, w_hi = (int(w.min()), int(w.max())) if len(w) else (70, 140)
        height = c1.slider("Height (cm)", h_lo, h_hi, (h_lo, h_hi), key="gr_h")
        weight = c2.slider("Weight (kg)", w_lo, w_hi, (w_lo, w_hi), key="gr_w")
        games = c3.slider("Minimum games", 0, 20, 0, key="gr_g")
        keep_unknown = c4.checkbox("Keep players with unknown age, height or weight", value=True, key="gr_unknown")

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
    picks = [box.selectbox(f"Stat {n + 1}", stats, index=stats.index(defaults[n]), format_func=fmt, key=f"vn_{n}")
             for n, box in enumerate((c1, c2, c3))]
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
        st.warning(f"No recorded numbers for {', '.join(empty)} in this selection.")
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
            "Lists": len(key), "Player": row["player_name"], "Season": int(row["year"]),
            "Competition": row["competition"], "Team": row["team_name"], "Position": row["pos_group"],
            "Age": row["age"], "Mins": int(row["minutes_played_total"]),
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


COMBO_PRESETS = {
    "Custom Axes": None,
    "Workhorse x Efficiency (Carries/80 vs Metres/Carry)": ("carries", "Per 80", "av_gain", "Per 80"),
    "Volume x Elusiveness (Carries/80 vs Defenders Beaten/80)": ("carries", "Per 80", "defenders_beaten", "Per 80"),
    "Breakdown Engine (Tackles/80 vs Turnovers Won/80)": ("tackles", "Per 80", "turnovers_won", "Per 80"),
    "Playmaker Volume x Creation (Passes/80 vs Try Assists/80)": ("passes", "Per 80", "try_assist", "Per 80"),
}


def tab_graph(df: pd.DataFrame, arch: pd.DataFrame, directory: pd.DataFrame, min_mins: int) -> None:
    st.subheader("Graph Explorer")
    chart = st.radio("Chart", ["Scatter plot", "Venn diagram"], horizontal=True, key="gr_chart")
    if chart == "Venn diagram":
        venn_view(df, arch, min_mins)
        return
    stat_keys = list(PROFILE_AXES) + ALL_TRACKED_STATS + ["lineout_actions"]
    fmt = lambda k: PROFILE_AXES.get(k, STAT_LABELS.get(k, k))  # noqa: E731
    preset = st.selectbox("Combo preset (Analytical Freak shortcuts)", list(COMBO_PRESETS), key="gr_preset")
    preset_vals = COMBO_PRESETS[preset]
    c1, c2, c3, c4 = st.columns([1.5, 1, 1.5, 1])
    x_def = preset_vals[0] if preset_vals else "tackles"
    y_def = preset_vals[2] if preset_vals else "carries"
    xk_def = VALUE_TYPES.index(preset_vals[1]) if preset_vals else 0
    yk_def = VALUE_TYPES.index(preset_vals[3]) if preset_vals else 0
    x_stat = c1.selectbox("X axis", stat_keys, index=stat_keys.index(x_def), format_func=fmt, key=f"gr_x_{preset}")
    x_kind = c2.selectbox("X value", VALUE_TYPES, index=xk_def, key=f"gr_xk_{preset}", disabled=x_stat in PROFILE_AXES)
    y_stat = c3.selectbox("Y axis", stat_keys, index=stat_keys.index(y_def), format_func=fmt, key=f"gr_y_{preset}")
    y_kind = c4.selectbox("Y value", VALUE_TYPES, index=yk_def, key=f"gr_yk_{preset}", disabled=y_stat in PROFILE_AXES)
    filtered = graph_filters(df, arch, min_mins)

    c1, c2, c3, c4 = st.columns([1.2, 1, 2, 1])
    colour_by = c1.selectbox("Colour by", ["Position", "Forwards/Backs", "Team", "Season", "Competition", "Loose forward role", "None"], key="gr_colour")
    label_n = c2.slider("Label top players", 0, 30, 10, key="gr_label")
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
    colour_cols = {"Position": "pos_group", "Forwards/Backs": "unit", "Team": "team_name", "Competition": "competition", "Loose forward role": "_role"}
    plot["_season"] = plot["year"].astype(str)
    colour = None if colour_by == "None" else "_season" if colour_by == "Season" else colour_cols[colour_by]
    plot["_age"] = plot["age"].map(lambda a: "unknown" if pd.isna(a) else f"{a:.1f}")
    fig = px.scatter(
        plot, x="_x", y="_y", color=colour,
        custom_data=["player_name", "team_name", "year", "competition", "pos_group", "minutes_played_total", "_age"],
        labels={"_x": x_label, "_y": y_label, "pos_group": "Position", "unit": "Unit", "team_name": "Team", "competition": "Competition", "_role": "Role", "_season": "Season"},
    )
    fig.update_traces(
        marker=dict(size=9, opacity=0.75, line=dict(width=0.5, color=HAIRLINE)),
        hovertemplate="<b>%{customdata[0]}</b><br>%{customdata[1]} · %{customdata[2]} %{customdata[3]}<br>"
        "%{customdata[4]} · %{customdata[5]:.0f} mins · age %{customdata[6]}<br>" + x_label + ": %{x:.2f}<br>" + y_label + ": %{y:.2f}<extra></extra>",
    )
    med_x, med_y = plot["_x"].median(), plot["_y"].median()
    if guides:
        fig.add_vline(x=med_x, line_dash="dot", line_color=NEUTRAL, opacity=0.75)
        fig.add_hline(y=med_y, line_dash="dot", line_color=NEUTRAL, opacity=0.75)
    varied = plot["_x"].std() > 0 and plot["_y"].std() > 0
    r = float(np.corrcoef(plot["_x"], plot["_y"])[0, 1]) if varied else np.nan
    if trend and varied:
        slope, intercept = np.polyfit(plot["_x"], plot["_y"], 1)
        xs = np.array([plot["_x"].min(), plot["_x"].max()])
        fig.add_trace(go.Scatter(x=xs, y=slope * xs + intercept, mode="lines", name="Trend", hoverinfo="skip", line=dict(color=INK, width=2, dash="dash")))
    if varied and label_n:
        spread = ((plot["_x"] - med_x) / plot["_x"].std()) ** 2 + ((plot["_y"] - med_y) / plot["_y"].std()) ** 2
        top = plot.loc[spread.nlargest(label_n).index]
        multi = plot["year"].nunique() > 1
        texts = top["player_name"] + (" " + top["year"].astype(str).str[2:].radd("'") if multi else "")
        fig.add_trace(go.Scatter(x=top["_x"], y=top["_y"], mode="text", text=texts, textposition="top center", textfont=dict(size=11, color=MUTED), showlegend=False, hoverinfo="skip"))
    if marked:
        ids = directory.loc[directory["label"].isin(marked), "player_id"]
        spot = plot[plot["player_id"].isin(ids)]
        if len(spot):
            multi = plot["year"].nunique() > 1
            texts = spot["player_name"] + (" " + spot["year"].astype(str).str[2:].radd("'") if multi else "")
            fig.add_trace(go.Scatter(x=spot["_x"], y=spot["_y"], mode="markers+text", text=texts, textposition="top center", name="Highlighted", hoverinfo="skip",
                                     textfont=dict(size=13, color=ALERT), marker=dict(size=15, color="rgba(0,0,0,0)", line=dict(width=2.5, color=ALERT))))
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
        "Player": plot["player_name"], "Season": plot["year"], "Competition": plot["competition"],
        "Team": plot["team_name"], "Position": plot["pos_group"], "Age": plot["age"],
        "Mins": plot["minutes_played_total"].astype(int), x_label: plot["_x"].round(2), y_label: plot["_y"].round(2),
    })
    if x_label == y_label:
        table = table.loc[:, ~table.columns.duplicated()]
    st.download_button("Download this data as CSV", table.to_csv(index=False).encode("utf-8-sig"), "graph_data.csv", "text/csv", key="gr_csv")
    show_table(table.sort_values(y_label, ascending=False), height=380)
