"""Pure Python/Pandas/NumPy analytics engine reading Gold DuckDB marts.

Streamlit-independent so it can be unit-tested in isolation and called
from both CLI scripts and the Streamlit UI.
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

from rugby_platform.config import (
    ARCHETYPE_FEATURES,
    ARCHETYPES,
    AREA_OF_FEATURE,
    LOWER_IS_BETTER,
    MAX_STAT_WEIGHT,
    MODERN_START_YEAR,
    POSITION_AREA_WEIGHTS,
    POSITION_PLURALS,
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
    SCOUT_SECTIONS,
    SIGNATURE_STRENGTH,
    SIMILARITY_CORE_FEATURES,
    SIMILARITY_MODERN_FEATURES,
    STAT_LABELS,
)
from rugby_platform.ingest import duckdb_conn

Z_CLIP = 2.5
MISSING_GAP_QUANTILE = 0.35
FEATURE_SUFFIXES = ("p80_pct", "p80_z", "tot_pct", "tot_z", "p80_cpct", "p80_cz", "tot_cpct", "tot_cz")
RATING_TIERS = [
    (80, "Elite", "#14694a"),
    (70, "Excellent", "#1a7f5a"),
    (60, "Very Good", "#4aa37b"),
    (45, "Solid", "#b08d3c"),
    (0, "Below Average", "#c0533f"),
]
ERA_BANDS = [("2011–2015", 2009, 2015), ("2016–2021", 2016, 2021), ("2022–2026", 2022, 2100)]
CAREER_SECTIONS = {
    "Scoring & Creating": ["tries", "try_assist", "line_break_assists", "clean_breaks"],
    "Carrying": ["carries", "metres", "defenders_beaten", "post_contact_metres", "carries_crossed_gain_line", "carry_dominant"],
    "Passing & Kicking": ["passes", "offloads", "kicks_from_hand"],
    "Defence": ["tackles", "true_tackle_pct", "missed_tackles", "dominant_tackles"],
    "Breakdown": ["turnovers_won", "tackle_turnover", "ruck_arrival_attack", "ruck_arrival_defence"],
    "Set Piece": ["lineout_actions"],
}
CAREER_ERAS = [
    ("Career centred before 2016", 0, 2015.999),
    ("Career centred 2016–2021", 2016, 2021.999),
    ("Career centred 2022+", 2022, 3000),
]


def load_warehouse_frames(db_path: Path) -> dict[str, pd.DataFrame]:
    """Load Gold player-seasons, ingestion log, schema evolution, and DQ tables."""
    with duckdb_conn(db_path, read_only=True) as con:
        df = con.execute(
            "SELECT * FROM main.mart_player_seasons ORDER BY competition, year, player_name"
        ).df()
        health = con.execute(
            """
            SELECT
                competition AS Competition,
                season_year AS Season,
                player_rows AS "Player rows",
                stat_fields_count AS "Stat fields",
                status AS Status,
                source_file AS "Source file"
            FROM bronze.raw_ingestion_log
            ORDER BY season_year, competition
            """
        ).df()
        evolution = con.execute(
            "SELECT * FROM bronze.schema_evolution_log ORDER BY batch_step"
        ).df()
        dq_dims = con.execute(
            "SELECT * FROM dq.dimension_scores ORDER BY score ASC"
        ).df()
        dq_checks = con.execute(
            "SELECT * FROM dq.check_results"
        ).df()
        dq_anomalies = con.execute(
            "SELECT * FROM dq.anomaly_samples"
        ).df()
    return {
        "df": df,
        "health": health,
        "evolution": evolution,
        "dq_dims": dq_dims,
        "dq_checks": dq_checks,
        "dq_anomalies": dq_anomalies,
    }


def player_directory(df: pd.DataFrame) -> pd.DataFrame:
    """One searchable row per person, with every spelling and career span."""
    ordered = df.sort_values("year")
    grouped = ordered.groupby("player_id", sort=False)
    top_teams = (
        df.groupby(["player_id", "team_name"])["minutes_played_total"]
        .sum()
        .reset_index()
        .sort_values("minutes_played_total", ascending=False)
        .groupby("player_id")["team_name"]
        .apply(lambda s: ", ".join(s.head(2)))
    )
    out = pd.DataFrame({
        "player_name": grouped["player_name"].last(),
        "aka": grouped["all_names"].last(),
        "first": grouped["year"].min(),
        "last": grouped["year"].max(),
        "minutes": grouped["minutes_played_total"].sum(),
    })
    out["teams"] = top_teams
    span = np.where(
        out["first"] == out["last"],
        out["first"].astype(str),
        out["first"].astype(str) + "–" + out["last"].astype(str),
    )
    alias = np.where(out["aka"].fillna("") != "", " (aka " + out["aka"].fillna("") + ")", "")
    out["label"] = out["player_name"] + alias + " · " + out["teams"] + " · " + span
    return out.reset_index().sort_values("player_name").reset_index(drop=True)


def percentile_series(values: pd.Series) -> pd.Series:
    valid = values.notna()
    out = pd.Series(np.nan, index=values.index, dtype=float)
    n = int(valid.sum())
    if n:
        out[valid] = (values[valid].rank(method="average") - 0.5) / n * 100.0
    return out


def percentile_against(pool: pd.Series | np.ndarray, value: float) -> float:
    arr = pd.Series(pool).dropna().to_numpy(dtype=float)
    if pd.isna(value) or len(arr) == 0:
        return np.nan
    return float(((arr < value).sum() + 0.5 * (arr == value).sum()) / len(arr) * 100.0)


def compute_season_rankings_and_percentiles(df_season: pd.DataFrame, stat: str, min_mins: int = 300) -> pd.DataFrame:
    res = df_season[[
        "player_id", "player_name", "team_name", "unit", "pos_group",
        "raw_position", "total_games", "minutes_played_total",
    ]].copy()
    res["total_val"] = df_season[stat]
    res["p80_val"] = df_season[f"{stat}_p80"]
    res["p80_qual_val"] = res["p80_val"].where(res["minutes_played_total"] >= min_mins)
    for prefix, col in (("tot", "total_val"), ("p80_all", "p80_val"), ("p80_qual", "p80_qual_val")):
        res[f"{prefix}_comp_rank"] = res[col].rank(ascending=False, method="min")
        res[f"{prefix}_comp_pct"] = percentile_series(res[col])
        for cohort, name in (("unit", "unit"), ("pos_group", "pos")):
            res[f"{prefix}_{name}_rank"] = res.groupby(cohort)[col].rank(ascending=False, method="min")
            res[f"{prefix}_{name}_pct"] = res.groupby(cohort)[col].transform(percentile_series)
    return res


def cohort_pool(df: pd.DataFrame, row: pd.Series, cohort: str, min_mins: int) -> pd.DataFrame:
    pool = df[
        (df["competition"] == row["competition"])
        & (df["year"] == row["year"])
        & (df["minutes_played_total"] >= min_mins)
    ]
    if cohort == "Position":
        return pool[pool["pos_group"] == row["pos_group"]]
    if cohort == "Forwards/Backs":
        return pool[pool["unit"] == row["unit"]]
    return pool


def cohort_name(row: pd.Series, cohort: str) -> str:
    if cohort == "Position":
        return POSITION_PLURALS.get(row["pos_group"], "players")
    if cohort == "Forwards/Backs":
        return row["unit"]
    return "players"


def rank_text(pool_values: pd.Series, value: float, lower_better: bool, in_pool: bool) -> str:
    vals = pd.Series(pool_values).dropna().to_numpy(dtype=float)
    better = (vals < value).sum() if lower_better else (vals > value).sum()
    level = (vals == value).sum() - (1 if in_pool else 0)
    size = len(vals) + (0 if in_pool else 1)
    return f"#{better + 1}{'=' if level > 0 else ''} of {size}"


def scouting_rows(df: pd.DataFrame, row: pd.Series, cohort: str, min_mins: int) -> list[dict]:
    pool = cohort_pool(df, row, cohort, min_mins)
    in_pool = row["row_id"] in set(pool["row_id"])
    group = cohort_name(row, cohort)
    out = []
    for section, stats in SCOUT_SECTIONS.items():
        for stat in stats:
            if stat in ("lineouts_won", "throws_lost") and row["pos_group"] != "Hooker":
                continue
            if stat in ("lineout_catches", "lineout_won_steal") and row["pos_group"] == "Hooker":
                continue
            col = f"{stat}_p80"
            value = row.get(col, np.nan)
            if pd.isna(value) or pool[col].notna().sum() == 0 or (pool[col].fillna(0) == 0).all():
                continue
            pct = percentile_against(pool[col], value)
            good = 100 - pct if stat in LOWER_IS_BETTER else pct
            vals = pool[col].dropna()
            lower = stat in LOWER_IS_BETTER
            rate = stat in RATE_OR_PCT_STATS
            out.append({
                "section": section,
                "stat": stat,
                "label": STAT_LABELS.get(stat, stat),
                "value": value,
                "total": row[stat],
                "pct": good,
                "lower_better": lower,
                "rate": rate,
                "n": len(vals),
                "group": group,
                "rank_p80": rank_text(pool[col], value, lower, in_pool),
                "rank_total": "" if rate else rank_text(pool[stat], row[stat], lower, in_pool),
            })
    return out


def radar_percentile(df: pd.DataFrame, row: pd.Series, stat: str, cohort: str, min_mins: int) -> float:
    pool = cohort_pool(df, row, cohort, min_mins)
    pct = percentile_against(pool[f"{stat}_p80"], row.get(f"{stat}_p80", np.nan))
    if pd.isna(pct):
        return np.nan
    return 100 - pct if stat in LOWER_IS_BETTER else pct


def build_era_adjusted_features(df: pd.DataFrame, min_mins: int) -> pd.DataFrame:
    """Express each stat relative to that season's players in the same position."""
    feats = SIMILARITY_CORE_FEATURES + SIMILARITY_MODERN_FEATURES
    data = {
        f"{feat}__{suffix}": np.full(len(df), np.nan)
        for feat in feats
        for suffix in FEATURE_SUFFIXES
    }

    def fill(frame: pd.DataFrame, tag_pct: str, tag_z: str) -> None:
        idx = df.index.get_indexer(frame.index)
        qualified = frame[frame["minutes_played_total"] >= min_mins]
        ref = qualified if len(qualified) >= 5 else frame
        for feat in feats:
            for raw_col, tag in ((f"{feat}_p80", "p80"), (feat, "tot")):
                vals = frame[raw_col].to_numpy(dtype=float)
                base = np.sort(ref[raw_col].dropna().to_numpy(dtype=float))
                if len(base) == 0:
                    continue
                pct = (np.searchsorted(base, vals, "left") + np.searchsorted(base, vals, "right")) / 2.0 / len(base)
                pct[np.isnan(vals)] = np.nan
                std = base.std()
                z = (vals - base.mean()) / std if std > 0 else np.zeros(len(vals))
                z01 = (np.clip(z, -Z_CLIP, Z_CLIP) + Z_CLIP) / (2 * Z_CLIP)
                z01[np.isnan(vals)] = np.nan
                data[f"{feat}__{tag}_{tag_pct}"][idx] = pct
                data[f"{feat}__{tag}_{tag_z}"][idx] = z01

    for _, grp in df.groupby(["competition", "year", "pos_group"]):
        fill(grp, "pct", "z")
    for _, grp in df.groupby(["competition", "year"]):
        fill(grp, "cpct", "cz")
    return pd.DataFrame(data, index=df.index)


def position_weights(pos: str, feature_list: list[str]) -> dict[str, float]:
    areas = POSITION_AREA_WEIGHTS.get(pos, {})
    counts = Counter(AREA_OF_FEATURE.get(f, "Other") for f in feature_list)
    raw = {}
    for feat in feature_list:
        area = AREA_OF_FEATURE.get(feat, "Other")
        raw[feat] = max(areas.get(area, 5), 1) / counts[area]
    mean = sum(raw.values()) / len(raw)
    scaled = {f: min(w / mean, MAX_STAT_WEIGHT) for f, w in raw.items()}
    mean = sum(scaled.values()) / len(scaled)
    return {f: w / mean for f, w in scaled.items()}


def target_vector(df: pd.DataFrame, feat_df: pd.DataFrame, row_ids: list[str], feature_list: list[str]) -> dict[str, float]:
    rows = df[df["row_id"].isin(row_ids)]
    mins = rows["minutes_played_total"].clip(lower=1).to_numpy(dtype=float)
    vec: dict[str, float] = {}
    for feat in feature_list:
        for suffix in FEATURE_SUFFIXES:
            vals = feat_df.loc[rows.index, f"{feat}__{suffix}"].to_numpy(dtype=float)
            ok = ~np.isnan(vals)
            vec[f"{feat}__{suffix}"] = float(np.average(vals[ok], weights=mins[ok])) if ok.any() else np.nan
        raw = rows[f"{feat}_p80"].to_numpy(dtype=float)
        ok = ~np.isnan(raw)
        vec[f"{feat}_p80"] = float(np.average(raw[ok], weights=mins[ok])) if ok.any() else np.nan
    return vec


def rank_matches(
    df: pd.DataFrame,
    feat_df: pd.DataFrame,
    vec: dict[str, float],
    feature_list: list[str],
    weights: dict[str, float],
    pool_mask: pd.Series,
    p80_weight: float = 0.8,
    pct_blend: float = 0.5,
    across_positions: bool = False,
) -> tuple[pd.DataFrame, dict[str, int], np.ndarray]:
    pool = df[pool_mask]
    n, m = len(pool), len(feature_list)
    if n == 0:
        return pool.assign(similarity=[]), {}, np.zeros((0, 0))
    pct_tag, z_tag = ("cpct", "cz") if across_positions else ("pct", "z")
    gaps = np.full((n, m), np.nan)
    signature = np.ones((n, m))
    sub = feat_df.loc[pool.index]
    for j, feat in enumerate(feature_list):
        def blend(tag: str) -> np.ndarray:
            pct = np.abs(sub[f"{feat}__{tag}_{pct_tag}"].to_numpy(dtype=float) - vec[f"{feat}__{tag}_{pct_tag}"])
            z = np.abs(sub[f"{feat}__{tag}_{z_tag}"].to_numpy(dtype=float) - vec[f"{feat}__{tag}_{z_tag}"])
            return pct_blend * pct + (1 - pct_blend) * z

        gaps[:, j] = p80_weight * blend("p80") + (1 - p80_weight) * blend("tot")
        theirs = np.abs(np.nan_to_num(sub[f"{feat}__p80_{z_tag}"].to_numpy(dtype=float), nan=0.5) - 0.5) * 2 * Z_CLIP
        target = vec.get(f"{feat}__p80_{z_tag}", 0.5)
        mine = 0.0 if pd.isna(target) else abs(target - 0.5) * 2 * Z_CLIP
        signature[:, j] = 1 + SIGNATURE_STRENGTH * (theirs + mine) / 2

    base = np.array([weights.get(f, 1.0) for f in feature_list], dtype=float)
    if across_positions and "pos_group" in pool:
        groups = pool["pos_group"].to_numpy()
        lookup = {g: np.array([position_weights(g, feature_list)[f] for f in feature_list]) for g in set(groups)}
        theirs = np.vstack([lookup[g] for g in groups])
        w = (base + theirs) / 2 * signature
    else:
        w = base * signature

    mask = ~np.isnan(gaps)
    has_data = mask.any(axis=0)
    typical = np.zeros(m)
    typical[has_data] = np.nanquantile(gaps[:, has_data], MISSING_GAP_QUANTILE, axis=0)
    filled = np.where(mask, gaps, typical)
    usable = w * has_data
    dist = (filled * usable).sum(axis=1) / usable.sum(axis=1)
    out = pool.copy()
    out["similarity"] = (1 - dist) * 100
    out["stats_used"] = mask.sum(axis=1)
    return out, {f: j for j, f in enumerate(feature_list)}, gaps


def explain_match(
    cand: pd.Series,
    cand_pct: dict[str, float],
    vec: dict[str, float],
    gaps_row: np.ndarray,
    col_of: dict[str, int],
    weights: dict[str, float],
) -> tuple[str, str]:
    recorded = [f for f in col_of if not np.isnan(gaps_row[col_of[f]])]
    heaviest = sorted(recorded, key=lambda f: -weights.get(f, 1))[: max(4, len(recorded) * 2 // 3)]
    important = sorted(heaviest, key=lambda f: gaps_row[col_of[f]])

    def fmt(feat: str, value: float) -> str:
        return f"{value:.1f}%" if feat in RATE_OR_PCT_STATS else f"{value:.2f}"

    def side(feat: str, value: float, pct: float) -> str:
        return f"{fmt(feat, value)} ({pct * 100:.0f}th)"

    def line(feat: str) -> str:
        them = side(feat, cand[f"{feat}_p80"], cand_pct[feat])
        target = side(feat, vec[f"{feat}_p80"], vec[f"{feat}__p80_pct"])
        return f"{STAT_LABELS.get(feat, feat)}: {them} vs {target}"

    reasons = [line(feat) for feat in important[:3]]
    worst = important[-1] if len(important) > 3 else None
    return " • ".join(reasons), line(worst) if worst else ""


def find_similar(
    df: pd.DataFrame,
    feat_df: pd.DataFrame,
    vec: dict[str, float],
    pos_group: str,
    *,
    exclude_player: str | None = None,
    comp: str | None = None,
    min_mins: int = 300,
    same_role: bool = True,
    year_range: tuple[int, int] | None = None,
    modern_only: bool = False,
    p80_weight: float = 0.8,
    custom_weights: dict[str, float] | None = None,
    one_per_player: bool = True,
    top_n: int = 25,
) -> pd.DataFrame:
    features = list(SIMILARITY_CORE_FEATURES)
    if modern_only:
        features += SIMILARITY_MODERN_FEATURES
    mask = df["minutes_played_total"] >= min_mins
    if comp:
        mask &= df["competition"] == comp
    if same_role:
        mask &= df["pos_group"] == pos_group
    if modern_only:
        mask &= df["year"] >= MODERN_START_YEAR
    if year_range:
        mask &= df["year"].between(*year_range)
    if exclude_player is not None:
        mask &= df["player_id"] != exclude_player
    weights = position_weights(pos_group, features)
    if custom_weights:
        weights.update({k: v for k, v in custom_weights.items() if k in weights})
    ranked, col_of, gaps = rank_matches(
        df, feat_df, vec, features, weights, mask, p80_weight, across_positions=not same_role
    )
    if ranked.empty:
        return pd.DataFrame()
    ranked = ranked.assign(_pos=np.arange(len(ranked))).sort_values("similarity", ascending=False)
    if one_per_player:
        ranked = ranked.drop_duplicates("player_id", keep="first")
    rows = []
    for _, cand in ranked.head(top_n).iterrows():
        cand_pct = {f: feat_df.at[cand.name, f"{f}__p80_pct"] for f in features}
        why, diff = explain_match(cand, cand_pct, vec, gaps[int(cand["_pos"])], col_of, weights)
        rows.append({
            "Player": cand["player_name"],
            "Season": int(cand["year"]),
            "Team": cand["team_name"],
            "Position": cand["pos_group"],
            "Games": int(cand["total_games"]),
            "Minutes": int(cand["minutes_played_total"]),
            "Similarity %": round(float(cand["similarity"]), 1),
            "Stats Compared": int(cand["stats_used"]),
            "Closest On (Them vs Target: per 80, percentile)": why,
            "Biggest Gap": diff,
            "row_id": cand["row_id"],
        })
    return pd.DataFrame(rows)


def best_by_era(df: pd.DataFrame, feat_df: pd.DataFrame, vec: dict[str, float], pos_group: str, **kwargs) -> pd.DataFrame:
    frames = []
    for label, lo, hi in ERA_BANDS:
        kw = dict(kwargs, year_range=(lo, hi), top_n=3)
        part = find_similar(df, feat_df, vec, pos_group, **kw)
        if not part.empty:
            frames.append(part.assign(Era=label))
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def rating_tier(value: float) -> tuple[str, str]:
    for floor, label, colour in RATING_TIERS:
        if value >= floor:
            return label, colour
    return RATING_TIERS[-1][1], RATING_TIERS[-1][2]


def rating_group(row_position: str, pos_group: str) -> str:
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
        out = pd.DataFrame({
            "impact_rating": np.clip(50 + RATING_SCALE * blend, 0, 99),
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


def build_archetypes(df: pd.DataFrame, feat_df: pd.DataFrame) -> pd.DataFrame:
    lf = df[df["pos_group"] == "Loose Forward"]
    if lf.empty:
        return pd.DataFrame()
    z = pd.DataFrame({f: (feat_df.loc[lf.index, f"{f}__p80_z"] - 0.5) * (2 * Z_CLIP) for f in ARCHETYPE_FEATURES})
    values = z.to_numpy(dtype=float)
    seen = ~np.isnan(values)
    filled = np.nan_to_num(values)
    level = filled.sum(axis=1, keepdims=True) / np.maximum(seen.sum(axis=1, keepdims=True), 1)
    shape = (filled - level) * seen
    scores = {}
    for name, signature in ARCHETYPES.items():
        vec = np.array([signature.get(f, 0.0) for f in ARCHETYPE_FEATURES])
        denom = np.sqrt((shape ** 2).sum(axis=1)) * np.sqrt(((vec * seen) ** 2).sum(axis=1))
        scores[name] = (shape * vec).sum(axis=1) / np.where(denom > 0, denom, 1)
    raw = pd.DataFrame(scores, index=lf.index)
    weights = np.exp(raw * 4.0)
    shares = weights.div(weights.sum(axis=1), axis=0) * 100
    ordered = np.argsort(-shares.to_numpy(), axis=1)
    names = np.array(shares.columns)
    shares["primary"] = names[ordered[:, 0]]
    shares["secondary"] = names[ordered[:, 1]]
    shares["level"] = level.ravel()
    shares["no_turnovers"] = np.isnan(z["turnovers_won"].to_numpy())
    return shares


def short_arch(name: str) -> str:
    return name.split(" (")[0]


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
    career: pd.DataFrame,
    profile: pd.DataFrame,
    vec: dict[str, float],
    pos_group: str,
    *,
    exclude: str | None = None,
    min_career: int = 1500,
    same_role: bool = True,
    p80_weight: float = 0.8,
    band: tuple[float, float] | None = None,
    top_n: int = 25,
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
        career, profile, vec, features, weights, mask, p80_weight, across_positions=not same_role
    )
    if ranked.empty:
        return pd.DataFrame()
    ranked = ranked.assign(_pos=np.arange(len(ranked))).sort_values("similarity", ascending=False).head(top_n)
    rows = []
    for idx, cand in ranked.iterrows():
        cand_pct = {f: profile.at[idx, f"{f}__p80_pct"] for f in features}
        why, diff = explain_match(cand, cand_pct, vec, gaps[int(cand["_pos"])], col_of, weights)
        role = cand.get("primary_role")
        rows.append({
            "Player": cand["player_name"],
            "Career": f"{int(cand['first'])}–{int(cand['last'])}",
            "Team": cand["team_name"],
            "Position": cand["pos_group"],
            "Role": short_arch(role) if isinstance(role, str) else "",
            "Seasons": int(cand["seasons"]),
            "Games": int(cand["total_games"]),
            "Minutes": int(cand["minutes_played_total"]),
            "Similarity %": round(float(cand["similarity"]), 1),
            "Stats Compared": int(cand["stats_used"]),
            "Closest On (Them vs Target: career per 80, percentile)": why,
            "Biggest Gap": diff,
            "player_id": cand["player_id"],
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
                "section": section,
                "stat": stat,
                "label": STAT_LABELS.get(stat, stat),
                "value": row[f"{stat}_p80"],
                "total": row[stat],
                "pct": shown,
                "lower_better": lower,
                "rate": rate,
                "group": group,
                "rank_p80": rank_text(pct_pool, pct, lower, in_pool),
                "rank_total": "" if rate else rank_text(total_pool, row[stat], lower, in_pool),
            })
    return out
