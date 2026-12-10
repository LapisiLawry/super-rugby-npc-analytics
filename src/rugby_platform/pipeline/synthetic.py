"""Deterministic synthetic Opta JSONP feed generator for public CI & demo mode."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from rugby_platform.config import TIER_1_CORE_STATS, TIER_2_MODERN_STATS, TIER_3_2026_STATS
from rugby_platform.pipeline.synthetic_roster import (
    NPC_TEAMS,
    POS_TEMPLATES,
    SR_TEAMS,
    build_synthetic_roster,
)


def _generate_player_stats(
    rng: np.random.Generator,
    player: dict,
    team_id: str,
    comp_id: str,
    actual_year: int,
    include_tier2: bool,
    include_tier3: bool,
    has_turnovers: bool,
    modern_lineout_takes: bool,
) -> dict[str, str]:
    pos, _, _, _, c_rate, t_rate, p_rate, k_rate = POS_TEMPLATES[player["pos_idx"]]
    skill = player["skill"]
    games = int(rng.integers(5, 15))
    mins = int(np.clip(games * rng.uniform(42, 78), 180, games * 80))
    eighties = mins / 80.0

    carries = max(1, int(round(c_rate * eighties * skill * rng.uniform(0.75, 1.25))))
    metres = max(1, int(round(carries * rng.uniform(2.0, 7.5) * (1.3 if player["pos_idx"] >= 6 else 0.7))))
    tackles = max(1, int(round(t_rate * eighties * skill * rng.uniform(0.75, 1.25))))
    missed_tackles = max(0, int(round(tackles * rng.uniform(0.08, 0.28) / skill)))
    total_tackles = tackles + missed_tackles
    passes = max(0, int(round(p_rate * eighties * rng.uniform(0.75, 1.25))))
    bad_passes = int(round(passes * rng.uniform(0.02, 0.08)))
    offloads = int(round(carries * rng.uniform(0.04, 0.18) * skill))
    clean_breaks = int(round(carries * rng.uniform(0.03, 0.16) * skill))
    defenders_beaten = int(round(carries * rng.uniform(0.08, 0.35) * skill))
    tries = int(rng.poisson(max(0.2, clean_breaks * 0.28)))
    try_assist = int(rng.poisson(max(0.15, clean_breaks * 0.25)))
    kicks = int(round(k_rate * eighties * rng.uniform(0.7, 1.3)))
    kick_metres = kicks * int(rng.uniform(24, 34))

    conv = int(rng.integers(8, 28)) if pos == "Outside Half" else 0
    missed_conv = int(rng.integers(2, 9)) if pos == "Outside Half" else 0
    pen_goals = int(rng.integers(3, 14)) if pos == "Outside Half" else 0
    missed_pen_goals = int(rng.integers(0, 5)) if pos == "Outside Half" else 0
    points = tries * 5 + conv * 2 + pen_goals * 3

    pen_defs = int(rng.poisson(max(0.5, 2.2 * eighties / 6)))
    pen_offs = int(rng.poisson(max(0.3, 1.2 * eighties / 6)))
    pens_conceded = pen_defs + pen_offs
    turnovers_conceded = int(rng.poisson(max(1.0, (carries + passes) * 0.06)))
    handling_error = int(rng.poisson(max(0.5, turnovers_conceded * 0.5)))

    stats: dict[str, str] = {
        "player_id": player["player_id"],
        "player_team_id": team_id,
        "total_games": str(games),
        "minutes_played_total": str(mins),
        "carries": str(carries),
        "metres": str(metres),
        "clean_breaks": str(clean_breaks),
        "defenders_beaten": str(defenders_beaten),
        "passes": str(passes),
        "bad_passes": str(bad_passes),
        "try_assist": str(try_assist),
        "tries": str(tries),
        "points": str(points),
        "tackles": str(tackles),
        "missed_tackles": str(missed_tackles),
        "total_tackles": str(total_tackles),
        "tackles_success": f"{tackles / max(total_tackles, 1):.2f}",
        "turnovers_conceded": str(turnovers_conceded),
        "kicks_from_hand": str(kicks),
        "conversion_goals": str(conv),
        "penalty_goals": str(pen_goals),
        "missed_conversion_goals": str(missed_conv),
        "missed_penalty_goals": str(missed_pen_goals),
        "pen_defs": str(pen_defs),
        "pen_offs": str(pen_offs),
        "penalties_conceded": str(pens_conceded),
        "yellow_cards": str(1 if rng.random() < 0.08 else 0),
        "red_cards": str(1 if rng.random() < 0.01 else 0),
        "av_gain": f"{metres / max(carries, 1):.2f}",
    }

    if comp_id == "205" and actual_year <= 2010:
        stats["offload"] = str(offloads)
    else:
        stats["offloads"] = str(offloads)

    if has_turnovers:
        stats["turnovers_won"] = str(int(rng.poisson(max(0.5, tackles * 0.05 * skill))))
        stats["lineouts_won"] = str(int(round(eighties * 8))) if pos == "Hooker" else "0"
        stats["throws_lost"] = str(int(round(eighties * 1.5))) if pos == "Hooker" else "0"

    catches = int(round(eighties * 3.5 * skill)) if pos in ("Lock", "Flanker", "Number 8") else 0
    steals = int(rng.poisson(max(0.1, catches * 0.12))) if catches > 0 else 0
    stats["lineout_won_steal"] = str(steals)
    if modern_lineout_takes:
        stats["lineout_takes"] = str(catches)
        if pos == "Hooker":
            stats["lineouts_to_own_player"] = stats.get("lineouts_won", "0")
    else:
        stats["lineouts_to_own_player"] = str(catches)

    if include_tier2:
        pcm = int(round(metres * rng.uniform(0.45, 0.72)))
        gain_carries = int(round(carries * rng.uniform(0.5, 0.75)))
        dom_carries = int(round(carries * rng.uniform(0.18, 0.42)))
        dom_tackles = int(round(tackles * rng.uniform(0.05, 0.16)))
        ruck_att = int(round(eighties * (14 if player["pos_idx"] <= 4 else 5)))
        ruck_def = int(round(eighties * (4 if player["pos_idx"] <= 4 else 1.5)))
        att_eff = 1.15 if rng.random() < 0.008 else float(np.clip(rng.normal(0.86, 0.05), 0.65, 1.0))
        stats.update({
            "post_contact_metres": str(pcm),
            "av_post_contact_metres": f"{pcm / max(carries, 1):.2f}",
            "carries_crossed_gain_line": str(gain_carries),
            "carries_not_made_gain_line": str(max(0, carries - gain_carries - 2)),
            "carry_dominant": str(dom_carries),
            "dominant_carry_percent": f"{dom_carries / max(carries, 1):.2f}",
            "dominant_tackles": str(dom_tackles),
            "tackle_turnover": str(int(rng.poisson(max(0.2, dom_tackles * 0.25)))),
            "tackle_try_saver": str(1 if rng.random() < 0.2 else 0),
            "tackle_offload_allowed": str(int(round(tackles * 0.07))),
            "tackle_penalty_conceded": str(int(rng.poisson(0.6))),
            "ruck_arrival": str(ruck_att + ruck_def),
            "ruck_arrival_attack": str(ruck_att),
            "ruck_arrival_defence": str(ruck_def),
            "att_ruck_arrival_effectiveness": f"{att_eff:.2f}",
            "def_ruck_arrival_effectiveness": f"{np.clip(rng.normal(0.12, 0.05), 0.0, 0.4):.2f}",
            "line_break_assists": str(int(rng.poisson(max(0.3, passes * 0.025)))),
            "touches": str(carries + passes + kicks),
            "handling_error": str(handling_error),
            "kick_metres": str(kick_metres),
            "carries_one_out_drive": str(int(carries * 0.35)),
            "carries_one_out_drive_metres": str(int(metres * 0.2)),
            "carries_pick_and_go": str(int(carries * 0.12)),
            "carries_pick_and_go_metres": str(int(metres * 0.08)),
            "carries_kick_return": str(int(carries * 0.15)),
            "carries_kick_return_metres": str(int(metres * 0.15)),
            "carries_support_metres": str(int(metres * 0.15)),
        })

    if include_tier3:
        stats.update({
            "ruck_arrivals_within_1st_3": str(int(round(int(stats["ruck_arrival"]) * 0.85))),
            "tackle_height_legs": str(int(round(total_tackles * 0.25))),
            "tackle_height_lower_torso": str(int(round(total_tackles * 0.30))),
            "tackle_height_upper_torso": str(int(round(total_tackles * 0.40))),
            "tackle_height_no_contact": str(int(round(total_tackles * 0.05))),
            "tackle_height_upper_torso_percentage": f"{rng.uniform(1.05, 2.10):.2f}",
            "tackle_height_legs_percentage": f"{rng.uniform(0.55, 1.35):.2f}",
            "tackles_try_conceded": str(int(rng.poisson(0.9))),
        })

    return stats


def _make_payload(rng: np.random.Generator, roster: list[dict], comp_id: str, file_year: int, actual_year: int) -> str:
    is_sr = comp_id == "205"
    comp_name = "Super Rugby Pacific" if is_sr else "Bunnings Warehouse NPC"
    short_name = "SUP" if is_sr else "NPC"
    teams_meta = SR_TEAMS if is_sr else NPC_TEAMS
    include_tier2 = actual_year >= 2023
    include_tier3 = actual_year >= 2026
    has_turnovers = (is_sr and actual_year >= 2014) or ((not is_sr) and actual_year >= 2016)
    modern_lineout_takes = actual_year >= 2023

    cat_keys = list(TIER_1_CORE_STATS) + (list(TIER_2_MODERN_STATS) if include_tier2 else []) + (list(TIER_3_2026_STATS) if include_tier3 else [])
    pstat_cats = {k: "1" for k in cat_keys}
    tstat_cats = {
        k: "1"
        for k in (
            "carries", "metres", "tackles", "missed_tackles", "rucks_won", "rucks_lost",
            "lineouts_won", "lineouts_Lost", "scrums_won", "scrums_lost", "tries", "points",
        )
    }

    teams_out = []
    for team_idx, (team_id, team_name) in enumerate(teams_meta):
        team_players = [p for p in roster if (p["sr_team_idx"] if is_sr else p["npc_team_idx"]) == team_idx]
        if actual_year in (2025, 2026) and team_idx == 1 and len(roster) > 2:
            team_players.append(roster[0])

        players_out = []
        totals = dict(carries=0, metres=0, tackles=0, missed=0, tries=0, points=0)
        for idx, p in enumerate(team_players):
            pstats = _generate_player_stats(
                rng, p, team_id, comp_id, actual_year, include_tier2, include_tier3, has_turnovers, modern_lineout_takes
            )
            totals["carries"] += int(pstats["carries"])
            totals["metres"] += int(pstats["metres"])
            totals["tackles"] += int(pstats["tackles"])
            totals["missed"] += int(pstats["missed_tackles"])
            totals["tries"] += int(pstats["tries"])
            totals["points"] += int(pstats["points"])

            use_alt_id = actual_year <= 2015 and idx % 4 == 0
            pid = p["alt_id"] if use_alt_id else p["player_id"]
            pstats["player_id"] = pid
            known_name = f"{p['first'][:3]}. {p['last']}" if (use_alt_id and len(p["first"]) > 4) else p["name"]
            weight = "-1" if (idx == 0 and actual_year >= 2023) else str(p["weight"])
            dob = "" if (idx == 3 and actual_year <= 2016) else p["dob"]

            players_out.append({
                "@attributes": {
                    "dob": dob,
                    "height": str(p["height"]),
                    "player_first_name": p["first"],
                    "player_id": pid,
                    "player_known_name": known_name,
                    "player_last_name": p["last"],
                    "position_id": "",
                    "position_name": p["pos"],
                    "regular_position": p["pos"],
                    "weight": weight,
                },
                "playerstats": {"@value": "", "@attributes": pstats},
            })

        teams_out.append({
            "@attributes": {"team_id": team_id, "team_name": team_name},
            "teamstats": {
                "@value": "",
                "@attributes": {
                    "total_games": "14",
                    "carries": str(totals["carries"]),
                    "metres": str(totals["metres"]),
                    "tackles": str(totals["tackles"]),
                    "missed_tackles": str(totals["missed"]),
                    "rucks_won": str(int(totals["carries"] * 0.85)),
                    "rucks_lost": str(int(totals["carries"] * 0.05)),
                    "lineouts_won": "135",
                    "lineouts_Lost": "22",
                    "scrums_won": "78",
                    "scrums_lost": "6",
                    "tries": str(totals["tries"]),
                    "points": str(totals["points"]),
                },
            },
            "players": {"player": players_out},
        })

    payload = {
        "seasonstats": {
            "categories": {
                "playerstats": {"@value": "", "@attributes": pstat_cats},
                "teamstats": {"@value": "", "@attributes": tstat_cats},
            },
            "competition": {
                "@value": "",
                "@attributes": {"id": comp_id, "long_name": comp_name, "name": comp_name, "season_id": str(file_year), "short_name": short_name},
            },
            "teams": {"team": teams_out},
        }
    }
    return f"ru4_{comp_id}_{file_year}({json.dumps(payload, separators=(',', ':'))})"


def generate_synthetic_dataset(out_dir: Path, seed: int = 42) -> list[Path]:
    """Generate deterministic synthetic Opta JSONP files in `out_dir`."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(seed)
    roster = build_synthetic_roster(rng)
    written: list[Path] = []

    for comp_id, fy in [("205", 2005), ("205", 2021), ("208", 2012)]:
        stub = {"seasonstats": {"competition": {"@attributes": {"id": comp_id, "season_id": str(fy)}}, "teams": {}}}
        p = out_dir / f"opta_{comp_id}_{fy}.txt"
        p.write_text(f"ru4_{comp_id}_{fy}({json.dumps(stub)})", encoding="utf-8")
        written.append(p)

    seasons = [
        ("205", 2007, 2007), ("205", 2014, 2014), ("205", 2015, 2015), ("205", 2016, 2016),
        ("205", 2018, 2018), ("205", 2023, 2023), ("205", 2025, 2025), ("205", 2026, 2026),
        ("208", 2017, 2016), ("208", 2024, 2023), ("208", 2026, 2025), ("208", 2027, 2026),
    ]
    for comp_id, file_year, actual_year in seasons:
        p = out_dir / f"opta_{comp_id}_{file_year}.txt"
        p.write_text(_make_payload(rng, roster, comp_id, file_year, actual_year), encoding="utf-8")
        written.append(p)

    return written
