"""Synthetic player roster, team metadata, and positional stat templates."""

from __future__ import annotations

import numpy as np

FIRST_NAMES = [
    "Liam", "Sam", "Josh", "Caleb", "Ethan", "Mason", "Noah", "Toby", "Brodie", "Luke",
    "Archie", "Finn", "Jack", "Ollie", "Callum", "Rory", "Kieran", "Mitch", "Fraser", "Blake",
    "Tane", "Wiremu", "Nikau", "Kauri", "Rawiri", "Tevita", "Sione", "Malakai", "Pita", "Niko",
]

LAST_NAMES = [
    "Henderson", "McAllister", "Tui", "Walker", "Reid", "Cameron", "Bennett", "Paterson",
    "Rutherford", "Moana", "Fifita", "Koroibete", "Taukeiaho", "Thomson", "Sinclair",
    "McKenzie", "Barclay", "Fraser", "Fletcher", "Tuivasa", "Havili", "Matai", "Clarke",
    "Lomu", "Carter", "Read", "McCaw", "Savea", "Kaino", "Aiono",
]

SR_TEAMS = [
    ("93", "Blues"),
    ("94", "Crusaders"),
    ("95", "Chiefs"),
    ("96", "Hurricanes"),
    ("97", "Highlanders"),
    ("98", "Brumbies"),   # Deliberate legacy alias -> ACT Brumbies
    ("99", "Reds"),       # Deliberate legacy alias -> Queensland Reds
    ("100", "Force"),     # Deliberate legacy alias -> Western Force
]

NPC_TEAMS = [
    ("4350", "Auckland"),
    ("4351", "Canterbury"),
    ("4352", "Wellington"),
    ("4353", "Waikato"),
    ("4354", "Bay Of Plenty"),  # Deliberate casing drift -> Bay of Plenty
    ("4355", "Manawatu"),       # Deliberate macron drift -> Manawatū
    ("4356", "Tasman"),
    ("4357", "Otago"),
]

# (regular_position, unit, weight_kg, height_cm, carry_rate, tackle_rate, pass_rate, kick_rate)
POS_TEMPLATES = [
    ("Prop", "Forwards", 122, 186, 5.5, 9.0, 2.0, 0.0),
    ("Hooker", "Forwards", 108, 182, 6.0, 10.5, 3.5, 0.1),
    ("Lock", "Forwards", 116, 199, 6.5, 11.5, 3.5, 0.1),
    ("Flanker", "Forwards", 106, 191, 9.0, 13.5, 5.0, 0.2),
    ("Number 8", "Forwards", 112, 193, 11.0, 11.0, 5.5, 0.2),
    ("Scrum Half", "Backs", 85, 177, 4.0, 6.5, 58.0, 7.0),
    ("Outside Half", "Backs", 90, 183, 6.5, 6.0, 22.0, 10.0),
    ("Centre", "Backs", 99, 187, 9.5, 9.5, 9.0, 1.5),
    ("Left Wing", "Backs", 96, 186, 9.0, 5.0, 4.0, 1.5),
    ("Full Back", "Backs", 93, 188, 10.0, 4.5, 9.5, 5.5),
]

SQUAD_SLOTS = [0, 0, 1, 2, 2, 3, 3, 4, 5, 6, 7, 7, 8, 8, 9, 3]


def build_synthetic_roster(rng: np.random.Generator) -> list[dict]:
    """Create 128 squad players + 5 legend blueprints shared across Super Rugby & NPC."""
    roster: list[dict] = []
    pid_counter = 10000
    used_names: set[str] = set()

    for team_idx in range(8):
        for slot_idx, pos_idx in enumerate(SQUAD_SLOTS):
            pos, _, w, h, _, _, _, _ = POS_TEMPLATES[pos_idx]
            while True:
                fn = FIRST_NAMES[int(rng.integers(0, len(FIRST_NAMES)))]
                ln = LAST_NAMES[int(rng.integers(0, len(LAST_NAMES)))]
                full = f"{fn} {ln}"
                if full not in used_names:
                    used_names.add(full)
                    break
            dob_year = int(rng.integers(1988, 2005))
            dob_m = int(rng.integers(1, 13))
            dob_d = int(rng.integers(1, 28))
            roster.append({
                "player_id": str(pid_counter),
                "alt_id": str(pid_counter + 50000),
                "first": fn,
                "last": ln,
                "name": full,
                "dob": f"{dob_year:04d}-{dob_m:02d}-{dob_d:02d}",
                "height": h + int(rng.integers(-3, 4)),
                "weight": w + int(rng.integers(-4, 5)),
                "pos_idx": pos_idx,
                "pos": pos,
                "sr_team_idx": team_idx,
                "npc_team_idx": (team_idx + slot_idx) % 8,
                "skill": float(np.clip(rng.normal(1.0, 0.22), 0.55, 1.65)),
            })
            pid_counter += 1

    legend_defs = [
        ("Richie McCaw", "1980-12-31", 187, 107, 3, 1, 1, 1.45),
        ("Kieran Read", "1985-10-26", 193, 111, 4, 1, 1, 1.42),
        ("Jerome Kaino", "1983-04-06", 196, 110, 3, 0, 0, 1.38),
        ("Ardie Savea", "1993-10-14", 190, 103, 4, 3, 2, 1.50),
        ("Peter Lakai", "2003-03-04", 188, 108, 4, 3, 2, 1.30),
    ]
    for idx, (full, dob, h, w, pos_idx, sr_t, npc_t, skill) in enumerate(legend_defs):
        fn, ln = full.split(" ", 1)
        roster.append({
            "player_id": str(90001 + idx),
            "alt_id": str(95001 + idx),
            "first": fn,
            "last": ln,
            "name": full,
            "dob": dob,
            "height": h,
            "weight": w,
            "pos_idx": pos_idx,
            "pos": POS_TEMPLATES[pos_idx][0],
            "sr_team_idx": sr_t,
            "npc_team_idx": npc_t,
            "skill": skill,
        })
    return roster
