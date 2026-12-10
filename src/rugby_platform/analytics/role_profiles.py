"""Transparent empirical role inference, physical frame badges, and centered player-type / Freak tags."""

from __future__ import annotations

import numpy as np
import pandas as pd

from rugby_platform.config import POSITION_AREA_WEIGHTS

ROLE_SHAPE_FEATURES = [
    "carries_p80", "metres_p80", "passes_p80", "kicks_from_hand_p80",
    "tackles_p80", "lineout_actions_p80", "lineouts_won_p80", "clean_breaks_p80",
    "defenders_beaten_p80", "turnovers_won_p80", "goal_points_p80",
]

ROLE_GROUPS = ["Prop", "Hooker", "Lock", "Loose Forward", "Halfback", "First Five", "Midfield", "Wing", "Full Back"]
TAG_TILT_THRESHOLD = 9.0

PLAYER_TYPE_TEMPLATES: dict[str, dict[str, dict[str, float]]] = {
    "Loose Forward": {
        "All-Action Hybrid": {"Carrying": 0.55, "Breakdown": 0.55},
        "Explosive Ball-Carrier": {"Carrying": 0.65, "Scoring": 0.45, "Breakdown": -0.15},
        "Breakdown Menace": {"Breakdown": 1.0, "Carrying": -0.2},
        "Lineout Enforcer": {"Set Piece": 0.65, "Defence": 0.45},
        "Tackling Machine": {"Defence": 1.0, "Carrying": -0.2},
        "Link Back-Rower": {"Distribution": 0.85, "Carrying": 0.25},
    },
    "Full Back": {
        "Playmaking Counter-Attacker": {"Distribution": 0.55, "Carrying": 0.55},
        "Electric Strike 15": {"Scoring": 0.55, "Carrying": 0.55},
        "Territory Boot 15": {"Kicking": 1.0, "Carrying": -0.2},
        "Counter-Attacking 15": {"Carrying": 1.0, "Distribution": -0.2, "Scoring": -0.2},
        "Safety-First Fullback": {"Defence": 0.75, "Discipline": 0.35},
    },
    "Wing": {
        "Lethal Finisher": {"Scoring": 0.6, "Carrying": 0.5},
        "Roaming Power Wing": {"Carrying": 1.0, "Scoring": -0.2},
        "Playmaking Wing": {"Distribution": 0.85, "Scoring": 0.25},
        "Defensive Wing": {"Defence": 0.85, "Breakdown": 0.25},
    },
    "First Five": {
        "Running Dual-Threat 10": {"Carrying": 0.55, "Scoring": 0.55},
        "Points-Machine Playmaker": {"Kicking": 0.55, "Scoring": 0.55},
        "Territory General": {"Kicking": 1.0, "Scoring": -0.2},
        "Tempo Distributor": {"Distribution": 1.0, "Kicking": -0.2},
        "Defensive 10": {"Defence": 0.8, "Discipline": 0.3},
    },
    "Midfield": {
        "Second Five-Eighth": {"Distribution": 0.55, "Kicking": 0.55},
        "Strike Centre": {"Scoring": 0.55, "Carrying": 0.55},
        "Gain-Line Crash 12": {"Carrying": 1.0, "Scoring": -0.2, "Distribution": -0.2},
        "Defensive Organiser": {"Defence": 0.85, "Breakdown": 0.25},
        "Ball-Playing Centre": {"Distribution": 1.0, "Kicking": -0.2},
    },
    "Halfback": {
        "Sniping Running 9": {"Scoring": 0.55, "Carrying": 0.55},
        "Box-Kick Controller": {"Kicking": 1.0, "Distribution": -0.2},
        "High-Tempo Distributor": {"Distribution": 1.0, "Kicking": -0.2},
        "Scrambling 9": {"Defence": 0.7, "Breakdown": 0.4},
    },
    "Lock": {
        "Ball-Playing Lock": {"Carrying": 0.55, "Distribution": 0.55},
        "Lineout & Breakdown Anchor": {"Set Piece": 0.55, "Breakdown": 0.55},
        "Lineout General": {"Set Piece": 1.0, "Breakdown": -0.2},
        "Engine-Room Enforcer": {"Defence": 0.6, "Breakdown": 0.5},
        "Heavy-Carrying Lock": {"Carrying": 1.0, "Distribution": -0.2},
    },
    "Hooker": {
        "Dynamic Ball-Carrying Hooker": {"Scoring": 0.55, "Carrying": 0.55},
        "Set-Piece Specialist": {"Set Piece": 1.0, "Breakdown": -0.15},
        "Extra-Flanker Hooker": {"Breakdown": 0.85, "Defence": 0.25},
        "Defensive Hooker": {"Defence": 1.0, "Breakdown": -0.2},
    },
    "Prop": {
        "Collision & Breakdown Anchor": {"Defence": 0.55, "Breakdown": 0.55},
        "Ball-Carrying Prop": {"Carrying": 1.0, "Defence": -0.2},
        "Workhorse Tackling Prop": {"Defence": 1.0, "Breakdown": -0.2},
        "Breakdown Prop": {"Breakdown": 1.0, "Defence": -0.2},
        "Disciplined Cornerstone": {"Discipline": 0.8, "Defence": 0.3},
    },
}
BACK_THREE_TEMPLATES = {**PLAYER_TYPE_TEMPLATES["Wing"], **PLAYER_TYPE_TEMPLATES["Full Back"]}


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


def _classify_tags(row: pd.Series, min_mins: int) -> tuple[str, str]:
    pos = str(row.get("pos_group", "Player"))
    mins = float(row.get("minutes_played_total", 0) or 0)
    if mins < min_mins:
        return "Limited Sample / Impact Bench", ""
    imp = row.get("impact_rating", np.nan)
    if pd.isna(imp) or "area_Carrying" not in row.index:
        return "", ""

    imp_f = float(imp)
    p80 = float(row.get("rating_per80", 0) or 0)
    rgrp = str(row.get("rating_group") or pos)
    weights = POSITION_AREA_WEIGHTS.get(rgrp) or POSITION_AREA_WEIGHTS.get(pos, {})
    area_vals = {
        area: float(row[f"area_{area}"])
        for area, w in weights.items()
        if w > 0 and pd.notna(row.get(f"area_{area}", np.nan))
    }
    elite_areas = sum(1 for v in area_vals.values() if v >= 85.0)
    freak = "Statistical Freak" if (p80 >= 82.0 or (p80 >= 76.0 and elite_areas >= 3) or imp_f >= 86.0) else ""

    if len(area_vals) < 3:
        return "", freak
    own_mean = float(np.mean(list(area_vals.values())))
    tilt = {area: val - own_mean for area, val in area_vals.items()}
    templates = (
        PLAYER_TYPE_TEMPLATES.get(rgrp, BACK_THREE_TEMPLATES)
        if pos == "Outside Back"
        else PLAYER_TYPE_TEMPLATES.get(pos, {})
    )
    if not templates:
        return "", freak

    best_tag, best_score = "", -1e9
    for name, spec in templates.items():
        pos_w = sum(w for area, w in spec.items() if w > 0 and area in tilt)
        if pos_w <= 0:
            continue
        score = sum(w * tilt[area] for area, w in spec.items() if area in tilt) / max(pos_w, 1.0)
        if score > best_score:
            best_score, best_tag = score, name
    return (best_tag if best_score >= TAG_TILT_THRESHOLD else ""), freak


def build_role_profiles(df: pd.DataFrame, min_mins: int = 300) -> pd.DataFrame:
    """Compute centered empirical role membership, physical frame, centered player-type tag, and Freak flag."""
    z_df = pd.DataFrame(index=df.index, dtype=float)
    for col in ROLE_SHAPE_FEATURES:
        z_df[col] = np.nan
    for (_, _), grp in df.groupby(["competition", "year"]):
        qual = grp[grp["minutes_played_total"] >= min_mins]
        ref = qual if len(qual) >= 15 else grp
        for col in ROLE_SHAPE_FEATURES:
            if col not in ref.columns:
                continue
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
            "plays_like_label": "",
            "frame_badge": "Balanced Frame",
            "player_type_tag": ptype_list,
            "freak_tag": freak_list,
        }, index=df.index)

    mat = z_df[ROLE_SHAPE_FEATURES].to_numpy(dtype=float)
    seen = ~np.isnan(mat)
    filled = np.nan_to_num(mat)
    obs_count = np.maximum(seen.sum(axis=1, keepdims=True), 1)
    row_mean = filled.sum(axis=1, keepdims=True) / obs_count
    shape = (filled - row_mean) * seen

    scores = {}
    shape_norm = np.sqrt((shape ** 2).sum(axis=1))
    for role, cvec in centroids.items():
        c_seen = cvec * seen
        c_cent = (c_seen - c_seen.sum(axis=1, keepdims=True) / obs_count) * seen
        denom = shape_norm * np.sqrt((c_cent ** 2).sum(axis=1))
        scores[role] = np.where(denom > 1e-9, (shape * c_cent).sum(axis=1) / np.where(denom > 1e-9, denom, 1.0), 0.0)
    raw = pd.DataFrame(scores, index=df.index)
    probs = np.exp(raw * 3.5)
    shares = probs.div(probs.sum(axis=1), axis=0) * 100.0
    names = np.array(shares.columns)
    ordered = np.argsort(-shares.to_numpy(), axis=1)

    p1, p2 = names[ordered[:, 0]], names[ordered[:, 1]]
    s1 = shares.to_numpy()[np.arange(len(df)), ordered[:, 0]]
    s2 = shares.to_numpy()[np.arange(len(df)), ordered[:, 1]]

    labels = []
    for opta_pos, r1, pct1, r2, pct2 in zip(df["pos_group"], p1, s1, p2, s2):
        same_role = (r1 == opta_pos) or (opta_pos == "Outside Back" and r1 in ("Wing", "Full Back"))
        if pct1 < 35.0:
            labels.append("")
        elif not same_role:
            if pct1 >= 38.0:
                tail = f" / {r2} ({pct2:.0f}%)" if pct2 >= 20.0 else ""
                labels.append(f"Opta: {opta_pos} · Plays like {r1} ({pct1:.0f}%){tail}")
            else:
                labels.append("")
        elif pct2 >= 20.0:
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

    return pd.DataFrame({
        "inferred_primary": p1,
        "inferred_secondary": p2,
        "inferred_primary_pct": np.round(s1, 1),
        "inferred_secondary_pct": np.round(s2, 1),
        "plays_like_label": labels,
        "frame_badge": [_frame_label(hz, wz) for hz, wz in zip(h_z, w_z)],
        "player_type_tag": ptype_list,
        "freak_tag": freak_list,
    }, index=df.index)
