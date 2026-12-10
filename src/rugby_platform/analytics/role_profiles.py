"""Transparent empirical role inference, physical frame badges, and player-type / Freak tags."""

from __future__ import annotations

import numpy as np
import pandas as pd

from rugby_platform.config import POSITION_AREA_WEIGHTS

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


def _area(row: pd.Series, area: str) -> float:
    val = row.get(f"area_{area}", np.nan)
    return float(val) if pd.notna(val) else 50.0


def _classify_tags(row: pd.Series, min_mins: int) -> tuple[str, str]:
    pos = str(row.get("pos_group", "Player"))
    mins = float(row.get("minutes_played_total", 0) or 0)
    if mins < min_mins:
        return "Limited Sample / Impact Bench", ""
    imp = row.get("impact_rating", np.nan)
    if pd.isna(imp) or "area_Carrying" not in row.index:
        return f"All-Round {pos}", ""

    imp_f = float(imp)
    rpct = float(row.get("rating_pct", 0) or 0)
    rgrp = str(row.get("rating_group") or pos)
    weights = POSITION_AREA_WEIGHTS.get(rgrp, {})
    elite_areas = sum(
        1 for area, w in weights.items()
        if w > 0 and pd.notna(row.get(f"area_{area}", np.nan)) and float(row[f"area_{area}"]) >= 85.0
    )
    freak = "Analytical Freak" if (imp_f >= 85.0 or (rpct >= 96.0 and elite_areas >= 3) or (imp_f >= 80.0 and elite_areas >= 4)) else ""

    car, sco, dis, kic = _area(row, "Carrying"), _area(row, "Scoring"), _area(row, "Distribution"), _area(row, "Kicking")
    def_, bre, set_ = _area(row, "Defence"), _area(row, "Breakdown"), _area(row, "Set Piece")

    if pos == "Loose Forward":
        if car >= 80 and bre >= 80:
            ptype = "All-Action Hybrid"
        elif car >= 75 and sco >= 75:
            ptype = "Explosive Ball-Carrier"
        elif bre >= 80:
            ptype = "Breakdown Menace"
        elif set_ >= 75 and def_ >= 65:
            ptype = "Lineout Enforcer"
        elif def_ >= 75:
            ptype = "Tackling Machine"
        elif dis >= 75:
            ptype = "Link Back-Rower"
        else:
            ptype = "Workhorse Back-Rower"
    elif pos == "Full Back":
        if dis >= 70 and car >= 65:
            ptype = "Playmaking Counter-Attacker"
        elif sco >= 80 and car >= 80:
            ptype = "Electric Strike 15"
        elif kic >= 75:
            ptype = "Territory Boot 15"
        elif car >= 70:
            ptype = "Counter-Attacking 15"
        elif def_ >= 75:
            ptype = "Safety-First Fullback"
        else:
            ptype = "Balanced Fullback"
    elif pos == "Wing":
        if sco >= 80 and car >= 75:
            ptype = "Lethal Finisher"
        elif car >= 75:
            ptype = "Roaming Power Wing"
        elif dis >= 75:
            ptype = "Playmaking Wing"
        elif def_ >= 75:
            ptype = "Defensive Wing"
        else:
            ptype = "Touchline Finisher"
    elif pos == "First Five":
        if car >= 70 and sco >= 75:
            ptype = "Running Dual-Threat 10"
        elif kic >= 75 and sco >= 75:
            ptype = "Points-Machine Playmaker"
        elif kic >= 70:
            ptype = "Territory General"
        elif dis >= 75:
            ptype = "Tempo Distributor"
        else:
            ptype = "Game-Managing 10"
    elif pos == "Midfield":
        if dis >= 75 and kic >= 70:
            ptype = "Second Five-Eighth"
        elif car >= 75 and sco >= 70:
            ptype = "Strike Centre"
        elif car >= 75:
            ptype = "Gain-Line Crash 12"
        elif def_ >= 75:
            ptype = "Defensive Organiser"
        elif dis >= 75:
            ptype = "Ball-Playing Centre"
        else:
            ptype = "All-Round Midfielder"
    elif pos == "Halfback":
        if sco >= 75 and car >= 70:
            ptype = "Sniping Running 9"
        elif kic >= 75:
            ptype = "Box-Kick Controller"
        elif dis >= 75:
            ptype = "High-Tempo Distributor"
        elif def_ >= 75:
            ptype = "Scrambling 9"
        else:
            ptype = "Classic Link Halfback"
    elif pos == "Lock":
        if car >= 75 and dis >= 75:
            ptype = "Ball-Playing Lock"
        elif set_ >= 75 and bre >= 75:
            ptype = "Lineout & Breakdown Anchor"
        elif set_ >= 75:
            ptype = "Lineout General"
        elif bre >= 75 or def_ >= 75:
            ptype = "Engine-Room Enforcer"
        elif car >= 75:
            ptype = "Heavy-Carrying Lock"
        else:
            ptype = "Workhorse Lock"
    elif pos == "Hooker":
        if sco >= 75 and car >= 70:
            ptype = "Dynamic Ball-Carrying Hooker"
        elif set_ >= 75:
            ptype = "Set-Piece Specialist"
        elif bre >= 75:
            ptype = "Extra-Flanker Hooker"
        elif def_ >= 75:
            ptype = "Defensive Hooker"
        else:
            ptype = "All-Round Hooker"
    elif pos == "Prop":
        if set_ >= 75 and bre >= 75:
            ptype = "Scrum & Breakdown Anchor"
        elif car >= 75:
            ptype = "Ball-Carrying Prop"
        elif def_ >= 75:
            ptype = "Workhorse Tackling Prop"
        elif set_ >= 75:
            ptype = "Set-Piece Cornerstone"
        else:
            ptype = "Tight-Five Anchor"
    else:
        ptype = f"All-Round {pos}"
    return ptype, freak


def build_role_profiles(df: pd.DataFrame, min_mins: int = 300) -> pd.DataFrame:
    """Compute empirical soft role membership, physical frame, player-type tag, and Freak flag."""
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

    qual_mask = (df["minutes_played_total"] >= min_mins) & (df["pos_group"].isin(ROLE_GROUPS))
    centroids = {}
    for role in ROLE_GROUPS:
        sub = z_df.loc[qual_mask & (df["pos_group"] == role)]
        if len(sub) >= 3:
            centroids[role] = sub.mean(skipna=True).fillna(0.0).to_numpy(dtype=float)

    tags = [_classify_tags(r, min_mins) for _, r in df.iterrows()]
    ptype_list = [t[0] for t in tags]
    freak_list = [t[1] for t in tags]

    if not centroids:
        return pd.DataFrame({
            "inferred_primary": df["pos_group"],
            "inferred_secondary": df["pos_group"],
            "inferred_primary_pct": 100.0,
            "inferred_secondary_pct": 0.0,
            "plays_like_label": "Plays like " + df["pos_group"],
            "frame_badge": "Balanced Frame",
            "player_type_tag": ptype_list,
            "freak_tag": freak_list,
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

    h_z = pd.Series(np.nan, index=df.index, dtype=float)
    w_z = pd.Series(np.nan, index=df.index, dtype=float)
    for _, grp in df.groupby("pos_group"):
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
        "player_type_tag": ptype_list,
        "freak_tag": freak_list,
    }, index=df.index)
