"""Public analytics API re-exports (Streamlit-independent)."""

from rugby_platform.analytics.archetypes import build_archetypes, short_arch
from rugby_platform.analytics.careers import (
    CAREER_ERAS,
    CAREER_SECTIONS,
    build_career_table,
    career_rows,
    career_seasons,
    career_vector,
    find_similar_careers,
    weighted_profile,
)
from rugby_platform.analytics.loader import load_warehouse_frames, player_directory
from rugby_platform.analytics.percentiles import (
    cohort_name,
    cohort_pool,
    compute_season_rankings_and_percentiles,
    percentile_against,
    percentile_series,
    radar_percentile,
    rank_text,
    scouting_rows,
)
from rugby_platform.analytics.ratings import (
    RATING_TIERS,
    build_ratings,
    rating_group,
    rating_ranks,
    rating_tier,
)
from rugby_platform.analytics.similarity import (
    ERA_BANDS,
    FEATURE_SUFFIXES,
    best_by_era,
    build_era_adjusted_features,
    explain_match,
    find_similar,
    position_weights,
    rank_matches,
    target_vector,
)

__all__ = [
    "CAREER_ERAS",
    "CAREER_SECTIONS",
    "ERA_BANDS",
    "FEATURE_SUFFIXES",
    "RATING_TIERS",
    "best_by_era",
    "build_archetypes",
    "build_career_table",
    "build_era_adjusted_features",
    "build_ratings",
    "career_rows",
    "career_seasons",
    "career_vector",
    "cohort_name",
    "cohort_pool",
    "compute_season_rankings_and_percentiles",
    "explain_match",
    "find_similar",
    "find_similar_careers",
    "load_warehouse_frames",
    "percentile_against",
    "percentile_series",
    "player_directory",
    "position_weights",
    "radar_percentile",
    "rank_matches",
    "rank_text",
    "rating_group",
    "rating_ranks",
    "rating_tier",
    "scouting_rows",
    "short_arch",
    "target_vector",
    "weighted_profile",
]
