"""HTML scouting reports, rating cards, and mirrored head-to-head comparison tables."""

from __future__ import annotations

import numpy as np
import pandas as pd

from rugby_platform.analytics import rating_ranks, rating_tier
from rugby_platform.config import (
    LOWER_IS_BETTER,
    POSITION_AREA_WEIGHTS,
    POSITION_PLURALS,
    RATING_AREAS,
    SCOUT_SECTIONS,
    STAT_LABELS,
)
from ui.tables import TOOLTIP_CSS, bar_colour, ordinal, season_label, tip


def rating_card(df: pd.DataFrame, row: pd.Series) -> str:
    if pd.isna(row.get("impact_rating", np.nan)):
        return "<div>No rating this season.</div>"
    value = float(row["impact_rating"])
    pct_val = row.get("rating_pct", np.nan)
    pct_badge = f" ({pct_val:.0f}th %ile)" if pd.notna(pct_val) else ""
    tier, colour = rating_tier(value)
    (pos_rank, pos_n), (all_rank, all_n) = rating_ranks(df, row)
    qualified = bool(row["rating_qualified"])
    group = POSITION_PLURALS.get(row["rating_group"], "players")
    ranks = (
        f"#{pos_rank} of {pos_n} {group}{pct_badge} · #{all_rank} of {all_n} in the competition"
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
