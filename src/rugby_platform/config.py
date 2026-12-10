"""Shared configuration, paths, and rugby domain stat definitions."""

from __future__ import annotations

import os
from pathlib import Path

PACKAGE_ROOT = Path(__file__).resolve().parents[2]
DBT_PROJECT_DIR = PACKAGE_ROOT / "dbt_project"


def get_raw_dir() -> Path:
    raw = os.getenv("RUGBY_RAW_DIR")
    if raw:
        return Path(raw).expanduser().resolve()
    default_real = PACKAGE_ROOT / "data" / "raw"
    if default_real.exists() and any(default_real.glob("opta_*.txt")):
        return default_real
    return PACKAGE_ROOT / "data" / "synthetic"


def get_synthetic_dir() -> Path:
    return PACKAGE_ROOT / "data" / "synthetic"


def get_db_path() -> Path:
    val = os.getenv("RUGBY_DB_PATH")
    if val:
        return Path(val).expanduser().resolve()
    return PACKAGE_ROOT / "data" / "warehouse" / "rugby.duckdb"


def get_parquet_dir() -> Path:
    val = os.getenv("RUGBY_PARQUET_DIR")
    if val:
        return Path(val).expanduser().resolve()
    return PACKAGE_ROOT / "data" / "parquet"


# -------------------------------------------------------------------
# 1. STAT DEFINITIONS (exact Opta stat taxonomy & domain mappings)
# -------------------------------------------------------------------
TIER_1_CORE_STATS = [
    "carries", "metres", "clean_breaks", "defenders_beaten", "offloads",
    "passes", "try_assist", "tries", "points", "tackles", "missed_tackles",
    "true_tackle_pct", "turnovers_won", "turnovers_conceded", "lineout_catches",
    "lineout_won_steal", "kicks_from_hand", "conversion_goals", "penalty_goals",
    "missed_conversion_goals", "missed_penalty_goals", "penalties_conceded", "pen_defs",
    "pen_offs", "bad_passes", "lineouts_won", "throws_lost", "yellow_cards",
    "red_cards",
]

TIER_2_MODERN_STATS = [
    "post_contact_metres", "av_post_contact_metres", "carries_crossed_gain_line",
    "carries_not_made_gain_line", "av_gain", "carry_dominant",
    "dominant_carry_percent", "dominant_tackles", "tackle_turnover",
    "tackle_try_saver", "tackle_offload_allowed", "tackle_penalty_conceded",
    "ruck_arrival", "ruck_arrival_attack", "ruck_arrival_defence",
    "att_ruck_arrival_effectiveness", "def_ruck_arrival_effectiveness",
    "line_break_assists", "touches", "handling_error", "kick_metres",
    "carries_one_out_drive", "carries_one_out_drive_metres",
    "carries_pick_and_go", "carries_pick_and_go_metres", "carries_kick_return",
    "carries_kick_return_metres", "carries_support_metres",
]

TIER_3_2026_STATS = [
    "ruck_arrivals_within_1st_3", "tackle_height_legs",
    "tackle_height_lower_torso", "tackle_height_upper_torso",
    "tackle_height_no_contact", "tackles_try_conceded",
]

ALWAYS_DERIVED = {"av_gain"}
ALL_TRACKED_STATS = TIER_1_CORE_STATS + TIER_2_MODERN_STATS + TIER_3_2026_STATS
EXTRA_RAW_STATS = ["lineout_takes", "lineouts_to_own_player"]

RATE_OR_PCT_STATS = {
    "goal_pct", "true_tackle_pct", "av_post_contact_metres", "av_gain",
    "dominant_carry_percent", "att_ruck_arrival_effectiveness",
    "def_ruck_arrival_effectiveness",
}

LOWER_IS_BETTER = {
    "missed_tackles", "turnovers_conceded", "penalties_conceded", "pen_defs",
    "pen_offs", "bad_passes", "handling_error", "yellow_cards", "red_cards",
    "throws_lost", "tackle_offload_allowed", "tackle_penalty_conceded",
    "tackles_try_conceded", "carries_not_made_gain_line",
    "missed_conversion_goals", "missed_penalty_goals",
}

SIMILARITY_CORE_FEATURES = [
    "carries", "metres", "clean_breaks", "defenders_beaten", "offloads",
    "passes", "try_assist", "tries", "tackles", "missed_tackles",
    "true_tackle_pct", "turnovers_won", "lineout_actions", "kicks_from_hand",
]

SIMILARITY_MODERN_FEATURES = [
    "post_contact_metres", "carries_crossed_gain_line", "carry_dominant",
    "dominant_tackles", "tackle_turnover", "ruck_arrival_attack",
    "ruck_arrival_defence", "line_break_assists",
]

STAT_LABELS = {
    "carries": "Carries", "metres": "Metres Gained",
    "clean_breaks": "Clean Breaks", "defenders_beaten": "Defenders Beaten",
    "offloads": "Offloads", "passes": "Passes", "try_assist": "Try Assists",
    "tries": "Tries", "points": "Points", "tackles": "Tackles Made",
    "missed_tackles": "Missed Tackles", "true_tackle_pct": "True Tackle %",
    "turnovers_won": "Turnovers Won", "turnovers_conceded": "Turnovers Conceded",
    "lineout_catches": "Lineout Catches", "lineout_won_steal": "Lineout Steals",
    "lineout_actions": "Lineout Catches + Steals",
    "kicks_from_hand": "Kicks from Hand", "conversion_goals": "Conversions Made",
    "penalty_goals": "Penalty Goals Made",
    "missed_conversion_goals": "Conversions Missed", "missed_penalty_goals": "Penalty Goals Missed",
    "penalties_conceded": "Penalties Conceded", "pen_defs": "Defensive Penalties",
    "pen_offs": "Attacking Penalties", "bad_passes": "Bad Passes",
    "lineouts_won": "Hooker Throws Won", "throws_lost": "Hooker Throws Lost",
    "yellow_cards": "Yellow Cards", "red_cards": "Red Cards",
    "post_contact_metres": "Post-Contact Metres",
    "av_post_contact_metres": "Post-Contact Metres per Carry",
    "carries_crossed_gain_line": "Gain-Line Carries",
    "carries_not_made_gain_line": "Carries Behind Gain Line",
    "av_gain": "Metres per Carry", "carry_dominant": "Dominant Carries",
    "dominant_carry_percent": "Dominant Carry %",
    "dominant_tackles": "Dominant Tackles", "tackle_turnover": "Tackle Turnovers",
    "tackle_try_saver": "Try-Saving Tackles",
    "tackle_offload_allowed": "Offloads Allowed in Tackle",
    "tackle_penalty_conceded": "Penalties Conceded in Tackle",
    "ruck_arrival": "Total Ruck Arrivals",
    "ruck_arrival_attack": "Attacking Ruck Arrivals",
    "ruck_arrival_defence": "Defensive Ruck Arrivals",
    "att_ruck_arrival_effectiveness": "Attacking Ruck Effectiveness",
    "def_ruck_arrival_effectiveness": "Defensive Ruck Effectiveness",
    "line_break_assists": "Line-Break Assists", "touches": "Touches",
    "handling_error": "Handling Errors", "kick_metres": "Kick Metres",
    "carries_one_out_drive": "One-Out Drive Carries",
    "carries_one_out_drive_metres": "One-Out Drive Metres",
    "carries_pick_and_go": "Pick & Go Carries",
    "carries_pick_and_go_metres": "Pick & Go Metres",
    "carries_kick_return": "Kick Return Carries",
    "carries_kick_return_metres": "Kick Return Metres",
    "carries_support_metres": "Support Carry Metres",
    "ruck_arrivals_within_1st_3": "Ruck Arrivals (First 3s)",
    "tackle_height_legs": "Tackle Height: Legs",
    "tackle_height_lower_torso": "Tackle Height: Lower Torso",
    "tackle_height_upper_torso": "Tackle Height: Upper Torso",
    "tackle_height_no_contact": "Tackle Height: No Contact",
    "tackles_try_conceded": "Tries Conceded from Tackle",
}

TEAM_NAME_FIXES = {
    "Brumbies": "ACT Brumbies",
    "Force": "Western Force",
    "Rebels": "Melbourne Rebels",
    "Reds": "Queensland Reds",
    "Waratahs": "NSW Waratahs",
    "Bay Of Plenty": "Bay of Plenty",
    "Manawatu": "Manawatū",
}

SCOUT_SECTIONS = {
    "Scoring & Creating": ["tries", "try_assist", "line_break_assists", "clean_breaks"],
    "Carrying": [
        "carries", "metres", "av_gain", "defenders_beaten",
        "post_contact_metres", "carries_crossed_gain_line", "carry_dominant",
    ],
    "Passing & Kicking": ["passes", "offloads", "bad_passes", "kicks_from_hand", "kick_metres"],
    "Defence": ["tackles", "true_tackle_pct", "missed_tackles", "dominant_tackles", "tackle_try_saver"],
    "Breakdown": ["turnovers_won", "tackle_turnover", "ruck_arrival_attack", "ruck_arrival_defence"],
    "Set Piece": ["lineout_catches", "lineout_won_steal", "lineouts_won", "throws_lost"],
    "Discipline & Errors": ["penalties_conceded", "turnovers_conceded", "handling_error", "yellow_cards"],
}

RADAR_STATS = {
    "Prop": ["carries", "metres", "defenders_beaten", "passes", "tackles", "true_tackle_pct", "turnovers_won", "penalties_conceded"],
    "Hooker": ["carries", "metres", "defenders_beaten", "tries", "tackles", "true_tackle_pct", "turnovers_won", "lineouts_won"],
    "Lock": ["carries", "metres", "defenders_beaten", "passes", "tackles", "true_tackle_pct", "turnovers_won", "lineout_actions"],
    "Loose Forward": ["carries", "metres", "defenders_beaten", "offloads", "passes", "tackles", "true_tackle_pct", "turnovers_won", "lineout_actions"],
    "Halfback": ["passes", "kicks_from_hand", "try_assist", "tries", "clean_breaks", "defenders_beaten", "tackles", "true_tackle_pct"],
    "First Five": ["passes", "kicks_from_hand", "try_assist", "carries", "metres", "defenders_beaten", "tackles", "true_tackle_pct"],
    "Midfield": ["carries", "metres", "clean_breaks", "defenders_beaten", "offloads", "try_assist", "tackles", "true_tackle_pct"],
    "Outside Back": ["carries", "metres", "clean_breaks", "defenders_beaten", "tries", "try_assist", "kicks_from_hand", "tackles"],
}

RATING_AREAS = {
    "Scoring": {"tries": 3, "try_assist": 2, "line_break_assists": 2, "clean_breaks": 2.5},
    "Carrying": {
        "metres": 2, "carries": 1.5, "defenders_beaten": 2, "av_gain": 1, "post_contact_metres": 1.5,
        "carries_crossed_gain_line": 1.5, "carry_dominant": 1.5, "av_post_contact_metres": 0.5,
        "dominant_carry_percent": 0.5,
    },
    "Distribution": {"passes": 1.5, "offloads": 1.5, "bad_pass_rate": -1, "error_rate": -1},
    "Kicking": {"goal_points": 3, "goal_pct": 1, "kicks_from_hand": 0.5, "kick_metres": 1},
    "Defence": {
        "tackles": 2.5, "true_tackle_pct": 2.5, "dominant_tackles": 1.5, "tackle_try_saver": 1.5,
        "tackle_offload_allowed": -0.5, "tackle_penalty_conceded": -0.5, "tackles_try_conceded": -0.5,
    },
    "Breakdown": {
        "turnovers_won": 3, "tackle_turnover": 1.5, "ruck_arrival_attack": 1, "ruck_arrival_defence": 1,
        "att_ruck_arrival_effectiveness": 0.5, "def_ruck_arrival_effectiveness": 0.5, "ruck_arrivals_within_1st_3": 1,
    },
    "Set Piece": {"lineout_catches": 1.5, "lineout_won_steal": 2.5, "lineouts_won": 2, "throws_lost": -2},
    "Discipline": {"penalties_conceded": -2, "turnover_rate": -2, "yellow_cards": -3, "red_cards": -5},
}

POSITION_STAT_WEIGHTS = {
    "Full Back": {
        "tackles": 0.25, "dominant_tackles": 0.25, "true_tackle_pct": 3, "tackle_try_saver": 3,
        "kick_metres": 2, "goal_points": 1, "passes": 2.5, "ruck_arrival_attack": 0.5, "ruck_arrival_defence": 0.5,
    },
    "Wing": {
        "tackles": 0.5, "dominant_tackles": 0.25, "true_tackle_pct": 3, "tackle_try_saver": 2.5,
        "tries": 4, "ruck_arrival_attack": 0.5, "ruck_arrival_defence": 0.5,
    },
    "Midfield": {"tackles": 1.5, "dominant_tackles": 1.5, "true_tackle_pct": 3},
    "First Five": {"tackles": 0.75, "dominant_tackles": 0.5, "true_tackle_pct": 3, "passes": 2, "try_assist": 3, "line_break_assists": 3},
    "Halfback": {"tackles": 0.75, "dominant_tackles": 0.5, "true_tackle_pct": 3, "passes": 2.5, "try_assist": 3, "kick_metres": 1.5},
    "Prop": {"metres": 1, "av_gain": 0.25, "post_contact_metres": 2, "carry_dominant": 2.5, "carries_crossed_gain_line": 2, "dominant_tackles": 2.5},
    "Hooker": {
        "metres": 1, "av_gain": 0.25, "post_contact_metres": 2, "carry_dominant": 2.5,
        "carries_crossed_gain_line": 2, "dominant_tackles": 2.5, "lineouts_won": 3, "throws_lost": -3,
    },
    "Lock": {
        "metres": 1, "av_gain": 0.25, "post_contact_metres": 2, "carry_dominant": 2.5,
        "carries_crossed_gain_line": 2, "dominant_tackles": 2.5, "lineout_catches": 2.5, "lineout_won_steal": 3,
    },
    "Loose Forward": {"post_contact_metres": 2, "carry_dominant": 2, "carries_crossed_gain_line": 2, "dominant_tackles": 2.5, "turnovers_won": 4},
}

POSITION_AREA_WEIGHTS = {
    "Prop": {"Scoring": 2, "Carrying": 24, "Distribution": 3, "Kicking": 0, "Defence": 35, "Breakdown": 24, "Set Piece": 0, "Discipline": 12},
    "Hooker": {"Scoring": 6, "Carrying": 18, "Distribution": 2, "Kicking": 0, "Defence": 22, "Breakdown": 16, "Set Piece": 29, "Discipline": 7},
    "Lock": {"Scoring": 2, "Carrying": 14, "Distribution": 3, "Kicking": 0, "Defence": 28, "Breakdown": 20, "Set Piece": 27, "Discipline": 6},
    "Loose Forward": {"Scoring": 8, "Carrying": 28, "Distribution": 4, "Kicking": 0, "Defence": 25, "Breakdown": 28, "Set Piece": 2, "Discipline": 5},
    "Halfback": {"Scoring": 15, "Carrying": 8, "Distribution": 40, "Kicking": 17, "Defence": 8, "Breakdown": 5, "Set Piece": 0, "Discipline": 7},
    "First Five": {"Scoring": 20, "Carrying": 9, "Distribution": 30, "Kicking": 26, "Defence": 7, "Breakdown": 1, "Set Piece": 0, "Discipline": 7},
    "Midfield": {"Scoring": 26, "Carrying": 32, "Distribution": 13, "Kicking": 1, "Defence": 18, "Breakdown": 5, "Set Piece": 0, "Discipline": 5},
    "Outside Back": {"Scoring": 32, "Carrying": 38, "Distribution": 9, "Kicking": 7, "Defence": 7, "Breakdown": 2, "Set Piece": 0, "Discipline": 5},
    "Wing": {"Scoring": 37, "Carrying": 41, "Distribution": 4, "Kicking": 1, "Defence": 9, "Breakdown": 3, "Set Piece": 0, "Discipline": 5},
    "Full Back": {"Scoring": 28, "Carrying": 33, "Distribution": 16, "Kicking": 13, "Defence": 5, "Breakdown": 1, "Set Piece": 0, "Discipline": 4},
}

RATING_PER80_SHARE = 0.6
RATING_SAMPLE_MINUTES = 150
RATING_SCALE = 15
SIGNATURE_STRENGTH = 0.5
MAX_STAT_WEIGHT = 2.0
REPLACEMENT_RATING = 35
RATING_STRENGTH_BOOST = 0.5
RATING_TEAM_CONTEXT = 0.5
RATING_RATE_STATS = {"bad_pass_rate", "error_rate", "turnover_rate"}

AREA_OF_FEATURE = {stat: area for area, stats in RATING_AREAS.items() for stat in stats}
AREA_OF_FEATURE.update({
    "lineout_actions": "Set Piece",
    "missed_tackles": "Defence",
    "bad_passes": "Distribution",
    "handling_error": "Distribution",
    "touches": "Distribution",
    "carries_not_made_gain_line": "Carrying",
    "turnovers_conceded": "Discipline",
})

MODERN_START_YEAR = 2023

POSITION_PLURALS = {
    "Prop": "Props",
    "Hooker": "Hookers",
    "Lock": "Locks",
    "Loose Forward": "Loose Forwards",
    "Halfback": "Halfbacks",
    "First Five": "First Fives",
    "Midfield": "Midfielders",
    "Outside Back": "Outside Backs",
    "Wing": "Wings",
    "Full Back": "Full Backs",
}

ARCHETYPE_FEATURES = [
    "carries", "metres", "clean_breaks", "defenders_beaten", "offloads", "passes",
    "try_assist", "tackles", "true_tackle_pct", "turnovers_won", "lineout_actions",
]

ARCHETYPES = {
    "Link & Aerial General (Read)": {
        "lineout_actions": 2, "passes": 2, "offloads": 1, "try_assist": 1, "carries": 0.3,
        "turnovers_won": -0.3, "tackles": -0.5,
    },
    "Blindside Enforcer (Kaino)": {
        "carries": 1.5, "lineout_actions": 1.2, "tackles": 1, "defenders_beaten": 0.6,
        "true_tackle_pct": 0.3, "turnovers_won": -0.7, "passes": -1, "clean_breaks": -0.3,
    },
    "Breakdown Fetcher (McCaw / Kirifi)": {
        "turnovers_won": 2.5, "tackles": 1, "true_tackle_pct": 0.4, "carries": -0.8,
        "metres": -0.6, "lineout_actions": -0.7,
    },
    "Explosive Hybrid (Ardie / Sititi)": {
        "metres": 2, "defenders_beaten": 2, "clean_breaks": 1.7, "carries": 1,
        "turnovers_won": 0.5, "lineout_actions": -0.8, "tackles": -0.7,
    },
    "Collision Workhorse (Blackadder)": {
        "tackles": 2, "true_tackle_pct": 1, "carries": 0.8, "metres": -0.5,
        "clean_breaks": -0.7, "passes": -0.7, "lineout_actions": -0.4, "turnovers_won": 0.2,
    },
}

LEGENDS = {
    "Kieran Read, 2014–2016 (#8)": (
        "Kieran Read",
        [2014, 2015, 2016],
        {
            "lineout_actions": 3.5, "passes": 3, "offloads": 2.5, "try_assist": 2, "carries": 2,
            "metres": 1.5, "tackles": 1.5, "turnovers_won": 1.5, "kicks_from_hand": 0.1,
        },
    ),
    "Jerome Kaino, 2014–2016 (#6)": (
        "Jerome Kaino",
        [2014, 2015, 2016],
        {
            "carries": 3, "metres": 2.5, "lineout_actions": 2.5, "tackles": 2.5,
            "true_tackle_pct": 2, "defenders_beaten": 2, "turnovers_won": 1.5, "offloads": 1.2,
            "kicks_from_hand": 0.1,
        },
    ),
    "Richie McCaw, 2014–2015 (#7)": (
        "Richie McCaw",
        [2014, 2015],
        {
            "turnovers_won": 4, "tackles": 3, "true_tackle_pct": 1.5, "passes": 1.5,
            "lineout_actions": 1.5, "carries": 1.2, "kicks_from_hand": 0.1,
        },
    ),
    "Ardie Savea, 2016–2019 (#7/#8)": (
        "Ardie Savea",
        [2016, 2017, 2018, 2019],
        {
            "defenders_beaten": 3.5, "carries": 3, "metres": 3, "clean_breaks": 2.5,
            "turnovers_won": 2.5, "tackles": 2, "offloads": 1.5, "kicks_from_hand": 0.1,
        },
    ),
}
