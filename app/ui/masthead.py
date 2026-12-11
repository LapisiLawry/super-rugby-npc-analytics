"""Editorial player masthead and 3-column print-almanac scout ledger HTML renderers."""

from __future__ import annotations

import html

import pandas as pd

from ui.tables import TOOLTIP_CSS, tip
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
    SURFACE,
    club_colour,
)


def player_masthead_html(row: pd.Series, dossier: dict, jersey_summary: str = "") -> str:
    """Editorial serif player hero with club rule, Statistical Freak / style tags, and bio reconciliation note."""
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
    jersey_txt = f" · Lineups: {html.escape(str(jersey_summary))}" if jersey_summary else ""
    kicker = (
        f"{int(row['year'])} {html.escape(str(row['competition']).upper())} · "
        f"{html.escape(str(row['team_name']).upper())} · {html.escape(str(row['pos_group']).upper())} "
        f"({html.escape(str(row['raw_position']))})"
    )
    freak = str(dossier.get("freak_tag") or "").strip()
    ptype = str(dossier.get("player_type_tag") or "").strip()
    plays_like = str(dossier.get("plays_like") or "").strip()
    freak_pill = "<span class='ph-freak'>STATISTICAL FREAK</span>" if freak else ""
    type_pill = f"<span class='ph-type'>{html.escape(ptype.upper())}</span>" if ptype else ""
    role_pill = f"<span class='ph-role'>{html.escape(plays_like)}</span>" if plays_like else ""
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
        f"{role_pill}"
        f"{bio_html} ({html.escape(str(dossier.get('frame_badge', 'Balanced Frame')))}) · {age_s} · "
        f"{int(row['total_games'])} gms · {int(row['minutes_played_total'])} mins{yoy_txt}{jersey_txt}{extra}"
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
