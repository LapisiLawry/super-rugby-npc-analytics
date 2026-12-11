"""Silver Fern Almanac pitch CSS and right-hand Ones To Watch / Freaks player card renderer."""

from __future__ import annotations

import html

import numpy as np
import pandas as pd

from rugby_platform.analytics import rating_ranks
from rugby_platform.config import POSITION_AREA_WEIGHTS, POSITION_PLURALS, RATING_AREAS
from ui.cards import ovr_tier_badge, sports_ovr_value
from ui.tables import TOOLTIP_CSS, bar_colour, ordinal, tip
from ui.theme import (
    ALERT,
    CANVAS,
    FONT_DISPLAY,
    FONT_MONO,
    HAIRLINE,
    INK,
    LINEN,
    MUTED,
    OCHRE,
    POUNAMU,
    SURFACE,
    club_colour,
)

PITCH_CSS = f"""
<style>
[class*="st-key-rugby-pitch"] {{
  background: repeating-linear-gradient(
    to bottom,
    #1B4332 0px, #1B4332 56px,
    #1F4B38 56px, #1F4B38 112px
  );
  border: 2px solid #161618;
  border-radius: 6px;
  padding: 26px 18px 34px;
  position: relative;
  box-shadow: inset 0 0 0 2px rgba(244, 241, 234, 0.24);
}}
[class*="st-key-rugby-pitch"] button {{
  border-radius: 4px !important;
  font-family: {FONT_MONO} !important;
  font-size: 13px !important;
  font-weight: 600 !important;
  padding: 8px 6px !important;
  min-height: 54px !important;
  transition: transform 0.1s ease;
}}
[class*="st-key-rugby-pitch"] button:hover {{
  transform: translateY(-1px);
}}
[class*="st-key-rugby-pitch"] button[kind="secondary"] {{
  background-color: {CANVAS} !important;
  color: {INK} !important;
  border: 1px solid {INK} !important;
}}
[class*="st-key-rugby-pitch"] button[kind="primary"] {{
  background-color: #161618 !important;
  color: {CANVAS} !important;
  border: 2px solid #F4F1EA !important;
  box-shadow: 0 2px 8px rgba(0,0,0,0.35);
}}
.st-key-otw_pos_8, .st-key-otw_pos_15, .st-key-frk_pos_8, .st-key-frk_pos_15 {{
  margin-top: 20px;
}}
[class*="st-key-otw-lists"] button {{
  justify-content: flex-start !important;
  text-align: left !important;
  font-family: "DM Sans", sans-serif !important;
  font-size: 13px !important;
  padding: 7px 10px !important;
  min-height: 36px !important;
  border-radius: 3px !important;
}}
[class*="st-key-otw-lists"] button[kind="secondary"] {{
  background-color: {SURFACE} !important;
  color: {INK} !important;
  border: 1px solid {HAIRLINE} !important;
}}
[class*="st-key-otw-lists"] [class*="st-key-dual_"] button[kind="secondary"] {{
  background-color: #FBF6EA !important;
  border-left: 4px solid {OCHRE} !important;
}}
[class*="st-key-otw-lists"] [class*="st-key-otw_pure_"] button[kind="secondary"] {{
  border-left: 4px solid {POUNAMU} !important;
}}
[class*="st-key-otw-lists"] [class*="st-key-freak_row_"] button[kind="secondary"] {{
  border-left: 4px solid {POUNAMU} !important;
}}
[class*="st-key-otw-lists"] button[kind="primary"] {{
  background-color: #161618 !important;
  color: {CANVAS} !important;
  border: 1px solid #161618 !important;
}}
</style>
"""


def otw_player_card_html(
    df: pd.DataFrame,
    row: pd.Series,
    dossier: dict,
    narrative: str,
    otw_meta: dict | None = None,
) -> str:
    """Compact Silver Fern Almanac player card with tags, Sports OVR, Impact Index, and Verdict."""
    club = club_colour(row.get("team_name"))
    imp = float(row.get("impact_rating", 50) or 50)
    p80 = float(row.get("rating_per80", 50) if pd.notna(row.get("rating_per80")) else 50)
    tot = float(row.get("rating_total", 50) if pd.notna(row.get("rating_total")) else 50)
    ovr = sports_ovr_value(row)
    tier, badge_bg = ovr_tier_badge(ovr)
    pct_val = row.get("rating_pct", np.nan)
    (pos_rank, pos_n), _ = rating_ranks(df, row)
    pos_plural = POSITION_PLURALS.get(row.get("rating_group") or row["pos_group"], "players")
    rank_str = (
        f"#{pos_rank} of {pos_n} {pos_plural}"
        + (f" ({pct_val:.0f}th %ile)" if pd.notna(pct_val) else "")
        if bool(row.get("rating_qualified"))
        else f"Low-Min Per-80: {p80:.0f} ({int(row['minutes_played_total'])}m)"
    )
    at_pct = row.get("all_time_pos_pct", np.nan)
    at_line = (
        f"<br><span style='color:{INK};font-weight:500'>"
        f"{ordinal(float(at_pct))} %ile of all {html.escape(str(row['competition']))} seasons</span>"
        if pd.notna(at_pct)
        else ""
    )

    h_s = f"{row['height_cm']:.0f}cm" if pd.notna(row.get("height_cm")) else "-"
    w_s = f"{row['weight_kg']:.0f}kg" if pd.notna(row.get("weight_kg")) else "-"
    bio_html = f"{h_s}/{w_s}"
    if bool(row.get("biometrics_reconciled")):
        rh = f"{row['height_cm_raw']:.0f}cm" if pd.notna(row.get("height_cm_raw")) else "-"
        rw = f"{row['weight_kg_raw']:.0f}kg" if pd.notna(row.get("weight_kg_raw")) else "-"
        bio_html = f"<span class='hv'>{h_s}/{w_s}*{tip(f'Reconciled from {rh}/{rw}')}</span>"
    age_s = f"{row['age']:.1f}y" if pd.notna(row.get("age")) else "-"

    freak = str(dossier.get("freak_tag") or "").strip()
    ptype = str(dossier.get("player_type_tag") or "").strip()
    plays_like = str(dossier.get("plays_like") or "").strip()
    pills = []
    if otw_meta and otw_meta.get("is_dual"):
        pills.append("<span class='oc-otw'>TOP PERFORMER + OTW</span>")
    if freak:
        pills.append("<span class='oc-freak'>STATISTICAL FREAK</span>")
    if ptype:
        pills.append(f"<span class='oc-type'>{html.escape(ptype.upper())}</span>")
    if plays_like:
        pills.append(f"<span class='oc-role'>{html.escape(plays_like)}</span>")
    if otw_meta and otw_meta.get("otw_reason"):
        pills.append(f"<span class='oc-otw-sub'>OTW · {html.escape(str(otw_meta['otw_reason']).upper())}</span>")
    pills_html = f"<div class='oc-pills'>{''.join(pills)}</div>" if pills else ""

    weights = POSITION_AREA_WEIGHTS.get(row.get("rating_group") or row["pos_group"], {})
    bars = []
    for area in sorted(RATING_AREAS, key=lambda a: -weights.get(a, 0)):
        pct = row.get(f"area_{area}", np.nan)
        if weights.get(area, 0) == 0 or pd.isna(pct):
            continue
        bars.append(
            f"<div class='oc-ra'><span class='oc-rl'>{area}</span>"
            f"<span class='oc-rt'><span class='oc-rf' style='width:{max(pct, 2):.0f}%;background:{bar_colour(pct)}'></span></span>"
            f"<span class='oc-rn'>{pct:.0f}</span></div>"
        )

    strengths_html = "".join(
        f"<div class='oc-item'><span style='color:{POUNAMU};font-weight:600'>{html.escape(s['label'])}</span>"
        f"<span class='oc-num'>{s['value']:.2f}/80 · {s['pct']:.0f}th</span></div>"
        for s in (dossier.get("strengths") or [])[:3]
    ) or "<div class='oc-muted'>Under minimum event sample for strengths.</div>"

    weak_html = "".join(
        f"<div class='oc-item'><span style='color:{ALERT};font-weight:600'>{html.escape(w['label'])}</span>"
        f"<span class='oc-num'>{w['value']:.1f}% · {w['pct']:.0f}th</span></div>"
        for w in (dossier.get("weaknesses") or [])[:2]
    ) or "<div class='oc-muted'>No rate watch-outs &lt;= 35th %ile.</div>"

    return (
        f"<style>.oc-card{{background:{SURFACE};border-left:4px solid {club};border-top:1px solid {HAIRLINE};"
        f"border-bottom:1px solid {HAIRLINE};padding:16px 18px}}"
        f".oc-kick{{font-size:10px;font-weight:700;letter-spacing:.08em;color:{club};text-transform:uppercase}}"
        f".oc-name{{font-family:{FONT_DISPLAY};font-size:34px;line-height:1.05;color:{INK};margin:2px 0 6px}}"
        f".oc-pills{{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:10px}}"
        f".oc-freak{{background:{POUNAMU};color:{CANVAS};font-family:{FONT_MONO};font-size:10px;font-weight:700;padding:2px 7px;border-radius:3px}}"
        f".oc-type{{border:1px solid {club};color:{club};font-family:{FONT_MONO};font-size:10px;font-weight:600;padding:2px 7px;border-radius:3px}}"
        f".oc-role{{background:{LINEN};color:{INK};font-family:{FONT_MONO};font-size:10px;font-weight:600;padding:2px 7px;border-radius:3px}}"
        f".oc-otw{{background:{OCHRE};color:{CANVAS};font-family:{FONT_MONO};font-size:10px;font-weight:700;padding:2px 7px;border-radius:3px}}"
        f".oc-otw-sub{{border:1px solid {OCHRE};color:{OCHRE};font-family:{FONT_MONO};font-size:10px;font-weight:700;padding:2px 7px;border-radius:3px}}"
        f".oc-ovr{{display:flex;align-items:center;gap:14px;padding:10px 0;border-top:1px solid {HAIRLINE};border-bottom:1px solid {HAIRLINE}}}"
        f".oc-score{{font-family:{FONT_MONO};font-size:32px;font-weight:700;color:{CANVAS};padding:6px 12px;border-radius:3px;line-height:1}}"
        f".oc-meta{{font-family:{FONT_MONO};font-size:11px;color:{MUTED};line-height:1.45}}"
        f".oc-idx{{display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:6px;"
        f"padding:7px 0;border-bottom:1px solid {HAIRLINE};font-family:{FONT_MONO};font-size:11px;color:{MUTED}}}"
        f".oc-idx b{{color:{INK}}}"
        f".oc-bars{{padding:10px 0;border-bottom:1px solid {HAIRLINE}}}"
        f".oc-ra{{display:flex;align-items:center;gap:8px;font-size:11px;margin:3px 0}}"
        f".oc-rl{{width:94px;color:{INK}}}.oc-rt{{flex:1;height:6px;background:{LINEN};border-radius:2px;display:block}}"
        f".oc-rf{{display:block;height:6px;border-radius:2px}}.oc-rn{{width:24px;text-align:right;font-family:{FONT_MONO};color:{INK}}}"
        f".oc-sw{{display:grid;grid-template-columns:1fr 1fr;gap:12px;padding:10px 0;border-bottom:1px solid {HAIRLINE}}}"
        f".oc-h{{font-size:10px;font-weight:700;letter-spacing:.07em;text-transform:uppercase;color:{MUTED};margin-bottom:5px}}"
        f".oc-item{{display:flex;justify-content:space-between;gap:6px;font-size:11px;margin-bottom:3px}}"
        f".oc-num{{font-family:{FONT_MONO};color:{MUTED};white-space:nowrap}}"
        f".oc-muted{{font-size:11px;color:{MUTED}}}"
        f".oc-verdict{{padding-top:10px;font-size:13px;line-height:1.5;color:{INK}}}"
        + TOOLTIP_CSS
        + "</style>"
        f"<div class='oc-card'>"
        f"<div class='oc-kick'>{int(row['year'])} {html.escape(str(row['competition']).upper())} · {html.escape(str(row['team_name']).upper())} · {html.escape(str(row['pos_group']).upper())}</div>"
        f"<div class='oc-name'>{html.escape(str(row['player_name']))}</div>"
        f"{pills_html}"
        f"<div class='oc-ovr'>"
        f"<div class='oc-score' style='background:{badge_bg}'>{ovr:.0f}</div>"
        f"<div class='oc-meta'><strong style='color:{INK}'>{html.escape(tier)}</strong> · Sports OVR · {html.escape(rank_str)}"
        f"{at_line}<br>{age_s} · {bio_html} · {int(row['total_games'])} gms · {int(row['minutes_played_total'])} mins</div>"
        f"</div>"
        f"<div class='oc-idx'><span>50-CENTERED IMPACT INDEX</span>"
        f"<span><b>{imp:.0f}</b> Impact · <b>{p80:.0f}</b> Per 80 · <b>{tot:.0f}</b> Season Total</span></div>"
        f"<div class='oc-bars'><div class='oc-h'>Position Rating Areas</div>{''.join(bars)}</div>"
        f"<div class='oc-sw'>"
        f"<div><div class='oc-h'>Strengths</div>{strengths_html}</div>"
        f"<div><div class='oc-h'>Watch-Outs</div>{weak_html}</div>"
        f"</div>"
        f"<div class='oc-verdict'><div class='oc-h'>Scout Verdict</div>{html.escape(narrative)}</div>"
        f"</div>"
    )
