"""All-time career aggregation, career similarity matching, and head-to-head rows."""

from __future__ import annotations

import numpy as np
import pandas as pd

from rugby_platform.analytics.archetypes import short_arch
from rugby_platform.analytics.percentiles import rank_text
from rugby_platform.analytics.similarity import (
    explain_match,
    match_strength_band,
    position_weights,
    rank_matches,
)
from rugby_platform.config import (
    ARCHETYPES,
    ERA_BANDS,
    LOWER_IS_BETTER,
    RATE_OR_PCT_STATS,
    SIMILARITY_CORE_FEATURES,
    SIMILARITY_MODERN_FEATURES,
    STAT_LABELS,
)

CAREER_SECTIONS = {
    "Scoring & Creating": ["tries", "try_assist", "line_break_assists", "clean_breaks"],
    "Carrying": ["carries", "metres", "defenders_beaten", "post_contact_metres", "carries_crossed_gain_line", "carry_dominant"],
    "Passing & Kicking": ["passes", "offloads", "kicks_from_hand"],
    "Defence": ["tackles", "true_tackle_pct", "missed_tackles", "dominant_tackles"],
    "Breakdown": ["turnovers_won", "tackle_turnover", "ruck_arrival_attack", "ruck_arrival_defence"],
    "Set Piece": ["lineout_actions"],
}


def career_seasons(df: pd.DataFrame, scope: str, min_mins: int) -> tuple[pd.DataFrame, pd.Series]:
    base = df if scope == "Both" else df[df["competition"] == scope]
    best = base.groupby("player_id")["minutes_played_total"].transform("max")
    return base, (base["minutes_played_total"] >= min_mins) | (best < min_mins)


def weighted_profile(feat_df: pd.DataFrame, seasons: pd.DataFrame) -> pd.DataFrame:
    values = feat_df.loc[seasons.index]
    weight = seasons["minutes_played_total"].clip(lower=1)
    pid = seasons["player_id"]
    top = values.mul(weight, axis=0).groupby(pid).sum(min_count=1)
    bottom = values.notna().mul(weight, axis=0).groupby(pid).sum()
    return top / bottom.where(bottom > 0)


def build_career_table(
    df: pd.DataFrame, feat_df: pd.DataFrame, arch: pd.DataFrame, scope: str, min_mins: int
) -> tuple[pd.DataFrame, pd.DataFrame]:
    base, use = career_seasons(df, scope, min_mins)
    profile = weighted_profile(feat_df, base[use])
    grouped = base.sort_values("year").groupby("player_id")
    career = pd.DataFrame({
        "player_name": grouped["player_name"].last(),
        "first": grouped["year"].min(),
        "last": grouped["year"].max(),
        "seasons": grouped["row_id"].nunique(),
        "total_games": grouped["total_games"].sum(),
        "minutes_played_total": grouped["minutes_played_total"].sum(),
        "height_cm": grouped["height_cm"].last(),
        "weight_kg": grouped["weight_kg"].last(),
    })
    by_pos = base.groupby(["player_id", "pos_group"])["minutes_played_total"].sum().reset_index()
    by_pos = by_pos.sort_values("minutes_played_total", ascending=False).drop_duplicates("player_id").set_index("player_id")
    career["pos_group"] = by_pos["pos_group"]
    teams = (
        base.groupby(["player_id", "team_name"])["minutes_played_total"]
        .sum()
        .reset_index()
        .sort_values("minutes_played_total", ascending=False)
        .groupby("player_id")["team_name"]
        .apply(lambda t: ", ".join(t.head(2)))
    )
    career["team_name"] = teams
    weight = base["minutes_played_total"].clip(lower=1)
    career["mid_year"] = (base["year"] * weight).groupby(base["player_id"]).sum() / weight.groupby(base["player_id"]).sum()

    for stat in SIMILARITY_CORE_FEATURES + SIMILARITY_MODERN_FEATURES:
        if stat == "true_tackle_pct":
            continue
        recorded = base[stat].notna()
        career[stat] = base[stat].groupby(base["player_id"]).sum(min_count=1)
        mins = base["minutes_played_total"].where(recorded).groupby(base["player_id"]).sum()
        career[f"{stat}_p80"] = career[stat] / mins.where(mins > 0) * 80
    attempts = career["tackles"] + career["missed_tackles"]
    career["true_tackle_pct"] = career["tackles"] / attempts.where(attempts > 0) * 100
    career["true_tackle_pct_p80"] = career["true_tackle_pct"]

    lf = base[use].join(arch, how="inner")
    if len(lf):
        names = list(ARCHETYPES)
        share = lf[names].mul(lf["minutes_played_total"].clip(lower=1), axis=0).groupby(lf["player_id"]).sum()
        share = share.div(share.sum(axis=1), axis=0) * 100
        career = career.join(share)
        career["primary_role"] = share[names].idxmax(axis=1).reindex(career.index)
    else:
        career["primary_role"] = None
    career = career.reset_index()
    profile = profile.reindex(career["player_id"]).reset_index(drop=True)
    return career, profile


def career_vector(career: pd.DataFrame, profile: pd.DataFrame, position: int) -> dict[str, float]:
    vec = profile.iloc[position].to_dict()
    row = career.iloc[position]
    for feat in SIMILARITY_CORE_FEATURES + SIMILARITY_MODERN_FEATURES:
        vec[f"{feat}_p80"] = row[f"{feat}_p80"]
    return vec


def find_similar_careers(
    career: pd.DataFrame, profile: pd.DataFrame, vec: dict[str, float], pos_group: str, *,
    exclude: str | None = None, min_career: int = 1500, same_role: bool = True,
    p80_weight: float = 0.8, body_weight: float = 0.15, style_only: bool = False,
    band: tuple[float, float] | None = None, top_n: int = 25,
) -> pd.DataFrame:
    features = list(SIMILARITY_CORE_FEATURES)
    mask = career["minutes_played_total"] >= min_career
    if same_role:
        mask &= career["pos_group"] == pos_group
    if exclude is not None:
        mask &= career["player_id"] != exclude
    if band:
        mask &= career["mid_year"].between(band[0], band[1])
    weights = position_weights(pos_group, features)
    ranked, col_of, gaps = rank_matches(
        career, profile, vec, features, weights, mask, p80_weight,
        across_positions=not same_role, body_weight=body_weight, style_only=style_only,
    )
    if ranked.empty:
        return pd.DataFrame()
    all_sims = np.sort(ranked["similarity"].to_numpy(dtype=float))
    ranked = ranked.assign(_pos=np.arange(len(ranked))).sort_values("similarity", ascending=False).head(top_n)
    rows = []
    for idx, cand in ranked.iterrows():
        sim = round(float(cand["similarity"]), 1)
        mpct = float((np.searchsorted(all_sims, sim, "left") + np.searchsorted(all_sims, sim, "right")) / 2 / len(all_sims) * 100)
        cand_pct = {f: profile.at[idx, f"{f}__p80_pct"] for f in features}
        why, diff = explain_match(cand, cand_pct, vec, gaps[int(cand["_pos"])], col_of, weights)
        role = cand.get("primary_role")
        rows.append({
            "Player": cand["player_name"], "Career": f"{int(cand['first'])}–{int(cand['last'])}", "Team": cand["team_name"],
            "Position": cand["pos_group"], "Role": short_arch(role) if isinstance(role, str) else "",
            "Seasons": int(cand["seasons"]), "Games": int(cand["total_games"]), "Minutes": int(cand["minutes_played_total"]),
            "Match Strength": match_strength_band(mpct, sim),
            "Similarity %": sim, "Stats Compared": int(cand["stats_used"]),
            "Closest On (Them vs Target: career per 80, percentile)": why, "Biggest Gap": diff, "player_id": cand["player_id"],
        })
    return pd.DataFrame(rows)


def career_rows(career: pd.DataFrame, profile: pd.DataFrame, position: int, pool_idx: list[int], group: str) -> list[dict]:
    row = career.iloc[position]
    out = []
    in_pool = position in set(pool_idx)
    for section, stats in CAREER_SECTIONS.items():
        for stat in stats:
            pct = profile.iloc[position][f"{stat}__p80_pct"]
            if pd.isna(pct):
                continue
            lower = stat in LOWER_IS_BETTER
            pct_pool = profile.loc[pool_idx, f"{stat}__p80_pct"]
            total_pool = career.loc[pool_idx, stat]
            shown = (1 - pct) * 100 if lower else pct * 100
            rate = stat in RATE_OR_PCT_STATS
            out.append({
                "section": section, "stat": stat, "label": STAT_LABELS.get(stat, stat), "value": row[f"{stat}_p80"],
                "total": row[stat], "pct": shown, "lower_better": lower, "rate": rate, "group": group,
                "rank_p80": rank_text(pct_pool, pct, lower, in_pool),
                "rank_total": "" if rate else rank_text(total_pool, row[stat], lower, in_pool),
            })
    return out


CAREER_ERAS = [("Career centred " + lbl, lo, hi + 0.999) for lbl, lo, hi in ERA_BANDS]
