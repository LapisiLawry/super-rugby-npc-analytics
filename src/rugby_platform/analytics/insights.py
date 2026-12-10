"""Stakeholder insight engine: Scout Summary, Rating Drivers, #1 Honours, Rare Combos & Records."""

from __future__ import annotations

import numpy as np
import pandas as pd

from rugby_platform.analytics.percentiles import percentile_against, rank_text
from rugby_platform.analytics.similarity import find_similar, target_vector
from rugby_platform.config import (
    ALL_TRACKED_STATS,
    DEFAULT_FLUID_CLUSTER,
    FLUID_CLUSTERS,
    HOOKER_ONLY_STATS,
    LOWER_IS_BETTER,
    POSITION_AREA_WEIGHTS,
    RATE_OR_PCT_STATS,
    RATING_AREAS,
    SIMILARITY_CORE_FEATURES,
    STAT_LABELS,
    WEAKNESS_RATE_STATS,
)

COMBO_DEFINITIONS = [
    ("Workhorse & Efficiency", "carries", "av_gain", 11.0, 5.0),
    ("Volume & Elusiveness", "carries", "defenders_beaten", 10.0, 3.5),
    ("Dual-Threat Playmaker", "passes", "try_assist", 11.0, 0.5),
    ("Breakdown Engine", "tackles", "turnovers_won", 12.0, 1.0),
    ("Shutdown Defender", "tackles", "true_tackle_pct", 12.0, 88.0),
    ("Heavy Carrier", "post_contact_metres", "dominant_carry_percent", 35.0, 30.0),
]


def _confidence_label(minutes: float, events: float, is_rate: bool = False) -> str:
    if is_rate:
        return "High" if minutes >= 500 else "Medium" if minutes >= 300 else "Low (<300m)"
    if minutes >= 500 and events >= 15:
        return "High"
    if minutes >= 300 and events >= 6:
        return "Medium"
    return f"Low ({int(events)} events)"


def rating_driver_breakdown(row: pd.Series) -> dict:
    """Explain why Impact Rating is what it is: percentile, per-80 vs volume drag, and +/- area drivers."""
    group = row.get("rating_group") or row.get("pos_group")
    weights = POSITION_AREA_WEIGHTS.get(group, {})
    drivers = []
    for area in RATING_AREAS:
        w = weights.get(area, 0)
        pct = row.get(f"area_{area}", np.nan)
        if w <= 0 or pd.isna(pct):
            continue
        drivers.append({
            "area": area,
            "weight": int(w),
            "pct": round(float(pct), 1),
            "impact": round((float(pct) - 50.0) * w / 100.0, 1),
        })
    drivers.sort(key=lambda d: d["impact"], reverse=True)

    p80 = float(row.get("rating_per80", np.nan))
    tot = float(row.get("rating_total", np.nan))
    imp = float(row.get("impact_rating", np.nan))
    ovr_raw = row.get("sports_ovr", np.nan)
    ovr = float(ovr_raw) if pd.notna(ovr_raw) else (float(np.clip(74.0 + 8.0 * (imp - 50.0) / 15.0, 55.0, 99.0)) if pd.notna(imp) else np.nan)
    mins = float(row.get("minutes_played_total", 0))
    if pd.notna(p80) and pd.notna(tot) and p80 - tot >= 8:
        vol_note = f"Per-80 level is {p80:.0f}, pulled to {imp:.0f} because 40% of rating reflects {int(mins)}m season volume ({tot:.0f})."
    elif pd.notna(tot) and pd.notna(p80) and tot - p80 >= 8:
        vol_note = f"High durability ({int(mins)}m, season volume {tot:.0f}) lifts rating above per-80 rate ({p80:.0f})."
    else:
        vol_note = f"Balanced between per-80 efficiency ({p80:.0f}) and {int(mins)}m season volume ({tot:.0f})."

    return {
        "impact_rating": imp, "sports_ovr": ovr,
        "rating_pct": float(row.get("rating_pct", np.nan)),
        "all_time_pos_pct": float(row.get("all_time_pos_pct", np.nan)),
        "rating_per80": p80, "rating_total": tot, "volume_note": vol_note,
        "positives": [d for d in drivers if d["pct"] >= 60][:3],
        "negatives": sorted([d for d in drivers if d["pct"] < 45], key=lambda d: d["pct"])[:3],
    }


def _stat_events(row: pd.Series, stat: str) -> float:
    if stat in RATE_OR_PCT_STATS:
        if stat == "true_tackle_pct":
            return float(row.get("total_tackles", 0) or 0)
        if stat in ("av_gain", "av_post_contact_metres", "dominant_carry_percent", "behind_gainline_rate"):
            return float(row.get("carries", 0) or 0)
        return float(row.get("minutes_played_total", 0) or 0) / 80.0
    val = row.get(stat, 0)
    return 0.0 if pd.isna(val) else float(val)


def scout_summary(
    df: pd.DataFrame, feat_df: pd.DataFrame, role_df: pd.DataFrame, row: pd.Series, min_mins: int
) -> dict:
    """Build the 10-second Scout Dossier: Strengths, Rate-Based Weaknesses, Twins, Role & YoY."""
    season_qual = df[(df["competition"] == row["competition"]) & (df["year"] == row["year"]) & (df["minutes_played_total"] >= min_mins)]
    pool = season_qual[season_qual["pos_group"] == row["pos_group"]]
    if len(pool) < 5:
        cname = DEFAULT_FLUID_CLUSTER.get(row["pos_group"])
        pool = season_qual[season_qual["pos_group"].isin(FLUID_CLUSTERS.get(cname, [row["pos_group"]]))]
    in_pool = row["row_id"] in set(pool["row_id"])

    strengths = []
    candidate_stats = [
        s for s in ALL_TRACKED_STATS
        if s not in LOWER_IS_BETTER and not (s in HOOKER_ONLY_STATS and row["pos_group"] != "Hooker")
    ]
    for stat in candidate_stats:
        if stat in ("lineout_catches", "lineout_won_steal") and row["pos_group"] == "Hooker":
            continue
        col = f"{stat}_p80"
        val = row.get(col, np.nan)
        if pd.isna(val) or val <= 0 or col not in pool.columns or pool[col].notna().sum() < 5:
            continue
        events = _stat_events(row, stat)
        if events < 5 and stat not in RATE_OR_PCT_STATS:
            continue
        pct = percentile_against(pool[col], val)
        if pd.notna(pct) and pct >= 70:
            strengths.append({
                "stat": stat, "label": STAT_LABELS.get(stat, stat), "pct": round(float(pct), 1),
                "value": float(val), "rank": rank_text(pool[col], val, False, in_pool),
                "events": int(round(events)), "is_rate": stat in RATE_OR_PCT_STATS,
            })
    strengths.sort(key=lambda x: (-x["pct"], -x["events"]))

    # Weaknesses MUST be rate-based (never raw per-80 error counts that punish high-usage players)
    weaknesses = []
    rate_candidates = ["true_tackle_pct", *WEAKNESS_RATE_STATS]
    for stat in rate_candidates:
        val = row.get(stat, np.nan)
        if pd.isna(val) or stat not in pool.columns or pool[stat].notna().sum() < 5:
            continue
        raw_pct = percentile_against(pool[stat], val)
        if pd.isna(raw_pct):
            continue
        good_pct = 100.0 - raw_pct if stat in LOWER_IS_BETTER else raw_pct
        if good_pct <= 35:
            weaknesses.append({
                "stat": stat, "label": STAT_LABELS.get(stat, stat), "pct": round(float(good_pct), 1),
                "value": float(val), "rank": rank_text(pool[stat], val, stat in LOWER_IS_BETTER, in_pool),
            })
    weaknesses.sort(key=lambda x: x["pct"])

    vec = target_vector(df, feat_df, [row["row_id"]], SIMILARITY_CORE_FEATURES)
    cand_mins = max(min_mins, 400)
    other_comp = "Super Rugby" if row["competition"] == "NPC" else "NPC"
    sim_same = find_similar(
        df, feat_df, vec, row["pos_group"], unit=row["unit"], exclude_player=row["player_id"],
        comp=row["competition"], min_mins=cand_mins, scope_mode="Fluid Cluster", body_weight=0.20, top_n=3,
    )
    sim_cross = find_similar(
        df, feat_df, vec, row["pos_group"], unit=row["unit"], exclude_player=row["player_id"],
        comp=other_comp, min_mins=cand_mins, scope_mode="Fluid Cluster", body_weight=0.20, top_n=3,
    )

    in_roles = row.name in role_df.index
    role_info = role_df.loc[row.name] if in_roles else {}

    def _role_str(col: str, fallback: str) -> str:
        if not in_roles:
            return fallback
        val = role_info.get(col, "")
        return "" if pd.isna(val) else str(val)

    return {
        "strengths": strengths[:4], "weaknesses": weaknesses[:3],
        "similar_same": sim_same, "similar_cross": sim_cross,
        "other_comp": other_comp, "pool_size": len(pool),
        "plays_like": _role_str("plays_like_label", f"Plays like {row['pos_group']}"),
        "frame_badge": _role_str("frame_badge", "Balanced Frame") or "Balanced Frame",
        "player_type_tag": _role_str("player_type_tag", f"All-Round {row['pos_group']}"),
        "freak_tag": _role_str("freak_tag", ""),
        "drivers": rating_driver_breakdown(row),
    }


def honours_and_combos(df: pd.DataFrame, row: pd.Series, min_mins: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Find verified #1-3 Honours (no shared zeros, min event guard) and Rare 2-Stat Combo Clubs."""
    season = df[(df["competition"] == row["competition"]) & (df["year"] == row["year"]) & (df["minutes_played_total"] >= min_mins)]
    cname = DEFAULT_FLUID_CLUSTER.get(row["pos_group"])
    scopes = [
        ("Exact Role", season[season["pos_group"] == row["pos_group"]]),
        (cname or "Cluster", season[season["pos_group"].isin(FLUID_CLUSTERS.get(cname, [row["pos_group"]]))]),
        ("Whole Comp", season),
    ]

    honours = []
    valid_stats = [
        s for s in ALL_TRACKED_STATS
        if s not in LOWER_IS_BETTER and not (s in HOOKER_ONLY_STATS and row["pos_group"] != "Hooker")
    ]
    for scope_name, pool in scopes:
        if len(pool) < 5:
            continue
        for stat in valid_stats:
            col = f"{stat}_p80"
            val = row.get(col, np.nan)
            if pd.isna(val) or val <= 0 or col not in pool.columns:
                continue
            events = _stat_events(row, stat)
            is_rate = stat in RATE_OR_PCT_STATS
            if (not is_rate and events < 5) or (is_rate and events < 15):
                continue
            vals = pool[col].dropna()
            if len(vals) < 5:
                continue
            rank = int((vals > val).sum()) + 1
            if rank <= 3:
                honours.append({
                    "Scope": f"{scope_name} ({len(pool)})", "Stat": STAT_LABELS.get(stat, stat),
                    "Rank": f"#{rank} of {len(vals)}", "Per 80": round(float(val), 2),
                    "Events": int(round(events)) if not is_rate else f"{int(round(events))} att",
                    "Confidence": _confidence_label(float(row["minutes_played_total"]), events, is_rate),
                    "_r": rank, "_n": len(vals),
                })
    honours_df = pd.DataFrame(honours).sort_values(["_r", "_n"], ascending=[True, False]).drop(columns=["_r", "_n"]) if honours else pd.DataFrame()

    # Rare 2-Stat Combo Clubs (Top 15% on BOTH metrics simultaneously in Role or Comp)
    combos = []
    role_pool = season[season["pos_group"] == row["pos_group"]]
    for club_name, s1, s2, floor1, floor2 in COMBO_DEFINITIONS:
        c1 = s1 if s1 in RATE_OR_PCT_STATS else f"{s1}_p80"
        c2 = s2 if s2 in RATE_OR_PCT_STATS else f"{s2}_p80"
        v1, v2 = row.get(c1, np.nan), row.get(c2, np.nan)
        if pd.isna(v1) or pd.isna(v2) or len(role_pool) < 5:
            continue
        p1, p2 = percentile_against(role_pool[c1], v1), percentile_against(role_pool[c2], v2)
        if pd.notna(p1) and pd.notna(p2) and p1 >= 80 and p2 >= 80:
            role_club = role_pool[(role_pool[c1] >= v1 * 0.95) & (role_pool[c2] >= v2 * 0.95)]
            comp_club = season[(season[c1] >= max(floor1, v1 * 0.95)) & (season[c2] >= max(floor2, v2 * 0.95))]
            combos.append({
                "Club": club_name, "Metric A": f"{STAT_LABELS.get(s1, s1)}: {v1:.2f} ({p1:.0f}th)",
                "Metric B": f"{STAT_LABELS.get(s2, s2)}: {v2:.2f} ({p2:.0f}th)",
                "Role Rarity": f"1 of {max(1, len(role_club))} {row['pos_group']}s",
                "Comp Rarity": f"{max(1, len(comp_club))} of {len(season)} players",
            })
    return honours_df, pd.DataFrame(combos)


def first_since_records(df: pd.DataFrame, row: pd.Series, min_mins: int) -> list[str]:
    """Generate verified 'Only player in...' and 'First since...' headlines from Gold history."""
    records: list[str] = []
    same_comp = df[(df["competition"] == row["competition"]) & (df["minutes_played_total"] >= min_mins) & (df["pos_group"] == row["pos_group"])]
    yr = int(row["year"])
    # Check standout 2-stat thresholds across history
    checks = [
        ("carries_p80", "try_assist_p80", 10.0, 0.7, "10+ carries/80 & 0.7+ try assists/80"),
        ("carries_p80", "defenders_beaten_p80", 10.0, 4.0, "10+ carries/80 & 4.0+ defenders beaten/80"),
        ("tackles_p80", "turnovers_won_p80", 13.0, 1.5, "13+ tackles/80 & 1.5+ turnovers won/80"),
        ("metres_p80", "clean_breaks_p80", 75.0, 1.8, "75+ metres/80 & 1.8+ clean breaks/80"),
    ]
    for c1, c2, t1, t2, desc in checks:
        v1, v2 = row.get(c1, np.nan), row.get(c2, np.nan)
        if pd.isna(v1) or pd.isna(v2) or v1 < t1 or v2 < t2:
            continue
        this_yr = same_comp[(same_comp["year"] == yr) & (same_comp[c1] >= t1) & (same_comp[c2] >= t2)]
        prior = same_comp[(same_comp["year"] < yr) & (same_comp[c1] >= t1) & (same_comp[c2] >= t2)]
        if len(this_yr) == 1:
            if prior.empty:
                records.append(f"Only {row['pos_group']} in {row['competition']} history (min {min_mins}m) with {desc}.")
            else:
                last_yr = int(prior["year"].max())
                records.append(f"First {row['pos_group']} in {row['competition']} since {last_yr} with {desc}.")
        elif len(this_yr) <= 3:
            records.append(f"1 of only {len(this_yr)} {row['pos_group']}s in {yr} {row['competition']} with {desc}.")
    return records
