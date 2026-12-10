"""HTML mastheads, scout ledgers, rating cards, and Savant-style mirrored tables."""

from __future__ import annotations

import html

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
    club_colour,
)


def player_masthead_html(row: pd.Series, dossier: dict) -> str:
    """Editorial serif player hero with club rule, player-type / Freak tags, and bio reconciliation note."""
    club = club_colour(row.get("team_name"))
    h_s = f"{row['height_cm']:.0f}cm" if pd.notna(row.get("height_cm")) else "-"
    w_s = f"{row['weight_kg']:.0f}kg" if pd.notna(row.get("weight_kg")) else "-"
    bio_html = f"{h_s} / {w_s}"
    if bool(row.get("biometrics_reconciled")):
        rh = f"{row['height_cm_raw']:.0f}cm" if pd.notna(row.get("height_cm_raw")) else "-"
        rw = f"{row['weight_kg_raw']:.0f}kg" if pd.notna(row.get("weight_kg_raw")) else "-"
        bio_html = f"<span class='hv'>{h_s} / {w_s}*{tip(f'Reconciled from raw Opta {rh} / {rw} via career consensus')}</span>"

    age_s = f"Age {row['age']:.1f}" if pd.notna(row.get("age")) else "Age -"
    yoy_m = row.get("yoy_minutes_delta")
    yoy_txt = f" · YoY Mins {yoy_m:+.0f}" if pd.notna(yoy_m) else ""
    extra = f" · Also listed as {html.escape(str(row['all_names']))}" if row.get("all_names") else ""
    kicker = (
        f"{int(row['year'])} {html.escape(str(row['competition']).upper())} · "
        f"{html.escape(str(row['team_name']).upper())} · {html.escape(str(row['pos_group']).upper())} "
        f"({html.escape(str(row['raw_position']))})"
    )
    freak = str(dossier.get("freak_tag") or "").strip()
    ptype = str(dossier.get("player_type_tag") or "").strip()
    freak_pill = f"<span class='ph-freak'>{html.escape(freak.upper())}</span>" if freak else ""
    type_pill = f"<span class='ph-type'>{html.escape(ptype.upper())}</span>" if ptype else ""
    return (
        f"<style>.ph-wrap{{border-left:4px solid {club};border-top:1px solid {HAIRLINE};"
        f"border-bottom:1px solid {HAIRLINE};padding:12px 0 12px 18px;margin:4px 0 12px}}"
        f".ph-kicker{{font-size:11px;font-weight:600;letter-spacing:.08em;color:{club};margin-bottom:2px}}"
        f".ph-head{{display:flex;align-items:baseline;flex-wrap:wrap;gap:10px;margin:0 0 6px}}"
        f".ph-name{{font-family:{FONT_DISPLAY};font-size:44px;line-height:1.03;color:{INK};margin:0}}"
        f".ph-freak{{background:{POUNAMU};color:{CANVAS};font-family:{FONT_MONO};font-size:11px;font-weight:600;"
        f"letter-spacing:.07em;padding:3px 9px;border-radius:3px;text-transform:uppercase}}"
        f".ph-type{{border:1px solid {club};color:{club};background:{SURFACE};font-family:{FONT_MONO};"
        f"font-size:11px;font-weight:600;letter-spacing:.06em;padding:2px 8px;border-radius:3px;text-transform:uppercase}}"
        f".ph-vitals{{font-family:{FONT_MONO};font-variant-numeric:tabular-nums;font-size:12px;color:{MUTED}}}"
        f".ph-role{{display:inline-block;background:{LINEN};color:{INK};font-size:11px;font-weight:600;"
        f"padding:2px 8px;border-radius:3px;margin-right:8px;font-family:{FONT_MONO}}}"
        + TOOLTIP_CSS
        + "</style>"
        f"<div class='ph-wrap'>"
        f"<div class='ph-kicker'>{kicker}</div>"
        f"<div class='ph-head'><span class='ph-name'>{html.escape(str(row['player_name']))}</span>"
        f"{freak_pill}{type_pill}</div>"
        f"<div class='ph-vitals'>"
        f"<span class='ph-role'>{html.escape(str(dossier.get('plays_like', row['pos_group'])))}</span>"
        f"{bio_html} ({html.escape(str(dossier.get('frame_badge', 'Balanced Frame')))}) · {age_s} · "
        f"{int(row['total_games'])} gms · {int(row['minutes_played_total'])} mins{yoy_txt}{extra}"
        f"</div></div>"
    )


def scout_ledger_html(dossier: dict) -> str:
    """Print-almanac 3-column scout summary separated by 1px vertical hairlines."""
    if dossier["strengths"]:
        s_items = "".join(
            f"<div class='sl-item'><span class='sl-k'>{html.escape(s['label'])}</span>"
            f"<span class='sl-v' style='color:{POUNAMU}'>{s['value']:.2f}/80 · {s['pct']:.0f}th</span>"
            f"<div class='sl-sub'>{html.escape(s['rank'])} · {s['events']} events</div></div>"
            for s in dossier["strengths"]
        )
    else:
        s_items = "<div class='sl-sub'>No stats &gt;= 70th %ile with &gt;= 5 events.</div>"

    if dossier["weaknesses"]:
        w_items = "".join(
            f"<div class='sl-item'><span class='sl-k'>{html.escape(w['label'])}</span>"
            f"<span class='sl-v' style='color:{ALERT}'>{w['value']:.1f}% · {w['pct']:.0f}th</span>"
            f"<div class='sl-sub'>{html.escape(w['rank'])}</div></div>"
            for w in dossier["weaknesses"]
        )
    else:
        w_items = "<div class='sl-sub'>No rate watch-outs &lt;= 35th %ile.</div>"

    twin_blocks = []
    for label_prefix, frame in (("Same comp", dossier["similar_same"]), (dossier["other_comp"], dossier["similar_cross"])):
        if not frame.empty:
            top = frame.iloc[0]
            tc = club_colour(top["Team"])
            twin_blocks.append(
                f"<div class='sl-item' style='border-left:3px solid {tc};padding-left:8px'>"
                f"<span class='sl-k'>{html.escape(label_prefix)} · {html.escape(str(top['Player']))} "
                f"({int(top['Season'])})</span>"
                f"<span class='sl-v'>{top['Similarity %']}%</span>"
                f"<div class='sl-sub'>{html.escape(str(top['Team']))} · {html.escape(str(top['Match Strength']))} · "
                f"{html.escape(str(top['Frame']))}</div></div>"
            )
    t_items = "".join(twin_blocks) if twin_blocks else "<div class='sl-sub'>No qualifying fluid twins.</div>"

    return (
        f"<style>.sl-grid{{display:grid;grid-template-columns:repeat(3,1fr);border-top:1px solid {HAIRLINE};"
        f"border-bottom:1px solid {HAIRLINE};background:{SURFACE};margin:8px 0}}"
        f".sl-col{{padding:12px 16px}}.sl-col+.sl-col{{border-left:1px solid {HAIRLINE}}}"
        f".sl-h{{font-size:11px;font-weight:700;letter-spacing:.07em;text-transform:uppercase;color:{MUTED};margin-bottom:8px}}"
        f".sl-item{{margin-bottom:7px;line-height:1.3}}.sl-k{{font-size:13px;font-weight:600;color:{INK};margin-right:6px}}"
        f".sl-v{{font-family:{FONT_MONO};font-variant-numeric:tabular-nums;font-size:12px;font-weight:600}}"
        f".sl-sub{{font-family:{FONT_MONO};font-size:11px;color:{MUTED}}}"
        f"@media(max-width:780px){{.sl-grid{{grid-template-columns:1fr}}.sl-col+.sl-col{{border-left:0;border-top:1px solid {HAIRLINE}}}}}</style>"
        f"<div class='sl-grid'>"
        f"<div class='sl-col'><div class='sl-h'>Standout Strengths (vs {dossier['pool_size']})</div>{s_items}</div>"
        f"<div class='sl-col'><div class='sl-h'>Rate-Based Watch-Outs</div>{w_items}</div>"
        f"<div class='sl-col'><div class='sl-h'>Closest Fluid + Frame Twins</div>{t_items}</div>"
        f"</div>"
    )


def rating_card(df: pd.DataFrame, row: pd.Series) -> str:
    if pd.isna(row.get("impact_rating", np.nan)):
        return "<div>No rating this season.</div>"
    value = float(row["impact_rating"])
    pct_val = row.get("rating_pct", np.nan)
    pct_badge = f" ({pct_val:.0f}th %ile)" if pd.notna(pct_val) else ""
    tier, _ = rating_tier(value)
    badge_bg = POUNAMU if value >= 72 else SLATE_BLUE if value >= 58 else INK if value >= 44 else ALERT
    (pos_rank, pos_n), (all_rank, all_n) = rating_ranks(df, row)
    qualified = bool(row["rating_qualified"])
    group = POSITION_PLURALS.get(row["rating_group"], "players")
    ranks = (
        f"#{pos_rank} of {pos_n} {group}{pct_badge} · #{all_rank} of {all_n} in competition"
        if qualified
        else "Provisional: under qualifying minutes floor"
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
        f".rc .top{{display:flex;gap:18px;align-items:center;flex-wrap:wrap;margin-bottom:12px}}"
        f".rc .big{{font-family:{FONT_MONO};font-size:44px;font-weight:600;line-height:1;color:{CANVAS};"
        f"padding:10px 16px;border-radius:3px;font-variant-numeric:tabular-nums}}"
        f".rc .tt{{font-family:{FONT_DISPLAY};font-size:26px;line-height:1.05;color:{INK}}}"
        f".rc .sm{{font-size:12px;color:{MUTED};margin-top:2px}}"
        f".rc .parts{{display:flex;gap:24px;margin-left:auto}}"
        f".rc .p b{{display:block;font-family:{FONT_MONO};font-size:22px;color:{INK};font-variant-numeric:tabular-nums}}"
        f".rc .p{{font-size:11px;text-transform:uppercase;letter-spacing:.05em;color:{MUTED}}}"
        f".rc .ra{{display:flex;align-items:center;gap:10px;font-size:12px;margin:3px 0}}.rc .rl{{width:120px;color:{INK}}}"
        f".rc .rt{{flex:1;height:8px;background:{LINEN};border-radius:2px;display:block;position:relative}}"
        f".rc .rf{{display:block;height:8px;border-radius:2px}}"
        f".rc .rn{{width:28px;text-align:right;font-family:{FONT_MONO};font-variant-numeric:tabular-nums;color:{INK}}}</style>"
        f"<div class='rc'><div class='top'><div class='big' style='background:{badge_bg}'>{value:.0f}</div>"
        f"<div><div class='tt'>{html.escape(tier)}</div>"
        f"<div class='sm'>Impact Rating · {html.escape(str(row['player_name']))} {season_label(row)}</div>"
        f"<div class='sm'>{html.escape(ranks)}</div><div class='sm'>{html.escape(share_text)}</div></div>"
        f"<div class='parts'><div class='p'><b>{row['rating_per80']:.0f}</b>Per 80</div>"
        f"<div class='p'><b>{row['rating_total']:.0f}</b>Season total</div></div></div>"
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
    body = [
        "<table class='sr'><colgroup><col style='width:34%'><col style='width:11%'><col style='width:11%'><col></colgroup>"
    ]
    section = None
    for row in rows:
        if row["section"] != section:
            section = row["section"]
            body.append(
                f"<tr><th>{html.escape(section)}</th><th class='num'>Per 80</th><th class='num'>Season</th><th>Percentile</th></tr>"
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
    by_a = {r["stat"]: r for r in rows_a}
    by_b = {r["stat"]: r for r in rows_b}
    ca = color_a or POUNAMU
    cb = color_b if (color_b and color_b != ca) else ALERT
    css = (
        f"<style>.mr{{width:100%;border-collapse:collapse;font-size:13px;margin-bottom:10px}}"
        f".mr td,.mr th{{padding:4px 6px;border-bottom:1px solid {HAIRLINE};vertical-align:middle}}"
        f".mr th{{font-size:11px;letter-spacing:.06em;text-transform:uppercase;color:{MUTED};"
        f"border-bottom:1.5px solid {INK};padding-top:10px}}"
        f".mr .stat{{text-align:center;white-space:nowrap;color:{INK}}}"
        f".mr .val{{white-space:nowrap;font-family:{FONT_MONO};font-variant-numeric:tabular-nums;color:{MUTED}}}"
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
            f"<tr><th class='l' colspan='2'>Avg {left}</th><th></th><th class='stat'>{html.escape(section)}</th><th></th>"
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
