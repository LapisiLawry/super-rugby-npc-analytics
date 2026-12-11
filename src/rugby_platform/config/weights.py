"""Position-specific rating weights, loose-forward archetypes, and legend blueprints."""

from __future__ import annotations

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
    "Dane Coles, 2014-2016 (#2)": (
        "Dane Coles",
        [2014, 2015, 2016],
        {
            "carries": 3, "metres": 3, "clean_breaks": 2.5, "defenders_beaten": 2.5,
            "offloads": 2.5, "passes": 2, "tackles": 2, "true_tackle_pct": 1.5,
            "turnovers_won": 1.5, "lineout_actions": 1, "kicks_from_hand": 0.2,
        },
    ),
    "Brodie Retallick, 2014-2017 (#4/#5)": (
        "Brodie Retallick",
        [2014, 2015, 2016, 2017],
        {
            "lineout_actions": 3.5, "tackles": 3, "true_tackle_pct": 2, "carries": 2.5,
            "metres": 2, "offloads": 2.5, "passes": 2, "turnovers_won": 2,
            "defenders_beaten": 1.5, "kicks_from_hand": 0.1,
        },
    ),
    "Kieran Read, 2014-2016 (#8)": (
        "Kieran Read",
        [2014, 2015, 2016],
        {
            "lineout_actions": 3.5, "passes": 3, "offloads": 2.5, "try_assist": 2, "carries": 2,
            "metres": 1.5, "tackles": 1.5, "turnovers_won": 1.5, "kicks_from_hand": 0.1,
        },
    ),
    "Jerome Kaino, 2014-2016 (#6)": (
        "Jerome Kaino",
        [2014, 2015, 2016],
        {
            "carries": 3, "metres": 2.5, "lineout_actions": 2.5, "tackles": 2.5,
            "true_tackle_pct": 2, "defenders_beaten": 2, "turnovers_won": 1.5, "offloads": 1.2,
            "kicks_from_hand": 0.1,
        },
    ),
    "Richie McCaw, 2014-2015 (#7)": (
        "Richie McCaw",
        [2014, 2015],
        {
            "turnovers_won": 4, "tackles": 3, "true_tackle_pct": 1.5, "passes": 1.5,
            "lineout_actions": 1.5, "carries": 1.2, "kicks_from_hand": 0.1,
        },
    ),
    "Ardie Savea, 2016-2019 (#7/#8)": (
        "Ardie Savea",
        [2016, 2017, 2018, 2019],
        {
            "defenders_beaten": 3.5, "carries": 3, "metres": 3, "clean_breaks": 2.5,
            "turnovers_won": 2.5, "tackles": 2, "offloads": 1.5, "kicks_from_hand": 0.1,
        },
    ),
    "Aaron Smith, 2014-2017 (#9)": (
        "Aaron Smith",
        [2014, 2015, 2016, 2017],
        {
            "passes": 4, "try_assist": 3, "kicks_from_hand": 2.5, "clean_breaks": 2,
            "tries": 1.5, "defenders_beaten": 1.5, "tackles": 1.5, "true_tackle_pct": 1,
        },
    ),
    "Daniel Carter, 2010-2015 (#10)": (
        "Daniel Carter",
        [2010, 2011, 2012, 2013, 2015],
        {
            "passes": 3, "kicks_from_hand": 3.5, "try_assist": 3, "defenders_beaten": 2,
            "carries": 2, "metres": 2, "clean_breaks": 1.8, "tackles": 2, "true_tackle_pct": 1.5,
        },
    ),
    "Beauden Barrett, 2016-2018 (#10/#15)": (
        "Beauden Barrett",
        [2016, 2017, 2018],
        {
            "clean_breaks": 3.5, "defenders_beaten": 3, "metres": 3, "tries": 3,
            "try_assist": 3, "kicks_from_hand": 2.5, "passes": 2.5, "offloads": 2,
        },
    ),
    "Ma'a Nonu, 2011-2015 (#12)": (
        "Ma'a Nonu",
        [2011, 2012, 2013, 2014, 2015],
        {
            "carries": 3, "metres": 3, "defenders_beaten": 3.5, "clean_breaks": 2.5,
            "offloads": 2.5, "passes": 2, "try_assist": 1.5, "tackles": 2, "true_tackle_pct": 1.5,
        },
    ),
    "Conrad Smith, 2011-2015 (#13)": (
        "Conrad Smith",
        [2011, 2012, 2013, 2014, 2015],
        {
            "tackles": 3, "true_tackle_pct": 3, "passes": 3, "try_assist": 2.5,
            "offloads": 2, "clean_breaks": 2, "metres": 2, "turnovers_won": 1.5,
        },
    ),
    "Ben Smith, 2013-2016 (#15)": (
        "Ben Smith",
        [2013, 2014, 2015, 2016],
        {
            "metres": 3.5, "defenders_beaten": 3.5, "clean_breaks": 3, "carries": 2.5,
            "tries": 2.5, "offloads": 2, "passes": 2, "kicks_from_hand": 1.5, "true_tackle_pct": 1.5,
        },
    ),
}
