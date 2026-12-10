"""Ones To Watch XV positional filtering, prospect scoring, and data-grounded scout narratives."""

from __future__ import annotations

import numpy as np
import pandas as pd

from rugby_platform.analytics.similarity import find_similar, target_vector
from rugby_platform.config import POSITION_AREA_WEIGHTS, SIMILARITY_CORE_FEATURES

XV_POSITIONS: dict[int, dict[str, str]] = {
    1: {"code": "LHP", "label": "Loosehead Prop", "pos_group": "Prop", "note": "Opta groups Loosehead (1) and Tighthead (3) under Prop."},
    2: {"code": "HK", "label": "Hooker", "pos_group": "Hooker", "note": ""},
    3: {"code": "THP", "label": "Tighthead Prop", "pos_group": "Prop", "note": "Opta groups Loosehead (1) and Tighthead (3) under Prop."},
    4: {"code": "LK", "label": "Lock (4)", "pos_group": "Lock", "note": "Opta groups 4 and 5 under Lock."},
    5: {"code": "LK", "label": "Lock (5)", "pos_group": "Lock", "note": "Opta groups 4 and 5 under Lock."},
    6: {"code": "BSF", "label": "Blindside Flanker", "pos_group": "Loose Forward", "raw_position": "Flanker", "arch_bias": "blindside", "note": "Flankers leaning Blindside / Enforcer / Carrying profile (Opta groups 6 and 7 as Flanker)."},
    7: {"code": "OSF", "label": "Openside Flanker", "pos_group": "Loose Forward", "raw_position": "Flanker", "arch_bias": "openside", "note": "Flankers leaning Openside / Breakdown / Tackling profile (Opta groups 6 and 7 as Flanker)."},
    8: {"code": "N8", "label": "Number 8", "pos_group": "Loose Forward", "raw_position": "Number 8", "note": ""},
    9: {"code": "HB", "label": "Halfback", "pos_group": "Halfback", "note": ""},
    10: {"code": "10", "label": "First Five-Eighth", "pos_group": "First Five", "note": ""},
    11: {"code": "LW", "label": "Left Wing", "pos_group": "Wing", "raw_position": "Left Wing", "note": ""},
    12: {"code": "IC", "label": "Second Five-Eighth", "pos_group": "Midfield", "note": "Opta groups 12 and 13 under Centre."},
    13: {"code": "OC", "label": "Centre", "pos_group": "Midfield", "note": "Opta groups 12 and 13 under Centre."},
    14: {"code": "RW", "label": "Right Wing", "pos_group": "Wing", "raw_position": "Right Wing", "note": ""},
    15: {"code": "FB", "label": "Full Back", "pos_group": "Full Back", "note": ""},
}

UNDERLYING_TRAITS = [
    ("carries_p80", "carries"),
    ("defenders_beaten_p80", "defenders beaten"),
    ("clean_breaks_p80", "clean breaks"),
    ("try_assist_p80", "try assists"),
    ("passes_p80", "passes"),
    ("tackles_p80", "tackles"),
    ("turnovers_won_p80", "turnovers won"),
    ("lineout_catches_p80", "lineout catches"),
]


def filter_jersey_pool(
    season_df: pd.DataFrame, jersey: int, arch: pd.DataFrame | None = None
) -> tuple[pd.DataFrame, str]:
    """Filter a competition-season slice down to the requested XV jersey number (1-15)."""
    meta = XV_POSITIONS[jersey]
    note = meta.get("note", "")
    pool = season_df[season_df["pos_group"] == meta["pos_group"]].copy()

    raw_pos = meta.get("raw_position")
    if raw_pos and "raw_position" in pool.columns:
        exact = pool[pool["raw_position"] == raw_pos]
        if len(exact) >= 4:
            pool = exact
        else:
            note = f"{note} Showing all {meta['pos_group']}s (fewer than 4 {raw_pos}s)."

    bias = meta.get("arch_bias")
    if bias and len(pool) >= 8:
        if arch is not None and not arch.empty and "primary" in arch.columns:
            prim = arch["primary"].reindex(pool.index).fillna("")
            if bias == "openside":
                mask = prim.str.contains("Openside|Breakdown|Tackle", case=False, regex=True) | (
                    pool.get("area_Breakdown", pd.Series(50, index=pool.index)).fillna(50)
                    >= pool.get("area_Carrying", pd.Series(50, index=pool.index)).fillna(50)
                )
            else:
                mask = prim.str.contains("Blindside|Enforcer|Carrier|Workhorse|hybrid", case=False, regex=True) | (
                    pool.get("area_Carrying", pd.Series(50, index=pool.index)).fillna(50)
                    > pool.get("area_Breakdown", pd.Series(50, index=pool.index)).fillna(50)
                )
            sub = pool[mask]
            if len(sub) >= 5:
                pool = sub
        elif "area_Breakdown" in pool.columns and "area_Carrying" in pool.columns:
            mask = (
                pool["area_Breakdown"].fillna(50) >= pool["area_Carrying"].fillna(50)
                if bias == "openside"
                else pool["area_Carrying"].fillna(50) > pool["area_Breakdown"].fillna(50)
            )
            sub = pool[mask]
            if len(sub) >= 5:
                pool = sub

    return pool, note.strip()


def _prior_p80_lookup(df: pd.DataFrame, year: int) -> dict[tuple[str, str], float]:
    prev = df[(df["year"] == year - 1) & (df["minutes_played_total"] >= 120)]
    if prev.empty or "rating_per80" not in prev.columns:
        return {}
    return {
        (r["player_id"], r["competition"]): float(r["rating_per80"])
        for _, r in prev.dropna(subset=["rating_per80"]).iterrows()
    }


def _row_view(r: pd.Series, role_df: pd.DataFrame, extra: dict | None = None) -> dict:
    rinfo = role_df.loc[r.name] if r.name in role_df.index else {}
    out = {
        "row_id": r["row_id"],
        "player_id": r["player_id"],
        "player_name": r["player_name"],
        "team_name": r["team_name"],
        "competition": r["competition"],
        "year": int(r["year"]),
        "age": float(r["age"]) if pd.notna(r.get("age")) else None,
        "minutes": int(r["minutes_played_total"]),
        "impact_rating": round(float(r["impact_rating"]), 1) if pd.notna(r.get("impact_rating")) else 50.0,
        "rating_per80": round(float(r["rating_per80"]), 1) if pd.notna(r.get("rating_per80")) else 50.0,
        "rating_pct": round(float(r["rating_pct"]), 0) if pd.notna(r.get("rating_pct")) else 50.0,
        "player_type_tag": rinfo.get("player_type_tag", f"All-Round {r['pos_group']}"),
        "freak_tag": rinfo.get("freak_tag", ""),
        "plays_like": rinfo.get("plays_like_label", f"Plays like {r['pos_group']}"),
    }
    if extra:
        out.update(extra)
    return out


def build_otw_board(
    df: pd.DataFrame,
    feat_df: pd.DataFrame,
    role_df: pd.DataFrame,
    arch: pd.DataFrame | None,
    competition: str,
    year: int,
    jersey: int,
    min_mins: int = 300,
    top_n: int = 7,
) -> dict:
    """Build Top Performers and Ones To Watch lists for a competition, season, and jersey (1-15)."""
    season_df = df[df["year"] == year] if competition == "Both" else df[(df["year"] == year) & (df["competition"] == competition)]
    pool, pool_note = filter_jersey_pool(season_df, jersey, arch=arch)
    career_mins = df.groupby("player_id")["minutes_played_total"].sum().to_dict()
    prior_p80 = _prior_p80_lookup(df, year)

    qual = pool[(pool["minutes_played_total"] >= min_mins) & pool["impact_rating"].notna()].sort_values(
        "impact_rating", ascending=False
    )
    top_rows = qual.head(top_n)
    top_ids = set(top_rows["player_id"])
    top_list = [_row_view(r, role_df, {"rank": idx + 1}) for idx, (_, r) in enumerate(top_rows.iterrows())]

    cand_pool = pool[(pool["minutes_played_total"] >= 100) & (~pool["player_id"].isin(top_ids))].copy()
    if cand_pool.empty:
        cand_pool = pool[(pool["minutes_played_total"] >= 80) & (~pool["player_id"].isin(top_ids))].copy()

    # Pool trait percentiles (for underlying talent signal even on low-minute players)
    trait_pcts: dict[str, pd.Series] = {}
    ref_pool = pool[pool["minutes_played_total"] >= min(min_mins, 160)]
    for col, _ in UNDERLYING_TRAITS:
        if col in pool.columns and len(ref_pool[col].dropna()) >= 4:
            vals = ref_pool[col].dropna()
            trait_pcts[col] = pool[col].map(lambda v: float((vals <= v).mean() * 100.0) if pd.notna(v) else np.nan)

    sr_star_ids = set(
        df[(df["competition"] == "Super Rugby") & (df["minutes_played_total"] >= 300) & (df.get("impact_rating", pd.Series(0)) >= 70)][
            "row_id"
        ]
    )

    scored = []
    for _, r in cand_pool.iterrows():
        age = float(r["age"]) if pd.notna(r.get("age")) else 24.0
        mins = float(r["minutes_played_total"])
        c_mins = float(career_mins.get(r["player_id"], mins))
        p80 = float(r["rating_per80"]) if pd.notna(r.get("rating_per80")) else 50.0
        yoy_m = float(r["yoy_minutes_delta"]) if pd.notna(r.get("yoy_minutes_delta")) else 0.0
        prev = prior_p80.get((r["player_id"], r["competition"]))
        yoy_p80 = (p80 - prev) if prev is not None else 0.0

        # Veteran guard: exclude established veterans unless showing a major U26 breakout
        is_breakout = yoy_p80 >= 12.0 and c_mins < 2200 and age <= 25.5
        if (age > 25.0 or c_mins >= 2500) and not is_breakout:
            continue

        youth_sig = max(0.0, (24.5 - age) * 6.5) + max(0.0, p80 - 45.0) * 0.75 if age <= 24.0 else max(0.0, p80 - 52.0) * 0.45
        spark_sig = (max(0.0, p80 - 52.0) * 1.15) if mins < min_mins else 0.0
        growth_sig = max(0.0, yoy_p80 * 1.2) + (max(0.0, yoy_m / 25.0) if p80 >= 52 else 0.0)

        weights = POSITION_AREA_WEIGHTS.get(str(r.get("rating_group") or r["pos_group"]), {})
        elite_areas = sum(
            1 for area, w in weights.items() if w > 0 and pd.notna(r.get(f"area_{area}")) and float(r[f"area_{area}"]) >= 80.0
        )
        standout_traits = [
            lbl for col, lbl in UNDERLYING_TRAITS
            if col in trait_pcts and pd.notna(trait_pcts[col].get(r.name, np.nan)) and float(trait_pcts[col].loc[r.name]) >= 84.0
        ]
        trait_sig = elite_areas * 5.0 + len(standout_traits) * 3.5
        total_score = youth_sig + spark_sig + growth_sig + trait_sig

        if mins < min_mins and p80 >= 58.0:
            reason = "Low-Min Spark"
        elif yoy_p80 >= 10.0 or (yoy_m >= 150 and p80 >= 54.0):
            reason = "High-Growth Riser"
        elif age <= 22.8 and p80 >= 52.0:
            reason = "U23 Breakout"
        elif standout_traits or elite_areas >= 2:
            reason = "Elite Underlying"
        else:
            reason = "Rising Prospect"

        scored.append((total_score, reason, yoy_p80, yoy_m, c_mins, standout_traits, r))

    # Fallback if veteran guard filtered everyone out (keeps every jersey populated)
    if not scored and not cand_pool.empty:
        for _, r in cand_pool.head(top_n).iterrows():
            p80 = float(r["rating_per80"]) if pd.notna(r.get("rating_per80")) else 50.0
            c_mins = float(career_mins.get(r["player_id"], r["minutes_played_total"]))
            scored.append((p80, "Next Best in Pool", 0.0, 0.0, c_mins, [], r))

    scored.sort(key=lambda x: x[0], reverse=True)

    # Check Super Rugby star-twin upside for top candidates
    otw_list = []
    for base_score, reason, yoy_p80, yoy_m, c_mins, traits, r in scored[: max(top_n + 4, 12)]:
        star_twin = ""
        bonus = 0.0
        try:
            vec = target_vector(df, feat_df, [r["row_id"]], SIMILARITY_CORE_FEATURES)
            matches = find_similar(
                df, feat_df, vec, r["pos_group"], unit=r["unit"], exclude_player=r["player_id"],
                comp="Super Rugby", min_mins=300, scope_mode="Fluid Cluster", body_weight=0.20, top_n=10,
            )
            stars = matches[matches["row_id"].isin(sr_star_ids) & matches["Match Strength"].isin(["Near Twin", "Strong"])]
            if not stars.empty:
                st0 = stars.iloc[0]
                star_twin = f"{st0['Player']} '{str(st0['Season'])[2:]} ({st0['Similarity %']}%)"
                bonus = 6.0 if st0["Match Strength"] == "Near Twin" else 3.5
                if reason == "Rising Prospect":
                    reason = "Star-Twin Upside"
        except Exception:
            pass

        otw_list.append((
            base_score + bonus,
            _row_view(
                r,
                role_df,
                {
                    "otw_score": round(base_score + bonus, 1),
                    "otw_reason": reason,
                    "yoy_p80_delta": round(yoy_p80, 1),
                    "yoy_mins_delta": round(yoy_m, 0),
                    "career_mins": int(c_mins),
                    "star_twin": star_twin,
                    "standout_traits": traits[:3],
                },
            ),
        ))

    otw_list.sort(key=lambda x: x[0], reverse=True)
    return {
        "jersey_meta": XV_POSITIONS[jersey],
        "pool_note": pool_note,
        "top_performers": top_list,
        "ones_to_watch": [item for _, item in otw_list[:top_n]],
    }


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
    p80 = float(row.get("rating_per80", 50) or 50)
    rpct = float(row.get("rating_pct", 50) or 50)

    if otw_meta:
        reason = otw_meta.get("otw_reason", "Rising Prospect")
        s1 = (
            f"A {age_txt}{ptype} for {team} ({yr} {comp}), {name} earns a Ones To Watch nod "
            f"under '{reason}' with a {p80:.0f} per-80 rating across {mins} minutes (Ovr {imp:.0f})."
        )
    elif freak:
        s1 = (
            f"An Analytical Freak at {team} ({yr} {comp}), this {age_txt}{ptype} holds an elite "
            f"{imp:.0f} Impact Rating ({_ord(rpct)} percentile in role) across {mins} minutes."
        )
    else:
        s1 = (
            f"Playing as a {ptype} for {team} ({yr} {comp}), {name} carries an Impact Rating of "
            f"{imp:.0f} ({_ord(rpct)} percentile in role, {p80:.0f} per-80) over {mins} minutes."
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
            s2 = f"His profile aligns with {dossier.get('plays_like', row['pos_group'])}."

    parts3 = []
    if otw_meta and otw_meta.get("yoy_p80_delta", 0) >= 6:
        parts3.append(f"his per-80 rating jumped +{otw_meta['yoy_p80_delta']:.0f} points year-on-year")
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
