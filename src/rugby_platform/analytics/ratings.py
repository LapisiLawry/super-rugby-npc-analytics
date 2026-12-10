"""Position-weighted Impact Ratings, percentile standing, and team workload adjustments."""

from __future__ import annotations

import numpy as np
import pandas as pd

from rugby_platform.config import (
    POSITION_AREA_WEIGHTS,
    POSITION_STAT_WEIGHTS,
    RATE_OR_PCT_STATS,
    RATING_AREAS,
    RATING_PER80_SHARE,
    RATING_RATE_STATS,
    RATING_SAMPLE_MINUTES,
    RATING_SCALE,
    RATING_STRENGTH_BOOST,
    RATING_TEAM_CONTEXT,
    REPLACEMENT_RATING,
)

RATING_TIERS = [
    (80, "Elite", "#14694a"),
    (70, "Excellent", "#1a7f5a"),
    (60, "Very Good", "#4aa37b"),
    (45, "Solid", "#b08d3c"),
    (0, "Below Average", "#c0533f"),
]

OVR_TIERS = [
    (90, "Elite", "#1B4332"),
    (85, "Excellent", "#2B4C6F"),
    (79, "Standout", "#4A6B5D"),
    (71, "Solid", "#161618"),
    (0, "Developing", "#991B1B"),
]


def rating_tier(value: float) -> tuple[str, str]:
    if pd.isna(value):
        return RATING_TIERS[-1][1], RATING_TIERS[-1][2]
    for floor, label, colour in RATING_TIERS:
        if value >= floor:
            return label, colour
    return RATING_TIERS[-1][1], RATING_TIERS[-1][2]


def ovr_tier(sports_ovr: float) -> tuple[str, str]:
    """Map a 55-99 Sports OVR rating to its unified Silver Fern Almanac tier label and hex colour."""
    if pd.isna(sports_ovr):
        return OVR_TIERS[-1][1], OVR_TIERS[-1][2]
    for floor, label, colour in OVR_TIERS:
        if sports_ovr >= floor:
            return label, colour
    return OVR_TIERS[-1][1], OVR_TIERS[-1][2]


def rating_group(row_position: str, pos_group: str) -> str:
    if pos_group in ("Wing", "Full Back"):
        return pos_group
    if pos_group != "Outside Back":
        return pos_group
    return "Full Back" if "full" in str(row_position).lower() else "Wing"


def _area_scores(frame: pd.DataFrame, ref_mask: np.ndarray, suffix: str, group: str) -> pd.DataFrame:
    is_hooker = frame["pos_group"].iloc[0] == "Hooker"
    overrides = POSITION_STAT_WEIGHTS.get(group, {})
    scores = {}
    for area, stats in RATING_AREAS.items():
        total, weight_sum = np.zeros(len(frame)), 0.0
        for stat, base_weight in stats.items():
            weight = overrides.get(stat, base_weight)
            if stat in ("lineouts_won", "throws_lost") and not is_hooker:
                continue
            if stat in ("lineout_catches", "lineout_won_steal") and is_hooker:
                continue
            is_rate = stat in RATE_OR_PCT_STATS or stat in RATING_RATE_STATS
            if suffix == "" and is_rate:
                continue
            col = stat if (suffix == "" or is_rate) else f"{stat}{suffix}"
            values = frame[col].to_numpy(dtype=float)
            ref = values[ref_mask & ~np.isnan(values)]
            if len(ref) < 5 or ref.std() == 0:
                continue
            z = np.clip((values - ref.mean()) / ref.std(), -3, 3)
            total += weight * np.nan_to_num(z)
            weight_sum += abs(weight)
        scores[area] = total / weight_sum if weight_sum else np.full(len(frame), np.nan)
    return pd.DataFrame(scores, index=frame.index)


def _blend_areas(areas: pd.DataFrame, group: str) -> np.ndarray:
    weights = POSITION_AREA_WEIGHTS.get(group, {a: 1 for a in RATING_AREAS})
    usable = [a for a in RATING_AREAS if weights.get(a, 0) > 0 and areas[a].notna().any()]
    if not usable:
        return np.full(len(areas), np.nan)
    values = np.nan_to_num(areas[usable].to_numpy(dtype=float))
    w = np.array([weights[a] for a in usable], dtype=float) * (1 + RATING_STRENGTH_BOOST * np.clip(values, 0, None))
    denom = w.sum(axis=1)
    out = np.full(len(areas), np.nan)
    np.divide((values * w).sum(axis=1), denom, out=out, where=denom > 0)
    return out


def _standardise(values: np.ndarray, ref_mask: np.ndarray) -> np.ndarray:
    ref = values[ref_mask]
    std = ref.std()
    return (values - ref.mean()) / std if std > 0 else values * 0


def _context_frame(df: pd.DataFrame) -> pd.DataFrame:
    w = df.copy()
    w["_team"] = w["team_name"].str.split(" / ").str[0]
    involvements = (w["carries"].fillna(0) + w["passes"].fillna(0)).where(lambda x: x >= 20)
    w["bad_pass_rate"] = w["bad_passes"] / w["passes"].where(w["passes"] >= 20)
    w["error_rate"] = w["handling_error"] / involvements
    w["turnover_rate"] = w["turnovers_conceded"] / involvements
    if RATING_TEAM_CONTEXT > 0:
        keys = ["competition", "year", "_team"]
        team = w.groupby(keys)[["tackles", "missed_tackles", "carries", "minutes_played_total"]].transform("sum")
        matches = (team["minutes_played_total"] / 1200).replace(0, np.nan)
        defence = (team["tackles"] + team["missed_tackles"]) / matches
        attack = team["carries"] / matches
        season = [w["competition"], w["year"]]
        for load, stats in (
            (defence, ("tackles", "dominant_tackles", "ruck_arrival_defence", "turnovers_won")),
            (attack, ("carries", "metres", "post_contact_metres", "carries_crossed_gain_line", "ruck_arrival_attack")),
        ):
            relative = (load / load.groupby(season).transform("mean")).clip(0.8, 1.2) ** RATING_TEAM_CONTEXT
            for stat in stats:
                w[stat] = w[stat] / relative
                w[f"{stat}_p80"] = w[f"{stat}_p80"] / relative
    return w


def build_ratings(df: pd.DataFrame, min_mins: int) -> pd.DataFrame:
    frames = []
    work = _context_frame(df)
    work["_group"] = [rating_group(r, p) for r, p in zip(work["raw_position"], work["pos_group"])]
    qualified = (work["minutes_played_total"] >= min_mins).astype(int)
    cohort = qualified.groupby([work["competition"], work["year"], work["_group"]]).transform("sum")
    work.loc[work["_group"].isin(["Full Back", "Wing"]) & (cohort < 6), "_group"] = "Outside Back"
    for (_, _, group), grp in work.groupby(["competition", "year", "_group"]):
        mins = grp["minutes_played_total"].to_numpy(dtype=float)
        ref = mins >= min_mins
        if ref.sum() < 5:
            ref = mins > 0
        if ref.sum() < 2:
            continue
        rate_areas = _area_scores(grp, ref, "_p80", group)
        total_areas = _area_scores(grp, ref, "", group)
        reliability = mins / (mins + RATING_SAMPLE_MINUTES)
        rate = _standardise(_blend_areas(rate_areas, group) * reliability, ref)
        volume = _standardise(_blend_areas(total_areas, group), ref)
        blend = _standardise(RATING_PER80_SHARE * rate + (1 - RATING_PER80_SHARE) * volume, ref)
        impact = np.clip(50 + RATING_SCALE * blend, 0, 99)
        sports_ovr = np.clip(74 + 8 * blend, 55, 99)
        ref_imp = np.sort(impact[ref & ~np.isnan(impact)])
        rating_pct = (
            (np.searchsorted(ref_imp, impact, "left") + np.searchsorted(ref_imp, impact, "right")) / 2 / len(ref_imp) * 100
            if len(ref_imp)
            else np.nan
        )
        out = pd.DataFrame({
            "impact_rating": impact,
            "sports_ovr": sports_ovr,
            "rating_pct": rating_pct,
            "rating_per80": np.clip(50 + RATING_SCALE * rate, 0, 99),
            "rating_total": np.clip(50 + RATING_SCALE * volume, 0, 99),
            "rating_qualified": mins >= min_mins,
            "rating_group": group,
        }, index=grp.index)
        for area in RATING_AREAS:
            values = rate_areas[area].to_numpy(dtype=float)
            base = np.sort(values[ref & ~np.isnan(values)])
            out[f"area_{area}"] = (
                (np.searchsorted(base, values, "left") + np.searchsorted(base, values, "right")) / 2 / len(base) * 100
                if len(base)
                else np.nan
            )
        frames.append(out)
    ratings = pd.concat(frames).reindex(df.index)
    all_time_pct = pd.Series(np.nan, index=df.index, dtype=float)
    for _, grp_idx in ratings.groupby([df["competition"], ratings["rating_group"]], dropna=True).groups.items():
        sub = ratings.loc[grp_idx]
        qual_imp = sub.loc[sub["rating_qualified"].fillna(False) & sub["impact_rating"].notna(), "impact_rating"]
        if qual_imp.empty:
            continue
        ref_all = np.sort(qual_imp.to_numpy(dtype=float))
        vals = sub["impact_rating"].to_numpy(dtype=float)
        pct = (np.searchsorted(ref_all, vals, "left") + np.searchsorted(ref_all, vals, "right")) / 2 / len(ref_all) * 100
        all_time_pct.loc[grp_idx] = np.where(np.isnan(vals), np.nan, pct)
    ratings["all_time_pos_pct"] = all_time_pct
    value = (ratings["impact_rating"] - REPLACEMENT_RATING).clip(lower=0) * df["minutes_played_total"] / 80
    main_team = df["team_name"].str.split(" / ").str[0]
    team_total = value.groupby([df["competition"], df["year"], main_team]).transform("sum")
    ratings["team_value_share"] = value / team_total.where(team_total > 0) * 100
    return ratings


def rating_ranks(df: pd.DataFrame, row: pd.Series) -> tuple[tuple[int, int], tuple[int, int]]:
    season = df[(df["competition"] == row["competition"]) & (df["year"] == row["year"]) & df["rating_qualified"].fillna(False)]
    pos = season[season["rating_group"] == row["rating_group"]]

    def place(pool: pd.DataFrame) -> tuple[int, int]:
        return int((pool["impact_rating"] > row["impact_rating"]).sum()) + 1, len(pool)

    return place(pos), place(season)
