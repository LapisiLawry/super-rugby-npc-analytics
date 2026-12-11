"""Ones To Watch XV positional filtering and prospect scoring."""

from __future__ import annotations

import math

import numpy as np
import pandas as pd

from rugby_platform.analytics.otw_narrative import build_scout_narrative
from rugby_platform.analytics.similarity import find_similar, target_vector
from rugby_platform.config import POSITION_AREA_WEIGHTS, SIMILARITY_CORE_FEATURES
from rugby_platform.pipeline.jersey_history import apply_jersey_history_filter, player_jersey_summary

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

# Players with no known DOB are mostly young NPC debutants, so assume just under the U24 line.
MISSING_AGE_DEFAULT = 23.5

UNDERLYING_TRAITS = [
    ("carries_p80", "carries"), ("defenders_beaten_p80", "defenders beaten"),
    ("clean_breaks_p80", "clean breaks"), ("try_assist_p80", "try assists"),
    ("passes_p80", "passes"), ("tackles_p80", "tackles"),
    ("turnovers_won_p80", "turnovers won"), ("lineout_catches_p80", "lineout catches"),
]

__all__ = ["XV_POSITIONS", "UNDERLYING_TRAITS", "build_otw_board", "build_scout_narrative", "filter_jersey_pool"]


def _opta_fallback_pool(sub_df: pd.DataFrame, jersey: int, arch: pd.DataFrame | None, note: str) -> tuple[pd.DataFrame, str]:
    meta = XV_POSITIONS[jersey]
    pool = sub_df[sub_df["pos_group"] == meta["pos_group"]].copy()
    raw_pos = meta.get("raw_position")
    if raw_pos and "raw_position" in pool.columns:
        exact = pool[pool["raw_position"] == raw_pos]
        if len(exact) >= 4:
            pool = exact
        else:
            note = f"{note} Showing all {meta['pos_group']}s (fewer than 4 {raw_pos}s)."
    bias = meta.get("arch_bias")
    if bias and len(pool) >= 8:
        bd = pool.get("area_Breakdown", pd.Series(50, index=pool.index)).fillna(50)
        ca = pool.get("area_Carrying", pd.Series(50, index=pool.index)).fillna(50)
        mask = bd >= ca if bias == "openside" else ca > bd
        if arch is not None and not arch.empty and "primary" in arch.columns:
            prim = arch["primary"].reindex(pool.index).fillna("")
            pat = "Openside|Breakdown|Tackle" if bias == "openside" else "Blindside|Enforcer|Carrier|Workhorse|hybrid"
            mask = prim.str.contains(pat, case=False, regex=True) | mask
        sub = pool[mask]
        if len(sub) >= 5:
            pool = sub
    return pool, note.strip()


def filter_jersey_pool(
    season_df: pd.DataFrame, jersey: int, arch: pd.DataFrame | None = None, jersey_df: pd.DataFrame | None = None
) -> tuple[pd.DataFrame, str]:
    """Filter a competition-season slice by actual match-day jersey starts first, falling back to Opta."""
    matched, uncovered, used_lineups = apply_jersey_history_filter(season_df, jersey, jersey_df)
    if used_lineups:
        fallback, _ = _opta_fallback_pool(uncovered, jersey, arch, "") if not uncovered.empty else (season_df.iloc[0:0], "")
        pool = pd.concat([matched, fallback]).loc[lambda d: ~d.index.duplicated(keep="first")]
        has_opta_jerseys = jersey_df is not None and "source" in jersey_df.columns and jersey_df[jersey_df["row_id"].isin(set(matched["row_id"]))]["source"].eq("opta_ru4").any()
        src_lbl = f"Historical Opta #{jersey} (position_id)" if has_opta_jerseys else f"Actual match-day starts at #{jersey} from lineups"
        note = f"{src_lbl}; Opta fallback for other seasons." if (not uncovered.empty and len(uncovered) > len(matched)) else f"{src_lbl} (bench-only matched by shirt/role)."
        return pool, note
    return _opta_fallback_pool(season_df, jersey, arch, XV_POSITIONS[jersey].get("note", ""))


def _prior_p80_lookup(df: pd.DataFrame, year: int) -> dict[tuple[str, str], float]:
    prev = df[(df["year"] == year - 1) & (df["minutes_played_total"] >= 120)]
    if prev.empty or "rating_per80" not in prev.columns:
        return {}
    return {(r["player_id"], r["competition"]): float(r["rating_per80"]) for _, r in prev.dropna(subset=["rating_per80"]).iterrows()}


def _cross_comp_npc_proof(df: pd.DataFrame, year: int) -> dict[str, tuple[float, str]]:
    """Map Super Rugby prospects to standout same-year or prior-year NPC proof."""
    npc = df[(df["competition"] == "NPC") & df["year"].isin([year, year - 1]) & (df["minutes_played_total"] >= 250)]
    if npc.empty:
        return {}
    out: dict[str, tuple[float, str]] = {}
    for pid, grp in npc.sort_values(["sports_ovr", "year"], ascending=[False, False]).groupby("player_id", sort=False):
        r = grp.iloc[0]
        imp = float(r.get("impact_rating", 50) or 50)
        ovr = float(r["sports_ovr"]) if pd.notna(r.get("sports_ovr")) else float(np.clip(74 + 8 * (imp - 50) / 15, 55, 99))
        sco = float(r.get("area_Scoring", 50) or 50)
        tries = int(r.get("tries", 0) or 0)
        if ovr >= 82.0 or (sco >= 80.0 and tries >= 2):
            bonus = 10.0 if (ovr >= 88.0 or (sco >= 85.0 and tries >= 3)) else 6.0
            n_s = int(round(sco))
            suf = "th" if 10 <= n_s % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n_s % 10, "th")
            t_lbl = "1 try" if tries == 1 else f"{tries} tries"
            note = f"{int(r['year'])} NPC: OVR {ovr:.0f}, {n_s}{suf} Scoring ({t_lbl})"
            out[str(pid)] = (bonus, note)
    return out


def _row_view(r: pd.Series, role_df: pd.DataFrame, extra: dict | None = None) -> dict:
    in_roles = r.name in role_df.index
    rinfo = role_df.loc[r.name] if in_roles else {}

    def _rstr(col: str, fallback: str) -> str:
        return fallback if not in_roles else ("" if pd.isna(rinfo.get(col, "")) else str(rinfo.get(col, "")))

    imp = float(r["impact_rating"]) if pd.notna(r.get("impact_rating")) else 50.0
    ovr = float(r["sports_ovr"]) if pd.notna(r.get("sports_ovr")) else float(np.clip(74.0 + 8.0 * (imp - 50.0) / 15.0, 55.0, 99.0))
    rpct = float(r["rating_pct"]) if pd.notna(r.get("rating_pct")) else 50.0
    at_pct = float(r["all_time_pos_pct"]) if pd.notna(r.get("all_time_pos_pct")) else rpct
    out = {
        "row_id": r["row_id"], "player_id": r["player_id"], "player_name": r["player_name"],
        "team_name": r["team_name"], "competition": r["competition"], "year": int(r["year"]),
        "age": float(r["age"]) if pd.notna(r.get("age")) else None, "minutes": int(r["minutes_played_total"]),
        "impact_rating": round(imp, 1), "sports_ovr": round(ovr, 1),
        "rating_per80": round(float(r["rating_per80"]), 1) if pd.notna(r.get("rating_per80")) else 50.0,
        "rating_pct": round(rpct, 0), "all_time_pos_pct": round(at_pct, 0),
        "player_type_tag": _rstr("player_type_tag", ""), "freak_tag": _rstr("freak_tag", ""), "plays_like": _rstr("plays_like_label", ""),
    }
    if extra:
        out.update(extra)
    return out


def _pick_reason(signals: dict[str, bool], low_min_spark: bool, elite_base: bool, has_twin: bool, is_rs: bool) -> str:
    if low_min_spark:
        return "Low-Min Spark"
    for sig, lbl in (("Cross-Comp", "Cross-Comp Star"), ("Growth", "High-Growth Riser"), ("Per-80 Impact", "Per-80 Impact"), ("U24", "U24 Breakout")):
        if signals[sig]:
            return lbl
    if has_twin and not elite_base:
        return "Star-Twin Upside"
    if signals["Elite Underlying"]:
        return "Elite Underlying"
    return "Top 25% Standout" if is_rs else "Rising Prospect"


def build_otw_board(
    df: pd.DataFrame, feat_df: pd.DataFrame, role_df: pd.DataFrame, arch: pd.DataFrame | None,
    competition: str, year: int, jersey: int, min_mins: int = 300, top_n: int = 10, jersey_df: pd.DataFrame | None = None,
) -> dict:
    """Build Top 10 Performers and transparent 4-tier OTW lists (Prodigy / Top 25% / Diamond / OTW)."""
    season_df = df[df["year"] == year] if competition == "Both" else df[(df["year"] == year) & (df["competition"] == competition)]
    pool, pool_note = filter_jersey_pool(season_df, jersey, arch=arch, jersey_df=jersey_df)
    career_mins = df[df["year"] <= year].groupby("player_id")["minutes_played_total"].sum().to_dict()
    prior_p80 = _prior_p80_lookup(df, year)
    npc_proof = _cross_comp_npc_proof(df, year)

    qual = pool[(pool["minutes_played_total"] >= min_mins) & pool["impact_rating"].notna()].sort_values("impact_rating", ascending=False)
    n_qual = len(qual)
    rs_cutoff = 10 if n_qual >= 40 else (max(2, math.ceil(n_qual * 0.25)) if n_qual > 0 else 0)
    rs_pids = set(qual.head(rs_cutoff)["player_id"])
    top_rows = qual.head(top_n)
    top_rank_by_pid = {r["player_id"]: idx + 1 for idx, (_, r) in enumerate(top_rows.iterrows())}
    top_list = [_row_view(r, role_df, {"rank": idx + 1, "is_dual": False, "otw_tier": "", "jersey_split": player_jersey_summary(jersey_df, r["row_id"])}) for idx, (_, r) in enumerate(top_rows.iterrows())]

    cand_pool = pool[pool["minutes_played_total"] >= 100].copy()
    if cand_pool.empty:
        cand_pool = pool[pool["minutes_played_total"] >= 80].copy()

    trait_pcts: dict[str, pd.Series] = {}
    ref_pool = pool[pool["minutes_played_total"] >= min(min_mins, 160)]
    for col, _ in UNDERLYING_TRAITS:
        if col in pool.columns and len(ref_pool[col].dropna()) >= 4:
            vals = ref_pool[col].dropna()
            trait_pcts[col] = pool[col].map(lambda v: float((vals <= v).mean() * 100.0) if pd.notna(v) else np.nan)

    sr_star_ids = set(df[(df["competition"] == "Super Rugby") & (df["minutes_played_total"] >= 300) & (df.get("impact_rating", pd.Series(0)) >= 70)]["row_id"])
    cands = []
    for _, r in cand_pool.iterrows():
        age = float(r["age"]) if pd.notna(r.get("age")) else MISSING_AGE_DEFAULT
        mins = float(r["minutes_played_total"])
        c_mins = float(career_mins.get(r["player_id"], mins))
        p80 = float(r["rating_per80"]) if pd.notna(r.get("rating_per80")) else 50.0
        yoy_m = float(r["yoy_minutes_delta"]) if pd.notna(r.get("yoy_minutes_delta")) else 0.0
        prev = prior_p80.get((r["player_id"], r["competition"]))
        yoy_p80 = (p80 - prev) if prev is not None else 0.0

        is_breakout = yoy_p80 >= 12.0 and c_mins < 2200 and age <= 25.5
        if (age > 24.5 or c_mins >= 2500) and not is_breakout:
            continue

        cc_note = npc_proof.get(str(r["player_id"]), (0.0, ""))[1] if r["competition"] == "Super Rugby" else ""
        weights = POSITION_AREA_WEIGHTS.get(str(r.get("rating_group") or r["pos_group"]), {})
        elite_areas = sum(1 for area, w in weights.items() if w > 0 and pd.notna(r.get(f"area_{area}")) and float(r[f"area_{area}"]) >= 80.0)
        standout_traits = [
            lbl for col, lbl in UNDERLYING_TRAITS
            if col in trait_pcts and pd.notna(trait_pcts[col].get(r.name, np.nan)) and float(trait_pcts[col].loc[r.name]) >= 84.0
        ]
        low_min_spark = mins < min_mins and p80 >= 58.0
        pre_sigs = {
            "Per-80 Impact": p80 >= 55.0,
            "Cross-Comp": bool(cc_note),
            "Growth": yoy_p80 >= 8.0 or (yoy_m >= 150 and p80 >= 52.0),
            "U24": age < 24.0,
            "Elite Underlying": len(standout_traits) >= 2 or elite_areas >= 2,
        }
        is_rs = (r["player_id"] in rs_pids) and (age <= 24.5) and (c_mins < 2500)
        pre_count = sum(pre_sigs.values())
        if not (is_rs or pre_count >= 1 or low_min_spark):
            continue
        cands.append(((1 if is_rs else 0, pre_count, 1 if mins >= 250 else 0, p80), is_rs, low_min_spark, pre_sigs, yoy_p80, yoy_m, c_mins, standout_traits, cc_note, r))

    if not cands:
        for _, r in cand_pool[~cand_pool["player_id"].isin(top_rank_by_pid)].head(top_n).iterrows():
            p80 = float(r["rating_per80"]) if pd.notna(r.get("rating_per80")) else 50.0
            c_mins = float(career_mins.get(r["player_id"], r["minutes_played_total"]))
            empty_sigs = {"Per-80 Impact": False, "Cross-Comp": False, "Growth": False, "U24": False, "Elite Underlying": False}
            cands.append(((0, 0, 1 if r["minutes_played_total"] >= 250 else 0, p80), False, False, empty_sigs, 0.0, 0.0, c_mins, [], "", r))

    cands.sort(key=lambda x: x[0], reverse=True)
    items = []
    for _, is_rs, low_min_spark, pre_sigs, yoy_p80, yoy_m, c_mins, traits, cc_note, r in cands[: max(top_n + 8, 18)]:
        star_twin = ""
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
        except Exception:
            pass

        elite_base = pre_sigs["Elite Underlying"]
        signals = dict(pre_sigs, **{"Elite Underlying": elite_base or bool(star_twin)})
        sig_count = int(sum(signals.values()))
        pid = r["player_id"]
        mins = float(r["minutes_played_total"])
        age_val = float(r["age"]) if pd.notna(r.get("age")) else MISSING_AGE_DEFAULT
        p80_r = float(r["rating_per80"]) if pd.notna(r.get("rating_per80")) else 50.0
        is_dq = (mins >= 250) and (p80_r >= 50.0) and (age_val < 24.0) and (sig_count >= 3)
        init_tier = "Prodigy" if (is_rs and is_dq) else ("Rising Star" if is_rs else "One To Watch")
        view = _row_view(r, role_df, {
            "otw_reason": _pick_reason(signals, low_min_spark, elite_base, bool(star_twin), is_rs), "signals": signals, "signal_count": sig_count, "signal_total": 5,
            "diamond_capped": False, "under_250_guard": (not is_rs and mins < 250 and age_val < 24.0 and p80_r >= 50.0 and sig_count >= 3), "rs_cutoff": rs_cutoff, "qual_pool_n": n_qual,
            "yoy_p80_delta": round(yoy_p80, 1), "yoy_mins_delta": round(yoy_m, 0), "career_mins": int(c_mins), "star_twin": star_twin, "standout_traits": traits[:3],
            "cross_comp_note": cc_note, "is_dual": pid in top_rank_by_pid, "top_rank": top_rank_by_pid.get(pid), "otw_tier": init_tier, "jersey_split": player_jersey_summary(jersey_df, r["row_id"]),
        })
        items.append((is_rs, is_dq, view))

    diamond_cands = sorted(
        [v for is_rs, is_dq, v in items if (not is_rs) and is_dq],
        key=lambda v: (-v["signal_count"], -v["rating_per80"], -v["sports_ovr"]),
    )
    for idx, v in enumerate(diamond_cands):
        if idx < 3:
            v["otw_tier"] = "Diamond Prospect"
        else:
            v["diamond_capped"] = True

    tier_order = {"Prodigy": 0, "Rising Star": 1, "Diamond Prospect": 2, "One To Watch": 3}
    final_otw = sorted(
        [v for _, _, v in items],
        key=lambda v: (tier_order[v["otw_tier"]], -v["signal_count"], -v["rating_per80"], -v["sports_ovr"]),
    )[:top_n]
    tier_by_pid = {item["player_id"]: item["otw_tier"] for item in final_otw}
    for top_item in top_list:
        top_item["otw_tier"] = tier_by_pid.get(top_item["player_id"], "")
        top_item["is_dual"] = top_item["player_id"] in tier_by_pid

    return {"jersey_meta": XV_POSITIONS[jersey], "pool_note": pool_note, "rs_cutoff": rs_cutoff, "qual_pool_n": n_qual, "top_performers": top_list, "ones_to_watch": final_otw}
