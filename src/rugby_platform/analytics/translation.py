"""Empirical NPC-to-Super Rugby translation curves from dual-competition player-years."""

from __future__ import annotations

import numpy as np
import pandas as pd

from rugby_platform.analytics.percentiles import percentile_against
from rugby_platform.config import RATE_OR_PCT_STATS, STAT_LABELS

TRANSLATION_STATS = [
    "carries", "metres", "av_gain", "defenders_beaten", "clean_breaks",
    "passes", "try_assist", "tries", "tackles", "true_tackle_pct", "turnovers_won",
]


def build_npc_sr_translation(df: pd.DataFrame, min_mins: int = 300) -> pd.DataFrame:
    """Estimate empirical NPC -> Super Rugby translation ratios from same-year dual-comp qualifiers."""
    qual = df[df["minutes_played_total"] >= min_mins].copy()
    npc = qual[qual["competition"] == "NPC"].set_index(["player_id", "year"])
    sr = qual[qual["competition"] == "Super Rugby"].set_index(["player_id", "year"])
    common_idx = npc.index.intersection(sr.index)
    if len(common_idx) < 5:
        return pd.DataFrame()

    n_sub = npc.loc[common_idx]
    s_sub = sr.loc[common_idx]
    rows = []
    for unit in ("Forwards", "Backs"):
        um = (n_sub["unit"] == unit) & (s_sub["unit"] == unit)
        if um.sum() < 3:
            continue
        for stat in TRANSLATION_STATS:
            col = stat if stat in RATE_OR_PCT_STATS else f"{stat}_p80"
            nv = n_sub.loc[um, col].to_numpy(dtype=float)
            sv = s_sub.loc[um, col].to_numpy(dtype=float)
            ok = (~np.isnan(nv)) & (~np.isnan(sv)) & (nv > 0.2 if stat not in RATE_OR_PCT_STATS else nv > 10)
            if ok.sum() < 5:
                continue
            ratios = np.clip(sv[ok] / nv[ok], 0.25, 2.5)
            rows.append({
                "unit": unit,
                "stat": stat,
                "sample_pairs": int(ok.sum()),
                "ratio_p25": round(float(np.quantile(ratios, 0.25)), 3),
                "ratio_median": round(float(np.median(ratios)), 3),
                "ratio_p75": round(float(np.quantile(ratios, 0.75)), 3),
            })
    return pd.DataFrame(rows)


def project_npc_to_super_rugby(
    df: pd.DataFrame, trans_df: pd.DataFrame, row: pd.Series, min_mins: int = 300
) -> pd.DataFrame:
    """Project an NPC player's season rates into the latest Super Rugby position cohort."""
    if row["competition"] != "NPC" or trans_df.empty:
        return pd.DataFrame()
    sr_latest_yr = int(df[df["competition"] == "Super Rugby"]["year"].max())
    sr_pool = df[
        (df["competition"] == "Super Rugby")
        & (df["year"] == sr_latest_yr)
        & (df["minutes_played_total"] >= min_mins)
        & (df["pos_group"] == row["pos_group"])
    ]
    if sr_pool.empty:
        sr_pool = df[
            (df["competition"] == "Super Rugby")
            & (df["year"] == sr_latest_yr)
            & (df["minutes_played_total"] >= min_mins)
            & (df["unit"] == row["unit"])
        ]

    unit_trans = trans_df[trans_df["unit"] == row["unit"]]
    out = []
    for _, tr in unit_trans.iterrows():
        stat = tr["stat"]
        col = stat if stat in RATE_OR_PCT_STATS else f"{stat}_p80"
        val = row.get(col, np.nan)
        if pd.isna(val) or val <= 0:
            continue
        proj = float(val) * float(tr["ratio_median"])
        lo = float(val) * float(tr["ratio_p25"])
        hi = float(val) * float(tr["ratio_p75"])
        if stat == "true_tackle_pct":
            proj, lo, hi = min(proj, 99.0), min(lo, 99.0), min(hi, 99.0)
        sr_pct = percentile_against(sr_pool[col], proj) if col in sr_pool.columns else np.nan
        out.append({
            "Stat": STAT_LABELS.get(stat, stat),
            "NPC /80": round(float(val), 2),
            "Translation Factor": f"x{tr['ratio_median']:.2f} (n={int(tr['sample_pairs'])})",
            "Projected SR /80": round(proj, 2),
            "Range (IQR)": f"{lo:.2f} - {hi:.2f}",
            f"Proj SR {sr_latest_yr} %ile": round(float(sr_pct), 0) if pd.notna(sr_pct) else None,
        })
    return pd.DataFrame(out)
