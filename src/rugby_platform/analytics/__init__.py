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
from rugby_platform.analytics.freaks import build_freaks_board
from rugby_platform.analytics.insights import (
    first_since_records,
    honours_and_combos,
    rating_driver_breakdown,
    scout_summary,
)
from rugby_platform.analytics.loader import load_warehouse_frames, player_directory
from rugby_platform.analytics.otw import (
    XV_POSITIONS,
    build_otw_board,
    build_scout_narrative,
    filter_jersey_pool,
)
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
    OVR_TIERS,
    RATING_TIERS,
    build_ratings,
    ovr_tier,
    rating_group,
    rating_ranks,
    rating_tier,
)
from rugby_platform.analytics.role_profiles import build_role_profiles
from rugby_platform.analytics.similarity import (
    FEATURE_SUFFIXES,
    best_by_era,
    build_era_adjusted_features,
    explain_match,
    find_similar,
    match_strength_band,
    position_weights,
    rank_matches,
    resolve_scope_mask,
    target_vector,
)
from rugby_platform.analytics.social_cards import render_spotlight_card, render_then_vs_now_card
from rugby_platform.analytics.status_tiers import STATUS_ORDER, build_season_status, display_tier
from rugby_platform.analytics.translation import build_npc_sr_translation, project_npc_to_super_rugby

__all__ = [
    "CAREER_ERAS",
    "CAREER_SECTIONS",
    "FEATURE_SUFFIXES",
    "OVR_TIERS",
    "RATING_TIERS",
    "XV_POSITIONS",
    "best_by_era",
    "build_archetypes",
    "build_career_table",
    "build_era_adjusted_features",
    "build_freaks_board",
    "build_npc_sr_translation",
    "build_otw_board",
    "build_season_status",
    "display_tier",
    "STATUS_ORDER",
    "build_ratings",
    "build_role_profiles",
    "build_scout_narrative",
    "career_rows",
    "career_seasons",
    "career_vector",
    "cohort_name",
    "cohort_pool",
    "compute_season_rankings_and_percentiles",
    "explain_match",
    "filter_jersey_pool",
    "find_similar",
    "find_similar_careers",
    "first_since_records",
    "honours_and_combos",
    "load_warehouse_frames",
    "match_strength_band",
    "ovr_tier",
    "percentile_against",
    "percentile_series",
    "player_directory",
    "position_weights",
    "project_npc_to_super_rugby",
    "radar_percentile",
    "rank_matches",
    "rank_text",
    "rating_driver_breakdown",
    "rating_group",
    "rating_ranks",
    "rating_tier",
    "render_spotlight_card",
    "render_then_vs_now_card",
    "resolve_scope_mask",
    "scout_summary",
    "scouting_rows",
    "short_arch",
    "target_vector",
    "weighted_profile",
]
