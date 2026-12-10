"""Season rankings, cohort pools, scouting rows, and radar percentiles."""

from __future__ import annotations

import numpy as np
import pandas as pd

from rugby_platform.config import (
    HOOKER_ONLY_STATS,
    LOWER_IS_BETTER,
    POSITION_PLURALS,
    RATE_OR_PCT_STATS,
    SCOUT_SECTIONS,
    STAT_LABELS,
)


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
            if stat in HOOKER_ONLY_STATS and row["pos_group"] != "Hooker":
                continue
            if stat in ("lineout_catches", "lineout_won_steal") and row["pos_group"] == "Hooker":
                continue
            col = f"{stat}_p80"
            if col not in pool.columns:
                continue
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
