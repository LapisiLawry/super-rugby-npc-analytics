"""Ones To Watch XV positional filtering and prospect scoring."""

from __future__ import annotations

import numpy as np
import pandas as pd

from rugby_platform.analytics.otw_narrative import build_scout_narrative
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
    ("carries_p80", "carries"), ("defenders_beaten_p80", "defenders beaten"),
    ("clean_breaks_p80", "clean breaks"), ("try_assist_p80", "try assists"),
    ("passes_p80", "passes"), ("tackles_p80", "tackles"),
    ("turnovers_won_p80", "turnovers won"), ("lineout_catches_p80", "lineout catches"),
]

__all__ = ["XV_POSITIONS", "UNDERLYING_TRAITS", "build_otw_board", "build_scout_narrative", "filter_jersey_pool"]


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
        if not in_roles:
            return fallback
        val = rinfo.get(col, "")
        return "" if pd.isna(val) else str(val)

    imp = float(r["impact_rating"]) if pd.notna(r.get("impact_rating")) else 50.0
    ovr = float(r["sports_ovr"]) if pd.notna(r.get("sports_ovr")) else float(np.clip(74.0 + 8.0 * (imp - 50.0) / 15.0, 55.0, 99.0))
    rpct = float(r["rating_pct"]) if pd.notna(r.get("rating_pct")) else 50.0
    at_pct = float(r["all_time_pos_pct"]) if pd.notna(r.get("all_time_pos_pct")) else rpct
    out = {
        "row_id": r["row_id"], "player_id": r["player_id"], "player_name": r["player_name"],
        "team_name": r["team_name"], "competition": r["competition"], "year": int(r["year"]),
        "age": float(r["age"]) if pd.notna(r.get("age")) else None,
        "minutes": int(r["minutes_played_total"]),
        "impact_rating": round(imp, 1),
        "sports_ovr": round(ovr, 1),
        "rating_per80": round(float(r["rating_per80"]), 1) if pd.notna(r.get("rating_per80")) else 50.0,
        "rating_pct": round(rpct, 0),
        "all_time_pos_pct": round(at_pct, 0),
        "player_type_tag": _rstr("player_type_tag", ""),
        "freak_tag": _rstr("freak_tag", ""),
        "plays_like": _rstr("plays_like_label", ""),
    }
    if extra:
        out.update(extra)
    return out


def build_otw_board(
    df: pd.DataFrame, feat_df: pd.DataFrame, role_df: pd.DataFrame, arch: pd.DataFrame | None,
    competition: str, year: int, jersey: int, min_mins: int = 300, top_n: int = 10,
) -> dict:
    """Build Top 10 Performers and 3-tier Ones To Watch lists (Rising Star / Diamond / OTW)."""
    season_df = df[df["year"] == year] if competition == "Both" else df[(df["year"] == year) & (df["competition"] == competition)]
    pool, pool_note = filter_jersey_pool(season_df, jersey, arch=arch)
    career_mins = df.groupby("player_id")["minutes_played_total"].sum().to_dict()
    prior_p80 = _prior_p80_lookup(df, year)
    npc_proof = _cross_comp_npc_proof(df, year)

    qual = pool[(pool["minutes_played_total"] >= min_mins) & pool["impact_rating"].notna()].sort_values("impact_rating", ascending=False)
    top_rows = qual.head(top_n)
    top_rank_by_pid = {r["player_id"]: idx + 1 for idx, (_, r) in enumerate(top_rows.iterrows())}
    top_list = [_row_view(r, role_df, {"rank": idx + 1, "is_dual": False, "otw_tier": ""}) for idx, (_, r) in enumerate(top_rows.iterrows())]

    # Evaluate ALL jersey players >=100m so top young performers can ALSO hold Dual TOP+OTW status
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
    scored = []
    for _, r in cand_pool.iterrows():
        age = float(r["age"]) if pd.notna(r.get("age")) else 24.0
        mins = float(r["minutes_played_total"])
        c_mins = float(career_mins.get(r["player_id"], mins))
        p80 = float(r["rating_per80"]) if pd.notna(r.get("rating_per80")) else 50.0
        yoy_m = float(r["yoy_minutes_delta"]) if pd.notna(r.get("yoy_minutes_delta")) else 0.0
        prev = prior_p80.get((r["player_id"], r["competition"]))
        yoy_p80 = (p80 - prev) if prev is not None else 0.0

        is_breakout = yoy_p80 >= 12.0 and c_mins < 2200 and age <= 25.5
        if (age > 24.5 or c_mins >= 2500) and not is_breakout:
            continue

        youth_sig = max(0.0, (24.5 - age) * 6.5) + max(0.0, p80 - 45.0) * 0.75 if age <= 24.0 else max(0.0, p80 - 52.0) * 0.45
        spark_sig = (max(0.0, p80 - 52.0) * 1.15) if mins < min_mins else 0.0
        growth_sig = max(0.0, yoy_p80 * 1.2) + (max(0.0, yoy_m / 25.0) if p80 >= 52 else 0.0)
        cc_bonus, cc_note = npc_proof.get(str(r["player_id"]), (0.0, "")) if r["competition"] == "Super Rugby" else (0.0, "")

        weights = POSITION_AREA_WEIGHTS.get(str(r.get("rating_group") or r["pos_group"]), {})
        elite_areas = sum(1 for area, w in weights.items() if w > 0 and pd.notna(r.get(f"area_{area}")) and float(r[f"area_{area}"]) >= 80.0)
        standout_traits = [
            lbl for col, lbl in UNDERLYING_TRAITS
            if col in trait_pcts and pd.notna(trait_pcts[col].get(r.name, np.nan)) and float(trait_pcts[col].loc[r.name]) >= 84.0
        ]
        total_score = youth_sig + spark_sig + growth_sig + elite_areas * 5.0 + len(standout_traits) * 3.5 + cc_bonus

        if mins < min_mins and p80 >= 58.0:
            reason = "Low-Min Spark"
        elif cc_note and age <= 24.5:
            reason = "Cross-Comp Star"
        elif yoy_p80 >= 10.0 or (yoy_m >= 150 and p80 >= 54.0):
            reason = "High-Growth Riser"
        elif age <= 22.8 and p80 >= 52.0:
            reason = "U23 Breakout"
        elif standout_traits or elite_areas >= 2:
            reason = "Elite Underlying"
        else:
            reason = "Rising Prospect"
        scored.append((total_score, reason, yoy_p80, yoy_m, c_mins, standout_traits, cc_note, r))

    if not scored:
        fallback = cand_pool[~cand_pool["player_id"].isin(top_rank_by_pid)].head(top_n)
        for _, r in fallback.iterrows():
            p80 = float(r["rating_per80"]) if pd.notna(r.get("rating_per80")) else 50.0
            c_mins = float(career_mins.get(r["player_id"], r["minutes_played_total"]))
            scored.append((p80, "Next Best in Pool", 0.0, 0.0, c_mins, [], "", r))

    scored.sort(key=lambda x: x[0], reverse=True)
    otw_list = []
    for base_score, reason, yoy_p80, yoy_m, c_mins, traits, cc_note, r in scored[: max(top_n + 4, 14)]:
        star_twin, bonus = "", 0.0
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
        pid = r["player_id"]
        is_dual = pid in top_rank_by_pid
        score_tot = round(base_score + bonus, 1)
        view = _row_view(r, role_df, {
            "otw_score": score_tot, "otw_reason": reason,
            "yoy_p80_delta": round(yoy_p80, 1), "yoy_mins_delta": round(yoy_m, 0),
            "career_mins": int(c_mins), "star_twin": star_twin, "standout_traits": traits[:3],
            "cross_comp_note": cc_note, "is_dual": is_dual, "top_rank": top_rank_by_pid.get(pid),
        })
        p80_val, ovr_val = view["rating_per80"], view["sports_ovr"]
        if is_dual and ovr_val >= 78.0:
            otw_tier = "Rising Star"
        elif p80_val >= 66.0 or (score_tot >= 58.0 and p80_val >= 52.0) or (bool(cc_note) and p80_val >= 58.0):
            otw_tier = "Diamond Prospect"
        else:
            otw_tier = "One To Watch"
        view["otw_tier"] = otw_tier
        otw_list.append((base_score + bonus, view))

    otw_list.sort(key=lambda x: x[0], reverse=True)
    final_otw = [item for _, item in otw_list[:top_n]]
    tier_by_pid = {item["player_id"]: item["otw_tier"] for item in final_otw}
    for top_item in top_list:
        top_item["otw_tier"] = tier_by_pid.get(top_item["player_id"], "")
        top_item["is_dual"] = top_item["player_id"] in tier_by_pid

    return {"jersey_meta": XV_POSITIONS[jersey], "pool_note": pool_note, "top_performers": top_list, "ones_to_watch": final_otw}
