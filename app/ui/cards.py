"""Rating cards, Savant-style mirrored tables, and masthead re-exports."""

from __future__ import annotations

import html

import numpy as np
import pandas as pd

from rugby_platform.analytics import rating_ranks
from rugby_platform.config import (
    LOWER_IS_BETTER,
    POSITION_AREA_WEIGHTS,
    POSITION_PLURALS,
    RATING_AREAS,
    SCOUT_SECTIONS,
    STAT_LABELS,
)
from ui.masthead import player_masthead_html, scout_ledger_html
from ui.tables import TOOLTIP_CSS, bar_colour, ordinal, season_label, tip
from ui.theme import (
    ALERT,
    CANVAS,
    FONT_DISPLAY,
    FONT_MONO,
    HAIRLINE,
    INK,
    LINEN,
    MUTED,
    POUNAMU,
    SLATE_BLUE,
    SURFACE,
)

__all__ = [
    "mirrored_html", "ovr_tier_badge", "player_masthead_html",
    "rating_card", "scout_ledger_html", "scouting_html", "sports_ovr_value",
]


def sports_ovr_value(row: pd.Series) -> float:
    """Return Sports OVR (55-99), falling back to 74 + 8*(imp-50)/15 when absent."""
    raw = row.get("sports_ovr", np.nan)
    if pd.notna(raw):
        return float(np.clip(float(raw), 55.0, 99.0))
    imp = float(row.get("impact_rating", 50.0) or 50.0)
    return float(np.clip(74.0 + 8.0 * (imp - 50.0) / 15.0, 55.0, 99.0))


def ovr_tier_badge(ovr: float) -> tuple[str, str]:
    """Unified Sports OVR tier label and hex colour matching ratings.ovr_tier."""
    for floor, label, colour in ((90, "Elite", POUNAMU), (85, "Excellent", SLATE_BLUE), (79, "Standout", "#4A6B5D"), (71, "Solid", INK)):
        if ovr >= floor:
            return label, colour
    return "Developing", ALERT


def rating_card(df: pd.DataFrame, row: pd.Series) -> str:
    """Render Sports OVR headline card with All-Time %ile and 50-centered Impact Index strip."""
    if pd.isna(row.get("impact_rating", np.nan)):
        return "<div>No rating this season.</div>"
    imp = float(row["impact_rating"])
    p80 = float(row.get("rating_per80", 50.0) if pd.notna(row.get("rating_per80")) else 50.0)
    tot = float(row.get("rating_total", 50.0) if pd.notna(row.get("rating_total")) else 50.0)
    ovr = sports_ovr_value(row)
    tier, badge_bg = ovr_tier_badge(ovr)
    pct_val = row.get("rating_pct", np.nan)
    pct_badge = f" ({pct_val:.0f}th %ile)" if pd.notna(pct_val) else ""
    (pos_rank, pos_n), (all_rank, all_n) = rating_ranks(df, row)
    qualified = bool(row["rating_qualified"])
    group = POSITION_PLURALS.get(row["rating_group"], "players")
    ranks = (
        f"#{pos_rank} of {pos_n} {group}{pct_badge} · #{all_rank} of {all_n} in competition"
        if qualified
        else "Provisional: under qualifying minutes floor"
    )
    at_pct = row.get("all_time_pos_pct", np.nan)
    at_line = (
        f"<div class='sm' style='color:{INK};font-weight:500'>"
        f"{ordinal(float(at_pct))} %ile of all {html.escape(str(row['competition']))} seasons</div>"
        if pd.notna(at_pct)
        else ""
    )
    share = row.get("team_value_share", np.nan)
    team = str(row["team_name"]).split(" / ")[0]
    owner = f"{team}'" if team.endswith("s") else f"{team}'s"
    share_text = f"{share:.1f}% of {owner} squad value" if pd.notna(share) else ""
    weights = POSITION_AREA_WEIGHTS.get(row["rating_group"], {})
    bars = []
    for area in sorted(RATING_AREAS, key=lambda a: -weights.get(a, 0)):
        pct = row.get(f"area_{area}", np.nan)
        if weights.get(area, 0) == 0 or pd.isna(pct):
            continue
        bars.append(
            f"<div class='ra'><span class='rl'>{area} <span style='color:{MUTED}'>{weights[area]}%</span></span>"
            f"<span class='rt'><span class='rf' style='width:{max(pct, 1):.0f}%;background:{bar_colour(pct)}'></span></span>"
            f"<span class='rn'>{pct:.0f}</span></div>"
        )
    return (
        f"<style>.rc{{border-top:2px solid {INK};border-bottom:1px solid {HAIRLINE};background:{SURFACE};"
        f"padding:14px 18px;margin-bottom:8px}}"
        f".rc .top{{display:flex;gap:18px;align-items:center;flex-wrap:wrap;margin-bottom:10px}}"
        f".rc .big{{font-family:{FONT_MONO};font-size:44px;font-weight:600;line-height:1;color:{CANVAS};"
        f"padding:10px 16px;border-radius:3px;font-variant-numeric:tabular-nums}}"
        f".rc .tt{{font-family:{FONT_DISPLAY};font-size:26px;line-height:1.05;color:{INK}}}"
        f".rc .sm{{font-size:12px;color:{MUTED};margin-top:2px}}"
        f".rc .idx{{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:12px;"
        f"padding:8px 0;margin-bottom:10px;border-top:1px solid {HAIRLINE};border-bottom:1px solid {HAIRLINE}}}"
        f".rc .idx-lbl{{font-size:11px;font-weight:600;text-transform:uppercase;letter-spacing:.06em;color:{MUTED}}}"
        f".rc .parts{{display:flex;gap:24px}}"
        f".rc .p b{{display:block;font-family:{FONT_MONO};font-size:20px;color:{INK};font-variant-numeric:tabular-nums}}"
        f".rc .p{{font-size:10px;text-transform:uppercase;letter-spacing:.05em;color:{MUTED}}}"
        f".rc .ra{{display:flex;align-items:center;gap:10px;font-size:12px;margin:3px 0}}.rc .rl{{width:120px;color:{INK}}}"
        f".rc .rt{{flex:1;height:8px;background:{LINEN};border-radius:2px;display:block;position:relative}}"
        f".rc .rf{{display:block;height:8px;border-radius:2px}}"
        f".rc .rn{{width:28px;text-align:right;font-family:{FONT_MONO};font-variant-numeric:tabular-nums;color:{INK}}}</style>"
        f"<div class='rc'><div class='top'><div class='big' style='background:{badge_bg}'>{ovr:.0f}</div>"
        f"<div><div class='tt'>{html.escape(tier)}</div>"
        f"<div class='sm'>Sports OVR · {html.escape(str(row['player_name']))} {season_label(row)}</div>"
        f"<div class='sm'>{html.escape(ranks)}</div>{at_line}<div class='sm'>{html.escape(share_text)}</div></div></div>"
        f"<div class='idx'><span class='idx-lbl'>50-Centered Impact Index</span>"
        f"<div class='parts'><div class='p'><b>{imp:.0f}</b>Impact</div>"
        f"<div class='p'><b>{p80:.0f}</b>Per 80</div>"
        f"<div class='p'><b>{tot:.0f}</b>Season Total</div></div></div>"
        + "".join(bars)
        + "</div>"
    )


def scouting_html(rows: list[dict]) -> str:
    css = (
        f"<style>.sr{{width:100%;border-collapse:collapse;font-size:13px;margin-bottom:10px}}"
        f".sr th{{text-align:left;padding:10px 8px 5px;font-size:11px;letter-spacing:.06em;text-transform:uppercase;"
        f"color:{MUTED};border-bottom:1.5px solid {INK}}}"
        f".sr td{{padding:5px 8px;border-bottom:1px solid {HAIRLINE};vertical-align:middle;color:{INK}}}"
        f".sr .num{{text-align:right;white-space:nowrap;font-family:{FONT_MONO};font-variant-numeric:tabular-nums}}"
        f".sr .rail{{display:flex;align-items:center;gap:8px}}"
        f".sr .track{{flex:1;background:{LINEN};height:10px;position:relative;border-radius:2px}}"
        f".sr .mid{{position:absolute;left:50%;top:0;bottom:0;width:1px;background:{HAIRLINE}}}"
        f".sr .fill{{height:10px;border-radius:2px}}"
        f".sr .tag{{width:26px;text-align:right;font-family:{FONT_MONO};font-size:12px;font-weight:600;color:{INK}}}"
        + TOOLTIP_CSS
        + "</style>"
    )
    body = ["<table class='sr'><colgroup><col style='width:34%'><col style='width:11%'><col style='width:11%'><col></colgroup>"]
    section = None
    for row in rows:
        if row["section"] != section:
            section = row["section"]
            body.append(f"<tr><th>{html.escape(section)}</th><th class='num'>Per 80</th><th class='num'>Season</th><th>Percentile</th></tr>")
        per80 = f"{row['value']:.1f}%" if row["rate"] and row["stat"].endswith(("pct", "percent")) else f"{row['value']:.2f}"
        total = "–" if row["rate"] else f"{row['total']:.0f}"
        label = row["label"] + (" *" if row["lower_better"] else "")
        pct = float(row["pct"])
        best = " Rank 1 is the fewest." if row["lower_better"] else ""
        p80_tip = f"{row['rank_p80']} {row['group']} per 80.{best}"
        bar_tip = f"{row['rank_p80']} {row['group']} per 80 · {ordinal(pct)} percentile"
        total_cell = "<td class='num'>–</td>" if row["rate"] else f"<td class='num hv'>{total}{tip(row['rank_total'] + ' ' + row['group'] + ' for the season.' + best)}</td>"
        col = bar_colour(pct)
        body.append(
            f"<tr><td>{html.escape(label)}</td><td class='num hv'>{per80}{tip(p80_tip)}</td>{total_cell}"
            f"<td class='hv'><div class='rail'><div class='track'><div class='mid'></div>"
            f"<div class='fill' style='width:{max(pct, 1):.0f}%;background:{col}'></div></div>"
            f"<span class='tag' style='color:{col}'>{pct:.0f}</span></div>{tip(bar_tip)}</td></tr>"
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
    color_a: str | None = None,
    color_b: str | None = None,
) -> tuple[str, int, int]:
    by_a, by_b = {r["stat"]: r for r in rows_a}, {r["stat"]: r for r in rows_b}
    ca, cb = color_a or POUNAMU, color_b if (color_b and color_b != (color_a or POUNAMU)) else ALERT
    css = (
        f"<style>.mr{{width:100%;border-collapse:collapse;font-size:13px;margin-bottom:10px}}"
        f".mr td,.mr th{{padding:4px 6px;border-bottom:1px solid {HAIRLINE};vertical-align:middle}}"
        f".mr th{{font-size:11px;letter-spacing:.06em;text-transform:uppercase;color:{MUTED};border-bottom:1.5px solid {INK};padding-top:10px}}"
        f".mr .stat{{text-align:center;white-space:nowrap;color:{INK}}}.mr .val{{white-space:nowrap;font-family:{FONT_MONO};font-variant-numeric:tabular-nums;color:{MUTED}}}"
        f".mr .pc{{font-family:{FONT_MONO};font-variant-numeric:tabular-nums;width:34px}}.mr .l{{text-align:right}}.mr .r{{text-align:left}}"
        f".mr .lead{{font-weight:700;color:{INK}}}.mr .trk{{background:{LINEN};height:12px;display:flex;border-radius:2px}}"
        f".mr .trk.left{{justify-content:flex-end}}.mr .fl{{height:12px;border-radius:2px}}" + TOOLTIP_CSS + "</style>"
    )
    body = [
        "<table class='mr'><colgroup><col style='width:9%'><col style='width:5%'><col style='width:23%'>"
        "<col style='width:26%'><col style='width:23%'><col style='width:5%'><col style='width:9%'></colgroup>",
        f"<tr><td colspan='3' class='l' style='border:0;font-weight:700;color:{ca}'>{html.escape(name_a)}</td><td style='border:0'></td>"
        f"<td colspan='3' class='r' style='border:0;font-weight:700;color:{cb}'>{html.escape(name_b)}</td></tr>",
    ]
    fmt = lambda r: "n/r" if r is None else (f"{r['value']:.1f}%" if r["rate"] and r["stat"].endswith(("pct", "percent")) else f"{r['value']:.2f}")  # noqa: E731
    rank_tip = lambda r: "" if r is None else tip(f"{r['rank_p80']} {r['group']} per 80" + ("" if r["rate"] else f" · Season total {r['total']:.0f} ({r['rank_total']})") + (" · Rank 1 is the fewest" if r["lower_better"] else ""))  # noqa: E731
    bar_tip = lambda r: "" if r is None else tip(f"{r['rank_p80']} {r['group']} per 80 · {ordinal(r['pct'])} percentile")  # noqa: E731
    leads_a = leads_b = 0
    for section, stats in (layout or SCOUT_SECTIONS).items():
        if section not in sections:
            continue
        shown = [s for s in stats if s in by_a or s in by_b]
        if not shown:
            continue
        shared = [s for s in shown if s in by_a and s in by_b]
        left = f"{np.mean([by_a[s]['pct'] for s in shared]):.0f}" if shared else ""
        right = f"{np.mean([by_b[s]['pct'] for s in shared]):.0f}" if shared else ""
        body.append(f"<tr><th class='l' colspan='2'>Avg {left}</th><th></th><th class='stat'>{html.escape(section)}</th><th></th><th class='r' colspan='2'>Avg {right}</th></tr>")
        for stat in shown:
            ra, rb = by_a.get(stat), by_b.get(stat)
            pa, pb = (ra["pct"] if ra else np.nan), (rb["pct"] if rb else np.nan)
            a_ahead, b_ahead = bool(ra and rb and pa > pb), bool(ra and rb and pb > pa)
            leads_a, leads_b = leads_a + int(a_ahead), leads_b + int(b_ahead)
            bar_a = f"<div class='fl' style='width:{max(pa, 1):.0f}%;background:{ca};opacity:{1 if a_ahead else .5}'></div>" if ra else ""
            bar_b = f"<div class='fl' style='width:{max(pb, 1):.0f}%;background:{cb};opacity:{1 if b_ahead else .5}'></div>" if rb else ""
            label = STAT_LABELS.get(stat, stat) + (" *" if stat in LOWER_IS_BETTER else "")
            body.append(
                f"<tr><td class='val l hv'>{fmt(ra)}{rank_tip(ra)}</td><td class='pc l {'lead' if a_ahead else ''}'>{'' if not ra else f'{pa:.0f}'}</td>"
                f"<td class='hv'><div class='trk left'>{bar_a}</div>{bar_tip(ra)}</td><td class='stat'>{html.escape(label)}</td>"
                f"<td class='hv'><div class='trk'>{bar_b}</div>{bar_tip(rb)}</td><td class='pc r {'lead' if b_ahead else ''}'>{'' if not rb else f'{pb:.0f}'}</td>"
                f"<td class='val r hv'>{fmt(rb)}{rank_tip(rb)}</td></tr>"
            )
    body.append("</table>")
    return css + "".join(body), leads_a, leads_b
