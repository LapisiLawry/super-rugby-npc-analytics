"""Shared HTML, Plotly, and Streamlit display helpers."""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from rugby_platform.analytics import rating_ranks, rating_tier
from rugby_platform.config import (
    LOWER_IS_BETTER,
    POSITION_AREA_WEIGHTS,
    POSITION_PLURALS,
    RATING_AREAS,
    SCOUT_SECTIONS,
    STAT_LABELS,
)

TOOLTIP_CSS = (
    ".hv{position:relative;cursor:help}"
    ".hv .tip{display:none;position:absolute;z-index:50;bottom:100%;left:50%;transform:translateX(-50%);margin-bottom:4px;"
    "background:#1c2530;color:#fff;font-size:12px;font-weight:500;line-height:1.35;padding:5px 8px;border-radius:4px;"
    "white-space:nowrap;text-align:left;box-shadow:0 2px 6px rgba(0,0,0,.3);pointer-events:none}"
    ".hv:hover .tip{display:block}"
)

VENN_COLOURS = ["#1f6f8b", "#d1603d", "#5a9e6f"]
VENN_CIRCLES = [(-1.0, 0.6), (1.0, 0.6), (0.0, -1.1)]
VENN_RADIUS = 1.75
VENN_SPOTS = {
    (0,): (-1.75, 1.05),
    (1,): (1.75, 1.05),
    (2,): (0.0, -2.0),
    (0, 1): (0.0, 1.3),
    (0, 2): (-1.17, -0.52),
    (1, 2): (1.17, -0.52),
    (0, 1, 2): (0.0, 0.08),
}
VENN_SHOW = {1: 8, 2: 4, 3: 5}
VENN_SIZE = {1: 12, 2: 11.5, 3: 12}


def stretch() -> dict[str, object]:
    major, minor = (int(x) for x in st.__version__.split(".")[:2])
    return {"width": "stretch"} if (major, minor) >= (1, 50) else {"use_container_width": True}


def show_table(frame: pd.DataFrame, config: dict | None = None, height: int | None = None) -> None:
    kwargs: dict[str, object] = dict(hide_index=True, column_config=config or {}, **stretch())
    if height:
        kwargs["height"] = height
    st.dataframe(frame, **kwargs)


def show_chart(fig: go.Figure) -> None:
    st.plotly_chart(fig, **stretch())


def rank_col(label: str):
    return st.column_config.NumberColumn(label, format="#%d")


def pct_col(label: str):
    return st.column_config.NumberColumn(label, format="%.1f")


def bar_colour(pct: float) -> str:
    if pct >= 90:
        return "#1a7f5a"
    if pct >= 70:
        return "#4aa37b"
    if pct >= 30:
        return "#b08d3c"
    return "#c0533f"


def tip(text: str) -> str:
    return f"<span class='tip'>{text}</span>"


def ordinal(value: float) -> str:
    n = int(round(value))
    suffix = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"


def season_label(row: pd.Series) -> str:
    return f"{int(row['year'])} {row['competition']}"


def clickable_table(frame: pd.DataFrame, config: dict, key: str, height: int) -> int | None:
    kwargs: dict[str, object] = dict(
        hide_index=True, column_config=config, height=height, key=key, on_select="rerun", **stretch()
    )
    try:
        event = st.dataframe(frame, selection_mode="single-cell", **kwargs)
    except Exception:
        event = st.dataframe(frame, selection_mode="single-row", **kwargs)
    chosen = event.selection
    cells = chosen.get("cells", []) if hasattr(chosen, "get") else []
    if cells:
        return int(cells[0][0])
    rows = chosen.get("rows", []) if hasattr(chosen, "get") else []
    return int(rows[0]) if rows else None


def rating_card(df: pd.DataFrame, row: pd.Series) -> str:
    if pd.isna(row.get("impact_rating", np.nan)):
        return "<div>No rating this season.</div>"
    value = float(row["impact_rating"])
    tier, colour = rating_tier(value)
    (pos_rank, pos_n), (all_rank, all_n) = rating_ranks(df, row)
    qualified = bool(row["rating_qualified"])
    group = POSITION_PLURALS.get(row["rating_group"], "players")
    ranks = (
        f"#{pos_rank} of {pos_n} {group} · #{all_rank} of {all_n} in the competition"
        if qualified
        else "Provisional: under the minutes needed to be ranked"
    )
    share = row.get("team_value_share", np.nan)
    team = row["team_name"].split(" / ")[0]
    owner = f"{team}'" if team.endswith("s") else f"{team}'s"
    share_text = f"{share:.1f}% of {owner} team value" if pd.notna(share) else ""
    weights = POSITION_AREA_WEIGHTS.get(row["rating_group"], {})
    bars = []
    for area in sorted(RATING_AREAS, key=lambda a: -weights.get(a, 0)):
        pct = row.get(f"area_{area}", np.nan)
        if weights.get(area, 0) == 0 or pd.isna(pct):
            continue
        bars.append(
            f"<div class='ra'><span class='rl'>{area} <span style='opacity:.6'>{weights[area]}%</span></span>"
            f"<span class='rt'><span class='rf' style='width:{max(pct, 1):.0f}%;background:{bar_colour(pct)}'></span></span>"
            f"<span class='rn'>{pct:.0f}</span></div>"
        )
    return (
        "<style>.rc{border:1px solid rgba(128,128,128,.3);border-radius:8px;padding:14px 18px;margin-bottom:8px}"
        ".rc .top{display:flex;gap:18px;align-items:center;flex-wrap:wrap;margin-bottom:10px}"
        ".rc .big{font-size:52px;font-weight:700;line-height:1;color:#fff;padding:10px 16px;border-radius:8px;font-variant-numeric:tabular-nums}"
        ".rc .tt{font-size:20px;font-weight:700}.rc .sm{font-size:13px;opacity:.8;margin-top:2px}"
        ".rc .parts{display:flex;gap:24px;margin-left:auto}.rc .p b{display:block;font-size:22px;font-variant-numeric:tabular-nums}.rc .p{font-size:12px;opacity:.9}"
        ".rc .ra{display:flex;align-items:center;gap:8px;font-size:12px;margin:2px 0}.rc .rl{width:112px}"
        ".rc .rt{flex:1;height:10px;background:rgba(128,128,128,.16);border-radius:2px;display:block}.rc .rf{display:block;height:10px;border-radius:2px}"
        ".rc .rn{width:24px;text-align:right;font-variant-numeric:tabular-nums}</style>"
        f"<div class='rc'><div class='top'><div class='big' style='background:{colour}'>{value:.0f}</div>"
        f"<div><div class='tt'>{tier}</div><div class='sm'>Impact Rating · {row['player_name']} {season_label(row)}</div>"
        f"<div class='sm'>{ranks}</div><div class='sm'>{share_text}</div></div>"
        f"<div class='parts'><div class='p'><b>{row['rating_per80']:.0f}</b>Per 80</div><div class='p'><b>{row['rating_total']:.0f}</b>Season total</div></div></div>"
        + "".join(bars)
        + "</div>"
    )


def scouting_html(rows: list[dict]) -> str:
    css = (
        "<style>.sr{width:100%;border-collapse:collapse;font-size:14px;margin-bottom:10px}"
        ".sr th{text-align:left;padding:8px 8px 4px;font-size:12px;letter-spacing:.04em;text-transform:uppercase;"
        "opacity:.7;border-bottom:1px solid rgba(128,128,128,.4)}"
        ".sr td{padding:3px 8px;border-bottom:1px solid rgba(128,128,128,.15);vertical-align:middle}"
        ".sr .num{text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums}"
        ".sr .track{background:rgba(128,128,128,.16);height:18px;position:relative;border-radius:2px}"
        ".sr .fill{height:18px;border-radius:2px}"
        ".sr .tag{position:absolute;top:0;left:6px;line-height:18px;font-size:12px;font-weight:600;color:#fff;"
        "text-shadow:0 0 2px rgba(0,0,0,.6)}" + TOOLTIP_CSS + "</style>"
    )
    body = [
        "<table class='sr'><colgroup><col style='width:34%'><col style='width:11%'><col style='width:11%'><col></colgroup>"
    ]
    section = None
    for row in rows:
        if row["section"] != section:
            section = row["section"]
            body.append(
                f"<tr><th>{section}</th><th class='num'>Per 80</th><th class='num'>Season</th><th>Percentile</th></tr>"
            )
        per80 = f"{row['value']:.1f}%" if row["rate"] and row["stat"].endswith(("pct", "percent")) else f"{row['value']:.2f}"
        total = "–" if row["rate"] else f"{row['total']:.0f}"
        label = row["label"] + (" *" if row["lower_better"] else "")
        pct = float(row["pct"])
        best = " Rank 1 is the fewest." if row["lower_better"] else ""
        p80_tip = f"{row['rank_p80']} {row['group']} per 80.{best}"
        bar_tip = f"{row['rank_p80']} {row['group']} per 80 · {ordinal(pct)} percentile"
        total_cell = (
            "<td class='num'>–</td>"
            if row["rate"]
            else f"<td class='num hv'>{total}{tip(row['rank_total'] + ' ' + row['group'] + ' for the season.' + best)}</td>"
        )
        body.append(
            f"<tr><td>{label}</td><td class='num hv'>{per80}{tip(p80_tip)}</td>{total_cell}"
            f"<td class='hv'><div class='track'><div class='fill' style='width:{max(pct, 1):.0f}%;background:{bar_colour(pct)}'></div>"
            f"<span class='tag'>{pct:.0f}</span></div>{tip(bar_tip)}</td></tr>"
        )
    body.append("</table>")
    return css + "".join(body)


def mirrored_html(
    name_a: str,
    name_b: str,
    rows_a: list[dict],
    rows_b: list[dict],
    sections: list[str],
    layout: dict | None = None,
) -> tuple[str, int, int]:
    by_a = {r["stat"]: r for r in rows_a}
    by_b = {r["stat"]: r for r in rows_b}
    ca, cb = "#1f6f8b", "#d1603d"
    css = (
        "<style>.mr{width:100%;border-collapse:collapse;font-size:14px;margin-bottom:10px}"
        ".mr td,.mr th{padding:3px 6px;border-bottom:1px solid rgba(128,128,128,.15);vertical-align:middle}"
        ".mr th{font-size:12px;letter-spacing:.04em;text-transform:uppercase;border-bottom:1px solid rgba(128,128,128,.4);padding-top:9px}"
        ".mr .stat{text-align:center;white-space:nowrap}.mr .val{white-space:nowrap;font-variant-numeric:tabular-nums;opacity:.8}"
        ".mr .pc{font-variant-numeric:tabular-nums;width:34px}.mr .l{text-align:right}.mr .r{text-align:left}"
        ".mr .lead{font-weight:700}.mr .trk{background:rgba(128,128,128,.16);height:16px;display:flex;border-radius:2px}"
        ".mr .trk.left{justify-content:flex-end}.mr .fl{height:16px;border-radius:2px}" + TOOLTIP_CSS + "</style>"
    )
    body = [
        "<table class='mr'><colgroup><col style='width:9%'><col style='width:5%'><col style='width:23%'>"
        "<col style='width:26%'><col style='width:23%'><col style='width:5%'><col style='width:9%'></colgroup>",
        f"<tr><td colspan='3' class='l' style='border:0;font-weight:700;color:{ca}'>{name_a}</td><td style='border:0'></td>"
        f"<td colspan='3' class='r' style='border:0;font-weight:700;color:{cb}'>{name_b}</td></tr>",
    ]

    def fmt(row: dict | None) -> str:
        if row is None:
            return "n/r"
        pct_style = row["rate"] and row["stat"].endswith(("pct", "percent"))
        return f"{row['value']:.1f}%" if pct_style else f"{row['value']:.2f}"

    def rank_tip(row: dict | None) -> str:
        if row is None:
            return ""
        text = f"{row['rank_p80']} {row['group']} per 80"
        if not row["rate"]:
            text += f" · Season total {row['total']:.0f} ({row['rank_total']})"
        if row["lower_better"]:
            text += " · Rank 1 is the fewest"
        return tip(text)

    def bar_tip(row: dict | None) -> str:
        if row is None:
            return ""
        return tip(f"{row['rank_p80']} {row['group']} per 80 · {ordinal(row['pct'])} percentile")

    leads_a = leads_b = 0
    for section, stats in (layout or SCOUT_SECTIONS).items():
        if section not in sections:
            continue
        shown = [s for s in stats if s in by_a or s in by_b]
        if not shown:
            continue
        shared = [s for s in shown if s in by_a and s in by_b]
        avg_a = np.mean([by_a[s]["pct"] for s in shared]) if shared else np.nan
        avg_b = np.mean([by_b[s]["pct"] for s in shared]) if shared else np.nan
        left = f"{avg_a:.0f}" if shared else ""
        right = f"{avg_b:.0f}" if shared else ""
        body.append(
            f"<tr><th class='l' colspan='2'>Avg {left}</th><th></th><th class='stat'>{section}</th><th></th>"
            f"<th class='r' colspan='2'>Avg {right}</th></tr>"
        )
        for stat in shown:
            ra, rb = by_a.get(stat), by_b.get(stat)
            pa = ra["pct"] if ra else np.nan
            pb = rb["pct"] if rb else np.nan
            a_ahead = bool(ra and rb and pa > pb)
            b_ahead = bool(ra and rb and pb > pa)
            leads_a += int(a_ahead)
            leads_b += int(b_ahead)
            bar_a = f"<div class='fl' style='width:{max(pa, 1):.0f}%;background:{ca};opacity:{1 if a_ahead else .55}'></div>" if ra else ""
            bar_b = f"<div class='fl' style='width:{max(pb, 1):.0f}%;background:{cb};opacity:{1 if b_ahead else .55}'></div>" if rb else ""
            label = STAT_LABELS.get(stat, stat) + (" *" if stat in LOWER_IS_BETTER else "")
            body.append(
                f"<tr><td class='val l hv'>{fmt(ra)}{rank_tip(ra)}</td><td class='pc l {'lead' if a_ahead else ''}'>{'' if not ra else f'{pa:.0f}'}</td>"
                f"<td class='hv'><div class='trk left'>{bar_a}</div>{bar_tip(ra)}</td><td class='stat'>{label}</td>"
                f"<td class='hv'><div class='trk'>{bar_b}</div>{bar_tip(rb)}</td><td class='pc r {'lead' if b_ahead else ''}'>{'' if not rb else f'{pb:.0f}'}</td>"
                f"<td class='val r hv'>{fmt(rb)}{rank_tip(rb)}</td></tr>"
            )
    body.append("</table>")
    return css + "".join(body), leads_a, leads_b


def radar_figure(traces: list[tuple[str, list[float]]], labels: list[str]) -> go.Figure:
    colours = ["#1f6f8b", "#d1603d"]
    fig = go.Figure()
    for (name, values), colour in zip(traces, colours):
        fig.add_trace(
            go.Scatterpolar(
                r=values + values[:1],
                theta=labels + labels[:1],
                name=name,
                fill="toself",
                line=dict(color=colour, width=2),
                opacity=0.65,
                hovertemplate="%{theta}: %{r:.0f}<extra>" + name + "</extra>",
            )
        )
    fig.update_layout(
        polar=dict(radialaxis=dict(range=[0, 100], tickvals=[25, 50, 75, 100], tickfont=dict(size=10))),
        margin=dict(l=70, r=70, t=30, b=30),
        height=470,
        legend=dict(orientation="h", yanchor="bottom", y=-0.16, x=0.5, xanchor="center"),
    )
    return fig


def venn_figure(labels: list[str], regions: dict[tuple[int, ...], list[str]]) -> go.Figure:
    fig = go.Figure()
    for (cx, cy), colour in zip(VENN_CIRCLES, VENN_COLOURS):
        fig.add_shape(
            type="circle",
            x0=cx - VENN_RADIUS,
            y0=cy - VENN_RADIUS,
            x1=cx + VENN_RADIUS,
            y1=cy + VENN_RADIUS,
            fillcolor=colour,
            opacity=0.22,
            line=dict(color=colour, width=2),
            layer="below",
        )
    for key, (x, y) in VENN_SPOTS.items():
        members = regions.get(key, [])
        cap = VENN_SHOW[len(key)]
        names = members[:cap]
        lines = [f"<b>{len(members)}</b>"] + names
        if len(members) > cap:
            lines.append(f"+{len(members) - cap} more")
        if not members:
            continue
        fig.add_annotation(
            x=x,
            y=y,
            text="<br>".join(lines),
            showarrow=False,
            align="center",
            borderpad=3,
            font=dict(size=VENN_SIZE[len(key)], color="#1c2530"),
            bgcolor="rgba(255,255,255,.72)",
        )
    title_spots = [(-1.5, 2.55, "right"), (1.5, 2.55, "left"), (0.0, -3.08, "center")]
    for (x, y, anchor), label, colour in zip(title_spots, labels, VENN_COLOURS):
        fig.add_annotation(
            x=x, y=y, text=f"<b>{label}</b>", showarrow=False, xanchor=anchor, font=dict(size=14, color=colour)
        )
    fig.update_xaxes(visible=False, range=[-3.4, 3.4], fixedrange=True)
    fig.update_yaxes(visible=False, range=[-3.3, 2.8], scaleanchor="x", scaleratio=1, fixedrange=True)
    fig.update_layout(height=700, margin=dict(l=0, r=0, t=0, b=0), plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)")
    return fig
