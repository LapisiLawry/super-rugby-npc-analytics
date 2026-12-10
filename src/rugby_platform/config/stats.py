"""Opta stat tiers, display labels, fluid position clusters, and chart layouts."""

from __future__ import annotations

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

WEAKNESS_RATE_STATS = [
    "behind_gainline_rate",
    "bad_pass_rate",
    "handling_error_rate",
    "turnover_conceded_rate",
    "missed_tackle_rate",
    "offload_allowed_rate",
]

ALWAYS_DERIVED = {"av_gain"}
ALL_TRACKED_STATS = TIER_1_CORE_STATS + TIER_2_MODERN_STATS + TIER_3_2026_STATS
EXTRA_RAW_STATS = ["lineout_takes", "lineouts_to_own_player"]
HOOKER_ONLY_STATS = {"lineouts_won", "throws_lost"}

RATE_OR_PCT_STATS = {
    "goal_pct", "true_tackle_pct", "av_post_contact_metres", "av_gain",
    "dominant_carry_percent", "att_ruck_arrival_effectiveness",
    "def_ruck_arrival_effectiveness",
    *WEAKNESS_RATE_STATS,
}

LOWER_IS_BETTER = {
    "missed_tackles", "turnovers_conceded", "penalties_conceded", "pen_defs",
    "pen_offs", "bad_passes", "handling_error", "yellow_cards", "red_cards",
    "throws_lost", "tackle_offload_allowed", "tackle_penalty_conceded",
    "tackles_try_conceded", "carries_not_made_gain_line",
    "missed_conversion_goals", "missed_penalty_goals",
    *WEAKNESS_RATE_STATS,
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
    "behind_gainline_rate": "Behind Gain-Line Carry %",
    "bad_pass_rate": "Bad Pass %",
    "handling_error_rate": "Handling Error % (per Touch)",
    "turnover_conceded_rate": "Turnover Conceded % (per Touch)",
    "missed_tackle_rate": "Missed Tackle %",
    "offload_allowed_rate": "Offload Allowed % (per Tackle)",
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

FLUID_CLUSTERS = {
    "Playmakers (10 + 15)": ["First Five", "Full Back"],
    "Back Three (Wing + 15)": ["Wing", "Full Back", "Outside Back"],
    "Strike Backs (11-15 + Midfield)": ["Midfield", "Wing", "Full Back", "Outside Back"],
    "Halfbacks (9)": ["Halfback"],
    "Back Five Forwards (Lock + Loose)": ["Lock", "Loose Forward"],
    "Front Row (Prop + Hooker)": ["Prop", "Hooker"],
}

DEFAULT_FLUID_CLUSTER = {
    "Full Back": "Playmakers (10 + 15)",
    "First Five": "Playmakers (10 + 15)",
    "Wing": "Back Three (Wing + 15)",
    "Outside Back": "Back Three (Wing + 15)",
    "Midfield": "Strike Backs (11-15 + Midfield)",
    "Halfback": "Halfbacks (9)",
    "Loose Forward": "Back Five Forwards (Lock + Loose)",
    "Lock": "Back Five Forwards (Lock + Loose)",
    "Prop": "Front Row (Prop + Hooker)",
    "Hooker": "Front Row (Prop + Hooker)",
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
    "Discipline & Errors": [
        "penalties_conceded", "turnovers_conceded", "handling_error",
        "behind_gainline_rate", "missed_tackle_rate", "turnover_conceded_rate", "yellow_cards",
    ],
}

RADAR_STATS = {
    "Prop": ["carries", "metres", "defenders_beaten", "passes", "tackles", "true_tackle_pct", "turnovers_won", "penalties_conceded"],
    "Hooker": ["carries", "metres", "defenders_beaten", "tries", "tackles", "true_tackle_pct", "turnovers_won", "lineouts_won"],
    "Lock": ["carries", "metres", "defenders_beaten", "passes", "tackles", "true_tackle_pct", "turnovers_won", "lineout_actions"],
    "Loose Forward": ["carries", "metres", "defenders_beaten", "offloads", "passes", "tackles", "true_tackle_pct", "turnovers_won", "lineout_actions"],
    "Halfback": ["passes", "kicks_from_hand", "try_assist", "tries", "clean_breaks", "defenders_beaten", "tackles", "true_tackle_pct"],
    "First Five": ["passes", "kicks_from_hand", "try_assist", "carries", "metres", "defenders_beaten", "tackles", "true_tackle_pct"],
    "Midfield": ["carries", "metres", "clean_breaks", "defenders_beaten", "offloads", "try_assist", "tackles", "true_tackle_pct"],
    "Wing": ["carries", "metres", "clean_breaks", "defenders_beaten", "tries", "try_assist", "kicks_from_hand", "tackles"],
    "Full Back": ["carries", "metres", "clean_breaks", "defenders_beaten", "passes", "try_assist", "kicks_from_hand", "true_tackle_pct"],
    "Outside Back": ["carries", "metres", "clean_breaks", "defenders_beaten", "tries", "try_assist", "kicks_from_hand", "tackles"],
}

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

ERA_BANDS = [("2009–2015", 2009, 2015), ("2016–2021", 2016, 2021), ("2022–2026", 2022, 2100)]
MODERN_START_YEAR = 2023
