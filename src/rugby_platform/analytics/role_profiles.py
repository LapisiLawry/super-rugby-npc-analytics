"""Transparent empirical role inference ('Plays like...') and physical frame tags."""

from __future__ import annotations

import numpy as np
import pandas as pd

ROLE_SHAPE_FEATURES = [
    "carries_p80", "metres_p80", "passes_p80", "kicks_from_hand_p80",
    "tackles_p80", "lineout_actions_p80", "clean_breaks_p80",
    "defenders_beaten_p80", "turnovers_won_p80", "goal_points_p80",
]

ROLE_GROUPS = ["Prop", "Hooker", "Lock", "Loose Forward", "Halfback", "First Five", "Midfield", "Wing", "Full Back"]


def _frame_label(h_z: float, w_z: float) -> str:
    if pd.isna(h_z) and pd.isna(w_z):
        return "Frame Unknown"
    vals = [v for v in (h_z, w_z) if pd.notna(v)]
    avg = float(np.mean(vals))
    if avg <= -0.65:
        return "Compact / Agile"
    if avg >= 0.65:
        return "Tall / Heavy Frame"
    return "Balanced Frame"


def build_role_profiles(df: pd.DataFrame, min_mins: int = 300) -> pd.DataFrame:
    """Compute empirical soft role membership ('Plays like 10/15') and within-position physical frame."""
    # Z-score each feature across all qualified players within each competition-season
    z_df = pd.DataFrame(index=df.index, dtype=float)
    for col in ROLE_SHAPE_FEATURES:
        z_df[col] = np.nan
    for (_, _), grp in df.groupby(["competition", "year"]):
        qual = grp[grp["minutes_played_total"] >= min_mins]
        ref = qual if len(qual) >= 15 else grp
        for col in ROLE_SHAPE_FEATURES:
            vals = ref[col].dropna()
            if len(vals) < 5 or vals.std() == 0:
                continue
            z_df.loc[grp.index, col] = np.clip((grp[col] - vals.mean()) / vals.std(), -3.0, 3.0)

    # Empirical role centroids from qualified players cleanly labelled into the 9 roles
    qual_mask = (df["minutes_played_total"] >= min_mins) & (df["pos_group"].isin(ROLE_GROUPS))
    centroids = {}
    for role in ROLE_GROUPS:
        sub = z_df.loc[qual_mask & (df["pos_group"] == role)]
        if len(sub) >= 3:
            centroids[role] = sub.mean(skipna=True).fillna(0.0).to_numpy(dtype=float)

    if not centroids:
        return pd.DataFrame({
            "inferred_primary": df["pos_group"],
            "inferred_secondary": df["pos_group"],
            "inferred_primary_pct": 100.0,
            "inferred_secondary_pct": 0.0,
            "plays_like_label": "Plays like " + df["pos_group"],
            "frame_badge": "Balanced Frame",
        }, index=df.index)

    mat = z_df[ROLE_SHAPE_FEATURES].to_numpy(dtype=float)
    seen = ~np.isnan(mat)
    filled = np.nan_to_num(mat)
    scores = {}
    for role, cvec in centroids.items():
        denom = np.sqrt((filled ** 2).sum(axis=1)) * np.sqrt(((cvec * seen) ** 2).sum(axis=1))
        scores[role] = (filled * cvec).sum(axis=1) / np.where(denom > 0, denom, 1.0)
    raw = pd.DataFrame(scores, index=df.index)
    probs = np.exp(raw * 3.5)
    shares = probs.div(probs.sum(axis=1), axis=0) * 100.0
    names = np.array(shares.columns)
    ordered = np.argsort(-shares.to_numpy(), axis=1)

    p1 = names[ordered[:, 0]]
    p2 = names[ordered[:, 1]]
    s1 = shares.to_numpy()[np.arange(len(df)), ordered[:, 0]]
    s2 = shares.to_numpy()[np.arange(len(df)), ordered[:, 1]]

    labels = []
    for opta_pos, r1, pct1, r2, pct2 in zip(df["pos_group"], p1, s1, p2, s2):
        if r1 != opta_pos and pct1 >= 30:
            labels.append(f"Opta: {opta_pos} · Plays like {r1} ({pct1:.0f}%) / {r2} ({pct2:.0f}%)")
        elif pct2 >= 20:
            labels.append(f"Plays like {r1} ({pct1:.0f}%) / {r2} ({pct2:.0f}%)")
        else:
            labels.append(f"Plays like {r1} ({pct1:.0f}%)")

    # Within-position height & weight z-scores for frame badge
    h_z = pd.Series(np.nan, index=df.index, dtype=float)
    w_z = pd.Series(np.nan, index=df.index, dtype=float)
    for pos, grp in df.groupby("pos_group"):
        for col, target in (("height_cm", h_z), ("weight_kg", w_z)):
            vals = grp[col].dropna()
            if len(vals) >= 5 and vals.std() > 0:
                target.loc[grp.index] = (grp[col] - vals.mean()) / vals.std()

    frames = [_frame_label(hz, wz) for hz, wz in zip(h_z, w_z)]
    return pd.DataFrame({
        "inferred_primary": p1,
        "inferred_secondary": p2,
        "inferred_primary_pct": np.round(s1, 1),
        "inferred_secondary_pct": np.round(s2, 1),
        "plays_like_label": labels,
        "frame_badge": frames,
    }, index=df.index)
