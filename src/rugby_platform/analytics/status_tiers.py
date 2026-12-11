"""Seasonal elite status tiers layered over the OTW ladder: Phenom, Apex and Sovereign.

Ranked within one competition-season (NPC and Super Rugby never share a top 5):
  - Apex: top 5 impact_rating among qualified players, any position, any age.
  - Phenom: an Apex player who is under 24 (unknown DOB uses MISSING_AGE_DEFAULT).
  - Sovereign: top 5 Prodigies (from the 15 jersey boards) by impact_rating.
A player shows only their highest badge: Phenom > Apex > Sovereign > Prodigy > ...
"""

from __future__ import annotations

import pandas as pd

from rugby_platform.analytics.otw import MISSING_AGE_DEFAULT

ELITE_TOP_N = 5
STATUS_ORDER = ("Phenom", "Apex", "Sovereign", "Prodigy", "Rising Star", "Diamond Prospect", "One To Watch")


def build_season_status(
    df: pd.DataFrame, competition: str, year: int, min_mins: int, prodigy_row_ids: set[str], top_n: int = ELITE_TOP_N
) -> dict[str, str]:
    """Map row_id -> 'Phenom' | 'Apex' | 'Sovereign' for one competition-season."""
    season = df[(df["competition"] == competition) & (df["year"] == year) & df["impact_rating"].notna()]
    ranked = season.sort_values(["impact_rating", "rating_per80"], ascending=False)
    status: dict[str, str] = {}
    for rid in ranked.loc[ranked["row_id"].isin(prodigy_row_ids), "row_id"].head(top_n):
        status[str(rid)] = "Sovereign"
    for _, r in ranked[ranked["minutes_played_total"] >= min_mins].head(top_n).iterrows():
        age = float(r["age"]) if pd.notna(r.get("age")) else MISSING_AGE_DEFAULT
        status[str(r["row_id"])] = "Phenom" if age < 24.0 else "Apex"
    return status


def display_tier(otw_tier: str, status: str) -> str:
    """Highest badge wins: an elite status replaces the OTW ladder badge instead of stacking."""
    return status or otw_tier or ""
