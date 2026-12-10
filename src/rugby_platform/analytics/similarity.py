"""Era-adjusted feature standardization and cross-era player similarity search."""

from __future__ import annotations

from collections import Counter

import numpy as np
import pandas as pd

from rugby_platform.config import (
    AREA_OF_FEATURE,
    MAX_STAT_WEIGHT,
    MODERN_START_YEAR,
    POSITION_AREA_WEIGHTS,
    RATE_OR_PCT_STATS,
    SIGNATURE_STRENGTH,
    SIMILARITY_CORE_FEATURES,
    SIMILARITY_MODERN_FEATURES,
    STAT_LABELS,
)

Z_CLIP = 2.5
MISSING_GAP_QUANTILE = 0.35
FEATURE_SUFFIXES = ("p80_pct", "p80_z", "tot_pct", "tot_z", "p80_cpct", "p80_cz", "tot_cpct", "tot_cz")
ERA_BANDS = [("2011–2015", 2009, 2015), ("2016–2021", 2016, 2021), ("2022–2026", 2022, 2100)]


def build_era_adjusted_features(df: pd.DataFrame, min_mins: int) -> pd.DataFrame:
    """Express each stat relative to that season's players in the same position."""
    feats = SIMILARITY_CORE_FEATURES + SIMILARITY_MODERN_FEATURES
    data = {f"{feat}__{suffix}": np.full(len(df), np.nan) for feat in feats for suffix in FEATURE_SUFFIXES}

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
    raw = {feat: max(areas.get(AREA_OF_FEATURE.get(feat, "Other"), 5), 1) / counts[AREA_OF_FEATURE.get(feat, "Other")] for feat in feature_list}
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
        w = (base + np.vstack([lookup[g] for g in groups])) / 2 * signature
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
    cand: pd.Series, cand_pct: dict[str, float], vec: dict[str, float],
    gaps_row: np.ndarray, col_of: dict[str, int], weights: dict[str, float],
) -> tuple[str, str]:
    recorded = [f for f in col_of if not np.isnan(gaps_row[col_of[f]])]
    heaviest = sorted(recorded, key=lambda f: -weights.get(f, 1))[: max(4, len(recorded) * 2 // 3)]
    important = sorted(heaviest, key=lambda f: gaps_row[col_of[f]])

    def line(feat: str) -> str:
        fmt = lambda v: f"{v:.1f}%" if feat in RATE_OR_PCT_STATS else f"{v:.2f}"  # noqa: E731
        them = f"{fmt(cand[f'{feat}_p80'])} ({cand_pct[feat] * 100:.0f}th)"
        target = f"{fmt(vec[f'{feat}_p80'])} ({vec[f'{feat}__p80_pct'] * 100:.0f}th)"
        return f"{STAT_LABELS.get(feat, feat)}: {them} vs {target}"

    reasons = [line(feat) for feat in important[:3]]
    worst = important[-1] if len(important) > 3 else None
    return " • ".join(reasons), line(worst) if worst else ""


def find_similar(
    df: pd.DataFrame, feat_df: pd.DataFrame, vec: dict[str, float], pos_group: str, *,
    exclude_player: str | None = None, comp: str | None = None, min_mins: int = 300,
    same_role: bool = True, year_range: tuple[int, int] | None = None, modern_only: bool = False,
    p80_weight: float = 0.8, custom_weights: dict[str, float] | None = None,
    one_per_player: bool = True, top_n: int = 25,
) -> pd.DataFrame:
    features = list(SIMILARITY_CORE_FEATURES) + (list(SIMILARITY_MODERN_FEATURES) if modern_only else [])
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
    ranked, col_of, gaps = rank_matches(df, feat_df, vec, features, weights, mask, p80_weight, across_positions=not same_role)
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
            "Player": cand["player_name"], "Season": int(cand["year"]), "Team": cand["team_name"],
            "Position": cand["pos_group"], "Games": int(cand["total_games"]), "Minutes": int(cand["minutes_played_total"]),
            "Similarity %": round(float(cand["similarity"]), 1), "Stats Compared": int(cand["stats_used"]),
            "Closest On (Them vs Target: per 80, percentile)": why, "Biggest Gap": diff, "row_id": cand["row_id"],
        })
    return pd.DataFrame(rows)


def best_by_era(df: pd.DataFrame, feat_df: pd.DataFrame, vec: dict[str, float], pos_group: str, **kwargs) -> pd.DataFrame:
    frames = []
    for label, lo, hi in ERA_BANDS:
        part = find_similar(df, feat_df, vec, pos_group, **dict(kwargs, year_range=(lo, hi), top_n=3))
        if not part.empty:
            frames.append(part.assign(Era=label))
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
