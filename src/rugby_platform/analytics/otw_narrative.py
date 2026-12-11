"""Data-grounded scout narrative builder for Scout Dossier, OTW & Statistical Freaks."""

from __future__ import annotations

import numpy as np
import pandas as pd


def _ord(val: float) -> str:
    n = int(round(val))
    suf = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suf}"


def build_scout_narrative(row: pd.Series, dossier: dict, otw_meta: dict | None = None) -> str:
    """Write 3-4 human-readable scouting sentences backed purely by Gold stats and growth metrics."""
    name = str(row["player_name"])
    team = str(row["team_name"])
    comp = str(row["competition"])
    yr = int(row["year"])
    mins = int(row["minutes_played_total"])
    age_txt = f"{row['age']:.1f}-year-old " if pd.notna(row.get("age")) else ""
    raw_ptype = str(dossier.get("player_type_tag") or row["pos_group"])
    ptype = f"emerging {row['pos_group'].lower()}" if raw_ptype.startswith("Limited Sample") else raw_ptype.lower()
    freak = str(dossier.get("freak_tag") or "")
    imp = float(row.get("impact_rating", 50) or 50)
    ovr = (
        float(row["sports_ovr"])
        if pd.notna(row.get("sports_ovr"))
        else float(np.clip(74.0 + 8.0 * (imp - 50.0) / 15.0, 55.0, 99.0))
    )
    p80 = float(row.get("rating_per80", 50) or 50)
    rpct = float(row.get("rating_pct", 50) or 50)
    at_pct = float(row["all_time_pos_pct"]) if pd.notna(row.get("all_time_pos_pct")) else rpct

    otw_tier = otw_meta.get("otw_tier", "") if otw_meta else ""
    if otw_tier == "Rising Star" or (otw_meta and otw_meta.get("is_dual")):
        rank = otw_meta.get("top_rank", "")
        rk_txt = f"#{rank} at his position and " if rank else ""
        s1 = (
            f"A Rising Star ({rk_txt}'{otw_meta.get('otw_reason', 'Rising')}'), "
            f"this {age_txt}{ptype} for {team} ({yr} {comp}) pairs current Top 10 star output (OVR {ovr:.0f}) "
            f"with major All Blacks upside across {mins} minutes."
        )
    elif otw_tier == "Diamond Prospect":
        reason = otw_meta.get("otw_reason", "Elite Upside")
        s1 = (
            f"A Diamond Prospect for {team} ({yr} {comp}), {name} flashes high-ceiling upside "
            f"under '{reason}' with a {p80:.0f} Per-80 rating across {mins} minutes (OVR {ovr:.0f})."
        )
    elif otw_meta:
        reason = otw_meta.get("otw_reason", "Rising Prospect")
        s1 = (
            f"A {age_txt}{ptype} for {team} ({yr} {comp}), {name} earns a One To Watch nod "
            f"under '{reason}' with a {p80:.0f} Per-80 rating across {mins} minutes (OVR {ovr:.0f})."
        )
    elif freak:
        s1 = (
            f"A Statistical Freak at {team} ({yr} {comp}), this {age_txt}{ptype} posts "
            f"OVR {ovr:.0f} ({_ord(rpct)} season %ile, {_ord(at_pct)} all-time, {p80:.0f} Per-80) across {mins} minutes."
        )
    else:
        s1 = (
            f"Playing as a {ptype} for {team} ({yr} {comp}), {name} posts OVR {ovr:.0f} "
            f"({_ord(rpct)} season %ile, {_ord(at_pct)} all-time, {p80:.0f} Per-80) over {mins} minutes."
        )

    strengths = dossier.get("strengths") or []
    if len(strengths) >= 2:
        a, b = strengths[0], strengths[1]
        s2 = (
            f"He separates himself through {a['label']} ({a['value']:.2f}/80, {_ord(a['pct'])} percentile) "
            f"and {b['label']} ({b['value']:.2f}/80, {_ord(b['pct'])} percentile)."
        )
    elif len(strengths) == 1:
        a = strengths[0]
        s2 = f"His clearest edge is {a['label']} at {a['value']:.2f}/80 ({_ord(a['pct'])} percentile in role)."
    else:
        pos_areas = dossier.get("drivers", {}).get("positives") or []
        if pos_areas:
            top_a = ", ".join(f"{d['area']} ({_ord(d['pct'])})" for d in pos_areas[:2])
            s2 = f"In limited sample, his strongest functional zones are {top_a}."
        else:
            plays_like = str(dossier.get("plays_like") or "").strip()
            s2 = (
                f"His profile aligns with {plays_like}."
                if plays_like
                else f"His profile sits within the standard {row['pos_group']} distribution."
            )

    parts3 = []
    if otw_meta and otw_meta.get("cross_comp_note"):
        parts3.append(f"cross-comp proof shows {otw_meta['cross_comp_note']}")
    if otw_meta and otw_meta.get("yoy_p80_delta", 0) >= 6:
        parts3.append(f"his Per-80 rating jumped +{otw_meta['yoy_p80_delta']:.0f} points year-on-year")
    elif pd.notna(row.get("yoy_minutes_delta")) and float(row["yoy_minutes_delta"]) >= 120:
        parts3.append(f"his workload grew by +{int(row['yoy_minutes_delta'])} minutes year-on-year")

    if otw_meta and otw_meta.get("star_twin"):
        parts3.append(f"his statistical shape mirrors Super Rugby standout {otw_meta['star_twin']}")
    else:
        twins = dossier["similar_cross"] if not dossier["similar_cross"].empty else dossier["similar_same"]
        if not twins.empty:
            t0 = twins.iloc[0]
            parts3.append(
                f"his closest fluid style twin is {t0['Player']} ({int(t0['Season'])} {t0['Comp']}, "
                f"{t0['Match Strength']} {t0['Similarity %']}%)"
            )

    s3 = ("Upside watch: " + " and ".join(parts3) + ".") if parts3 else ""
    if s3:
        s3 = s3[0].upper() + s3[1:]

    weaknesses = dossier.get("weaknesses") or []
    if weaknesses:
        w0 = weaknesses[0]
        s4 = f"Key work-on: {w0['label']} sits at {w0['value']:.1f}% ({_ord(w0['pct'])} percentile in role)."
    else:
        s4 = "No major rate-based defensive or ball-security leaks show up at qualifying volume."

    return " ".join(part for part in (s1, s2, s3, s4) if part)
