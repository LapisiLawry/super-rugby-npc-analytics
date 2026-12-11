"""Silver Fern Almanac pitch CSS and right-hand Ones To Watch / Freaks player card renderer."""

from __future__ import annotations

import html
from urllib.parse import quote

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

DIAMOND = "#1D5B86"
PRODIGY = "#5B2C6F"

_CHALK_SVG = quote(
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 160" preserveAspectRatio="none">'
    '<line x1="0" y1="12" x2="100" y2="12" stroke="rgba(244,241,234,0.28)" stroke-width="0.8"/>'
    '<line x1="0" y1="38" x2="100" y2="38" stroke="rgba(244,241,234,0.22)" stroke-width="0.6" stroke-dasharray="3 2"/>'
    '<line x1="0" y1="80" x2="100" y2="80" stroke="rgba(244,241,234,0.34)" stroke-width="0.9"/>'
    '<circle cx="50" cy="80" r="6" fill="none" stroke="rgba(244,241,234,0.28)" stroke-width="0.7"/>'
    '<line x1="0" y1="122" x2="100" y2="122" stroke="rgba(244,241,234,0.22)" stroke-width="0.6" stroke-dasharray="3 2"/>'
    '<line x1="0" y1="148" x2="100" y2="148" stroke="rgba(244,241,234,0.28)" stroke-width="0.8"/>'
    '</svg>'
)

PITCH_CSS = f"""
<style>
[class*="st-key-rugby-pitch"] {{
  background-image:
    url("data:image/svg+xml,{_CHALK_SVG}"),
    repeating-linear-gradient(to bottom, #1B4332 0px, #1B4332 64px, #1F4B38 64px, #1F4B38 128px);
  background-size: 100% 100%, 100% 128px;
  border: 2px solid #161618;
  border-radius: 6px;
  padding: 36px 20px 44px;
  min-height: 640px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  box-shadow: inset 0 0 0 2px rgba(244, 241, 234, 0.24);
}}
[class*="st-key-rugby-pitch"] button {{
  border-radius: 4px !important;
  font-family: {FONT_MONO} !important;
  font-size: 13.5px !important;
  font-weight: 600 !important;
  padding: 8px 6px !important;
  min-height: 62px !important;
  transition: transform 0.1s ease;
}}
[class*="st-key-rugby-pitch"] button:hover {{ transform: translateY(-1px); }}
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
.st-key-otw_pos_8, .st-key-otw_pos_15, .st-key-frk_pos_8, .st-key-frk_pos_15 {{ margin-top: 26px; }}
[class*="st-key-otw-lists"] button {{
  justify-content: flex-start !important;
  text-align: left !important;
  font-family: "DM Sans", sans-serif !important;
  font-size: 13px !important;
  padding: 6px 10px !important;
  min-height: 34px !important;
  border-radius: 3px !important;
}}
[class*="st-key-otw-lists"] button[kind="secondary"] {{ background-color: {SURFACE} !important; color: {INK} !important; border: 1px solid {HAIRLINE} !important; }}
[class*="st-key-otw-lists"] [class*="st-key-tier_prodigy_"] button[kind="secondary"] {{ background-color: #F5EFF8 !important; border-left: 4px solid {PRODIGY} !important; }}
[class*="st-key-otw-lists"] [class*="st-key-tier_rising_"] button[kind="secondary"] {{ background-color: #FBF6EA !important; border-left: 4px solid {OCHRE} !important; }}
[class*="st-key-otw-lists"] [class*="st-key-tier_diamond_"] button[kind="secondary"] {{ background-color: #EFF5FA !important; border-left: 4px solid {DIAMOND} !important; }}
[class*="st-key-otw-lists"] [class*="st-key-tier_otw_"] button[kind="secondary"],
[class*="st-key-otw-lists"] [class*="st-key-freak_row_"] button[kind="secondary"] {{ border-left: 4px solid {POUNAMU} !important; }}
[class*="st-key-otw-lists"] button[kind="primary"] {{ background-color: #161618 !important; color: {CANVAS} !important; border: 1px solid #161618 !important; }}
</style>
"""


def _twin_block_html(dossier: dict, otw_meta: dict | None) -> str:
    rows = []
    for lbl, frame in (("Same Comp", dossier.get("similar_same")), (dossier.get("other_comp", "Cross-Comp"), dossier.get("similar_cross"))):
        if frame is not None and not frame.empty:
            t = frame.iloc[0]
            rows.append(
                f"<div class='oc-item'><span><b>{html.escape(str(lbl))}:</b> {html.escape(str(t['Player']))} "
                f"({int(t['Season'])}, {html.escape(str(t['Team']))})</span>"
                f"<span class='oc-num'>{html.escape(str(t['Match Strength']))} · {t['Similarity %']}%</span></div>"
            )
    cc_note = str(otw_meta.get("cross_comp_note") or "").strip() if otw_meta else ""
    cc_html = f"<div class='oc-cc'><strong>Cross-Comp Proof:</strong> {html.escape(cc_note)}</div>" if cc_note else ""
    if not rows and not cc_html:
        return ""
    body = "".join(rows) if rows else "<div class='oc-muted'>No qualifying fluid twins.</div>"
    return f"<div class='oc-twins'><div class='oc-h'>Closest Fluid Twins &amp; Proof</div>{body}{cc_html}</div>"


def _signals_block_html(otw_meta: dict | None) -> str:
    sigs = otw_meta.get("signals") if otw_meta else None
    if not isinstance(sigs, dict) or not sigs:
        return ""
    cnt = int(otw_meta.get("signal_count", sum(sigs.values())))
    tot = int(otw_meta.get("signal_total", len(sigs)))
    tier_k = otw_meta.get("otw_tier", "")
    if tier_k == "Prodigy" and otw_meta.get("rs_cutoff"):
        hdr = f"PRODIGY EVIDENCE · TOP {otw_meta['rs_cutoff']} OF {otw_meta['qual_pool_n']} · {cnt}/{tot} SIGNALS"
    elif tier_k == "Rising Star" and otw_meta.get("rs_cutoff"):
        hdr = f"TOP {otw_meta['rs_cutoff']} OF {otw_meta['qual_pool_n']} QUALIFIED · {cnt}/{tot} SIGNALS"
    else:
        hdr = f"PROSPECT EVIDENCE · {cnt}/{tot} SIGNALS"
    chips = "".join(
        f"<span class='{'oc-sig-on' if v else 'oc-sig-off'}'>{'✓' if v else '✗'} {html.escape(k)}</span>"
        for k, v in sigs.items()
    )
    note = (
        "<div class='oc-sig-note'>Under 250m floor: held in One To Watch until sample grows.</div>"
        if otw_meta.get("under_250_guard")
        else ("<div class='oc-sig-note'>Top-3 per position Diamond cap reached.</div>" if otw_meta.get("diamond_capped") else "")
    )
    return f"<div class='oc-sigs'><div class='oc-h'>{html.escape(hdr)}</div><div class='oc-sig-row'>{chips}</div>{note}</div>"


def otw_player_card_html(
    df: pd.DataFrame, row: pd.Series, dossier: dict, narrative: str, otw_meta: dict | None = None, jersey_split: str = ""
) -> str:
    """Extended Silver Fern Almanac player card with 3-tier OTW badges, Sports OVR, Twins & Verdict."""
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
        f"#{pos_rank} of {pos_n} {pos_plural}" + (f" ({pct_val:.0f}th %ile)" if pd.notna(pct_val) else "")
        if bool(row.get("rating_qualified"))
        else f"Low-Min Per-80: {p80:.0f} ({int(row['minutes_played_total'])}m)"
    )
    at_pct = row.get("all_time_pos_pct", np.nan)
    at_line = (
        f"<br><span style='color:{INK};font-weight:500'>{ordinal(float(at_pct))} %ile of all {html.escape(str(row['competition']))} seasons</span>"
        if pd.notna(at_pct) else ""
    )

    h_s = f"{row['height_cm']:.0f}cm" if pd.notna(row.get("height_cm")) else "-"
    w_s = f"{row['weight_kg']:.0f}kg" if pd.notna(row.get("weight_kg")) else "-"
    bio_html = f"{h_s}/{w_s}"
    if bool(row.get("biometrics_reconciled")):
        rh = f"{row['height_cm_raw']:.0f}cm" if pd.notna(row.get("height_cm_raw")) else "-"
        rw = f"{row['weight_kg_raw']:.0f}kg" if pd.notna(row.get("weight_kg_raw")) else "-"
        bio_html = f"<span class='hv'>{h_s}/{w_s}*{tip(f'Reconciled from {rh}/{rw}')}</span>"
    age_s = f"{row['age']:.1f}y" if pd.notna(row.get("age")) else "-"

    pills = []
    otw_tier = str(otw_meta.get("otw_tier") or "") if otw_meta else ""
    if otw_tier == "Prodigy":
        pills.append("<span class='oc-prodigy'>👑 PRODIGY</span>")
    elif otw_tier == "Rising Star":
        pills.append("<span class='oc-rising'>⭐</span>")
    elif otw_tier == "Diamond Prospect":
        pills.append("<span class='oc-diamond'>💎 DIAMOND PROSPECT</span>")
    elif otw_tier == "One To Watch":
        pills.append("<span class='oc-otw-green'>ONE TO WATCH</span>")
    if str(dossier.get("freak_tag") or "").strip():
        pills.append("<span class='oc-freak'>STATISTICAL FREAK</span>")
    if str(dossier.get("player_type_tag") or "").strip():
        pills.append(f"<span class='oc-type'>{html.escape(str(dossier['player_type_tag']).upper())}</span>")
    if str(dossier.get("plays_like") or "").strip():
        pills.append(f"<span class='oc-role'>{html.escape(str(dossier['plays_like']))}</span>")
    if otw_meta and otw_meta.get("otw_reason"):
        pills.append(f"<span class='oc-otw-sub'>{html.escape(str(otw_meta['otw_reason']).upper())}</span>")
    pills_html = f"<div class='oc-pills'>{''.join(pills)}</div>" if pills else ""

    weights = POSITION_AREA_WEIGHTS.get(row.get("rating_group") or row["pos_group"], {})
    bars = [
        f"<div class='oc-ra'><span class='oc-rl'>{area}</span>"
        f"<span class='oc-rt'><span class='oc-rf' style='width:{max(pct, 2):.0f}%;background:{bar_colour(pct)}'></span></span>"
        f"<span class='oc-rn'>{pct:.0f}</span></div>"
        for area in sorted(RATING_AREAS, key=lambda a: -weights.get(a, 0))
        if weights.get(area, 0) > 0 and pd.notna(pct := row.get(f"area_{area}", np.nan))
    ]
    strengths_html = "".join(
        f"<div class='oc-item'><span style='color:{POUNAMU};font-weight:600'>{html.escape(s['label'])}</span>"
        f"<span class='oc-num'>{s['value']:.2f}/80 · {s['pct']:.0f}th</span></div>"
        for s in (dossier.get("strengths") or [])[:4]
    ) or "<div class='oc-muted'>Under minimum event sample for strengths.</div>"
    weak_html = "".join(
        f"<div class='oc-item'><span style='color:{ALERT};font-weight:600'>{html.escape(w['label'])}</span>"
        f"<span class='oc-num'>{w['value']:.1f}% · {w['pct']:.0f}th</span></div>"
        for w in (dossier.get("weaknesses") or [])[:3]
    ) or "<div class='oc-muted'>No rate watch-outs &lt;= 35th %ile.</div>"

    jsplit = jersey_split or (str(otw_meta.get("jersey_split") or "") if otw_meta else "")
    lineup_line = f"<br><span style='color:{INK};font-weight:600'>Lineups: {html.escape(jsplit)}</span>" if jsplit else ""

    return (
        f"<style>.oc-card{{background:{SURFACE};border-left:4px solid {club};border-top:1px solid {HAIRLINE};"
        f"border-bottom:1px solid {HAIRLINE};padding:18px 20px}}"
        f".oc-kick{{font-size:10px;font-weight:700;letter-spacing:.08em;color:{club};text-transform:uppercase}}"
        f".oc-name{{font-family:{FONT_DISPLAY};font-size:36px;line-height:1.05;color:{INK};margin:2px 0 8px}}"
        f".oc-pills{{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:12px}}"
        f".oc-prodigy{{background:{PRODIGY};color:{CANVAS};font-family:{FONT_MONO};font-size:10px;font-weight:700;padding:2px 7px;border-radius:3px}}"
        f".oc-rising{{background:{OCHRE};color:{CANVAS};font-family:{FONT_MONO};font-size:10px;font-weight:700;padding:2px 7px;border-radius:3px}}"
        f".oc-diamond{{background:{DIAMOND};color:{CANVAS};font-family:{FONT_MONO};font-size:10px;font-weight:700;padding:2px 7px;border-radius:3px}}"
        f".oc-otw-green{{background:{POUNAMU};color:{CANVAS};font-family:{FONT_MONO};font-size:10px;font-weight:700;padding:2px 7px;border-radius:3px}}"
        f".oc-freak{{background:{INK};color:{CANVAS};font-family:{FONT_MONO};font-size:10px;font-weight:700;padding:2px 7px;border-radius:3px}}"
        f".oc-type{{border:1px solid {club};color:{club};font-family:{FONT_MONO};font-size:10px;font-weight:600;padding:2px 7px;border-radius:3px}}"
        f".oc-role{{background:{LINEN};color:{INK};font-family:{FONT_MONO};font-size:10px;font-weight:600;padding:2px 7px;border-radius:3px}}"
        f".oc-otw-sub{{border:1px solid {HAIRLINE};color:{MUTED};font-family:{FONT_MONO};font-size:10px;font-weight:700;padding:2px 7px;border-radius:3px}}"
        f".oc-ovr{{display:flex;align-items:center;gap:14px;padding:12px 0;border-top:1px solid {HAIRLINE};border-bottom:1px solid {HAIRLINE}}}"
        f".oc-score{{font-family:{FONT_MONO};font-size:34px;font-weight:700;color:{CANVAS};padding:8px 14px;border-radius:3px;line-height:1}}"
        f".oc-meta{{font-family:{FONT_MONO};font-size:11px;color:{MUTED};line-height:1.45}}"
        f".oc-idx{{display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:6px;"
        f"padding:8px 0;border-bottom:1px solid {HAIRLINE};font-family:{FONT_MONO};font-size:11px;color:{MUTED}}}"
        f".oc-idx b{{color:{INK}}}.oc-sigs{{padding:10px 0;border-bottom:1px solid {HAIRLINE}}}"
        f".oc-sig-row{{display:flex;flex-wrap:wrap;gap:5px}}"
        f".oc-sig-on{{background:#E6F0EB;color:{POUNAMU};border:1px solid {POUNAMU};font-family:{FONT_MONO};font-size:10px;font-weight:700;padding:2px 6px;border-radius:3px}}"
        f".oc-sig-off{{background:{CANVAS};color:{MUTED};border:1px solid {HAIRLINE};font-family:{FONT_MONO};font-size:10px;padding:2px 6px;border-radius:3px}}"
        f".oc-sig-note{{margin-top:5px;font-family:{FONT_MONO};font-size:10px;color:{MUTED}}}.oc-bars{{padding:12px 0;border-bottom:1px solid {HAIRLINE}}}"
        f".oc-ra{{display:flex;align-items:center;gap:8px;font-size:11px;margin:4px 0}}"
        f".oc-rl{{width:94px;color:{INK}}}.oc-rt{{flex:1;height:6px;background:{LINEN};border-radius:2px;display:block}}"
        f".oc-rf{{display:block;height:6px;border-radius:2px}}.oc-rn{{width:24px;text-align:right;font-family:{FONT_MONO};color:{INK}}}"
        f".oc-sw{{display:grid;grid-template-columns:1fr 1fr;gap:14px;padding:12px 0;border-bottom:1px solid {HAIRLINE}}}"
        f".oc-twins{{padding:10px 0;border-bottom:1px solid {HAIRLINE}}}"
        f".oc-cc{{margin-top:6px;font-family:{FONT_MONO};font-size:11px;color:{DIAMOND}}}"
        f".oc-h{{font-size:10px;font-weight:700;letter-spacing:.07em;text-transform:uppercase;color:{MUTED};margin-bottom:5px}}"
        f".oc-item{{display:flex;justify-content:space-between;gap:6px;font-size:11px;margin-bottom:4px}}"
        f".oc-num{{font-family:{FONT_MONO};color:{MUTED};white-space:nowrap}}.oc-muted{{font-size:11px;color:{MUTED}}}"
        f".oc-verdict{{padding-top:12px;font-size:13px;line-height:1.55;color:{INK}}}" + TOOLTIP_CSS + "</style>"
        f"<div class='oc-card'>"
        f"<div class='oc-kick'>{int(row['year'])} {html.escape(str(row['competition']).upper())} · {html.escape(str(row['team_name']).upper())} · {html.escape(str(row['pos_group']).upper())}</div>"
        f"<div class='oc-name'>{html.escape(str(row['player_name']))}</div>{pills_html}"
        f"<div class='oc-ovr'><div class='oc-score' style='background:{badge_bg}'>{ovr:.0f}</div>"
        f"<div class='oc-meta'><strong style='color:{INK}'>{html.escape(tier)}</strong> · Sports OVR · {html.escape(rank_str)}"
        f"{at_line}<br>{age_s} · {bio_html} · {int(row['total_games'])} gms · {int(row['minutes_played_total'])} mins{lineup_line}</div></div>"
        f"<div class='oc-idx'><span>50-CENTERED IMPACT INDEX</span>"
        f"<span><b>{imp:.0f}</b> Impact · <b>{p80:.0f}</b> Per 80 · <b>{tot:.0f}</b> Season Total</span></div>"
        f"{_signals_block_html(otw_meta)}"
        f"<div class='oc-bars'><div class='oc-h'>Position Rating Areas</div>{''.join(bars)}</div>"
        f"<div class='oc-sw'><div><div class='oc-h'>Strengths</div>{strengths_html}</div>"
        f"<div><div class='oc-h'>Watch-Outs</div>{weak_html}</div></div>"
        f"{_twin_block_html(dossier, otw_meta)}"
        f"<div class='oc-verdict'><div class='oc-h'>Scout Verdict</div>{html.escape(narrative)}</div></div>"
    )
