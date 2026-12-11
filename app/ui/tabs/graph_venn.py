"""3-Circle Venn Explorer helper view for Graph Explorer."""

from __future__ import annotations

import numpy as np
import pandas as pd
import streamlit as st

from rugby_platform.config import ALL_TRACKED_STATS, RATE_OR_PCT_STATS, STAT_LABELS
from ui.charts import venn_figure
from ui.tables import rank_col, show_chart, show_table


def render_venn_view(df: pd.DataFrame, arch: pd.DataFrame, min_mins: int, filters_fn) -> None:
    """Render the interactive 3-stat Venn diagram and overlap table."""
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
    filtered, summary = filters_fn(df, arch, min_mins)
    st.caption(summary)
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
            "Lists": len(key), "Player": row["player_name"], "Season": int(row["year"]), "Competition": row["competition"],
            "Team": row["team_name"], "Position": row["pos_group"], "Age": row["age"], "Mins": int(row["minutes_played_total"]),
            "_avg": np.nanmean([ranks[s][idx] for s in picks]),
        }
        for stat, col, label in zip(picks, columns, labels):
            record[label] = round(row[col], 2) if pd.notna(row[col]) else None
            record[f"{fmt(stat)} Rank"] = ranks[stat][idx]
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
