"""Loose-forward role archetype classification."""

from __future__ import annotations

import numpy as np
import pandas as pd

from rugby_platform.analytics.similarity import Z_CLIP
from rugby_platform.config import ARCHETYPE_FEATURES, ARCHETYPES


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
