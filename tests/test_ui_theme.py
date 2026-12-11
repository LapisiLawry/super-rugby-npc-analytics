"""Tests for Silver Fern Almanac (Template D) theme, masthead, Sports OVR cards, and Plotly helpers."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import plotly.io as pio

APP_DIR = Path(__file__).resolve().parents[1] / "app"
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

import ui.cards as cards_mod  # noqa: E402
from rugby_platform.analytics import (  # noqa: E402
    build_era_adjusted_features,
    build_ratings,
    build_role_profiles,
    build_scout_narrative,
    load_warehouse_frames,
    scout_summary,
    scouting_rows,
)
from ui.cards import (  # noqa: E402
    mirrored_html,
    ovr_tier_badge,
    rating_card,
    scouting_html,
    sports_ovr_value,
)
from ui.charts import radar_figure, venn_figure  # noqa: E402
from ui.masthead import player_masthead_html, scout_ledger_html  # noqa: E402
from ui.otw_card import otw_player_card_html  # noqa: E402
from ui.tabs.ones_to_watch import pitch_summary_html  # noqa: E402
from ui.theme import ALERT, INK, POUNAMU, SLATE_BLUE, club_colour, register_plotly_template  # noqa: E402


def test_almanac_theme_cards_and_charts(synthetic_warehouse: dict[str, Path]) -> None:
    assert club_colour("North Harbour") == "#7A1C33"
    assert club_colour("Crusaders / Canterbury") == "#B81D24"
    assert club_colour("Unknown Club") == POUNAMU

    assert cards_mod.player_masthead_html is player_masthead_html
    assert cards_mod.scout_ledger_html is scout_ledger_html

    assert ovr_tier_badge(92) == ("Elite", POUNAMU)
    assert ovr_tier_badge(86) == ("Excellent", SLATE_BLUE)
    assert ovr_tier_badge(80) == ("Standout", "#4A6B5D")
    assert ovr_tier_badge(74) == ("Solid", INK)
    assert ovr_tier_badge(68) == ("Developing", ALERT)

    register_plotly_template()
    assert pio.templates.default == "silver_fern_almanac"

    frames = load_warehouse_frames(synthetic_warehouse["db_path"])
    df = frames["df"]
    min_mins = 200
    feat_df = build_era_adjusted_features(df, min_mins=min_mins)
    ratings = build_ratings(df, min_mins=min_mins)
    df = df.join(ratings)
    role_df = build_role_profiles(df, min_mins=min_mins)

    qual = df[df["minutes_played_total"] >= min_mins]
    row_a = qual.iloc[0].copy()
    row_b = qual.iloc[1]
    dossier = scout_summary(df, feat_df, role_df, row_a, min_mins=min_mins)

    hero = player_masthead_html(row_a, dossier)
    assert club_colour(row_a["team_name"]) in hero
    assert str(row_a["player_name"]) in hero

    dossier_freak = dict(dossier, freak_tag="Statistical Freak", player_type_tag="Ball Carrier", plays_like="Plays like Lock")
    freak_hero = player_masthead_html(row_a, dossier_freak)
    assert "STATISTICAL FREAK" in freak_hero
    assert "ANALYTICAL FREAK" not in freak_hero
    assert "BALL CARRIER" in freak_hero
    assert "Plays like Lock" in freak_hero

    dossier_empty = dict(dossier, freak_tag="", player_type_tag="", plays_like="")
    clean_hero = player_masthead_html(row_a, dossier_empty)
    assert "<span class='ph-type'>" not in clean_hero
    assert "<span class='ph-role'>" not in clean_hero
    assert "<span class='ph-freak'>" not in clean_hero

    row_elite = row_a.copy()
    row_elite["sports_ovr"] = 92.0
    row_elite["all_time_pos_pct"] = 97.0
    narrative = build_scout_narrative(row_elite, dossier_freak)
    sample_sigs = {"Per-80 Impact": False, "Cross-Comp": True, "Growth": True, "U24": True, "Elite Underlying": False}
    prodigy_html = otw_player_card_html(
        df, row_elite, dossier_freak, narrative,
        {
            "otw_reason": "U24 Breakout", "otw_tier": "Prodigy", "cross_comp_note": "2026 NPC: OVR 91",
            "signals": sample_sigs, "signal_count": 3, "signal_total": 5, "rs_cutoff": 4, "qual_pool_n": 15,
        },
        jersey_split="#7 (4 starts, 320m) · #8 (4 starts, 260m)",
    )
    assert "👑 PRODIGY" in prodigy_html
    assert "PRODIGY EVIDENCE · TOP 4 OF 15 · 3/5 SIGNALS" in prodigy_html
    assert "Lineups: #7 (4 starts, 320m)" in prodigy_html
    assert "RISING STAR" not in prodigy_html and "👀" not in prodigy_html

    rising_html = otw_player_card_html(
        df, row_elite, dossier_freak, narrative,
        {
            "otw_reason": "U24 Breakout", "otw_tier": "Rising Star", "cross_comp_note": "2026 NPC: OVR 91",
            "signals": sample_sigs, "signal_count": 3, "signal_total": 5, "rs_cutoff": 4, "qual_pool_n": 15,
        },
    )
    assert "<span class='oc-rising'>⭐</span>" in rising_html
    assert "TOP 4 OF 15 QUALIFIED · 3/5 SIGNALS" in rising_html
    assert "RISING STAR" not in rising_html and "👀" not in rising_html
    assert "✓ Growth" in rising_html
    assert "Cross-Comp Proof" in rising_html
    assert "Scout Verdict" in rising_html

    diamond_html = otw_player_card_html(
        df, row_elite, dossier_freak, narrative,
        {
            "otw_reason": "High-Growth Riser", "otw_tier": "Diamond Prospect",
            "signals": sample_sigs, "signal_count": 3, "signal_total": 5,
        },
    )
    assert "💎 DIAMOND PROSPECT" in diamond_html
    assert "PROSPECT EVIDENCE · 3/5 SIGNALS" in diamond_html
    assert "RISING STAR" not in diamond_html and "👀" not in diamond_html

    otw_html = otw_player_card_html(
        df, row_elite, dossier_freak, narrative,
        {
            "otw_reason": "Low-Min Spark", "otw_tier": "One To Watch",
            "signals": sample_sigs, "signal_count": 3, "signal_total": 5, "under_250_guard": True,
        },
    )
    assert "<span class='oc-otw-green'>ONE TO WATCH</span>" in otw_html
    assert "Under 250m floor: held in One To Watch until sample grows." in otw_html
    assert "👀" not in otw_html

    summary_html = pitch_summary_html(
        {"label": "Number 8"},
        [{"player_id": "1", "freak_tag": "Statistical Freak"}],
        [
            {"player_id": "1", "otw_tier": "Prodigy", "freak_tag": "Statistical Freak"},
            {"player_id": "2", "otw_tier": "Rising Star", "freak_tag": ""},
            {"player_id": "3", "otw_tier": "Diamond Prospect", "freak_tag": ""},
        ],
    )
    assert "👑 PRODIGY" in summary_html
    assert "⭐ TOP 25%" in summary_html
    assert "💎 DIAMOND" in summary_html
    assert "OTW" in summary_html
    assert "RISING STAR" not in summary_html and "👀" not in summary_html
    assert "STATISTICAL FREAK" in rising_html
    assert "U24 BREAKOUT" in rising_html
    assert "Sports OVR" in rising_html
    assert "Elite" in rising_html
    assert POUNAMU in rising_html
    assert f"97th %ile of all {row_elite['competition']} seasons" in rising_html
    assert "50-CENTERED IMPACT INDEX" in rising_html

    otw_clean = otw_player_card_html(df, row_elite, dossier_empty, narrative, None)
    assert "<span class='oc-type'>" not in otw_clean
    assert "<span class='oc-role'>" not in otw_clean
    assert "<div class='oc-pills'>" not in otw_clean

    ledger = scout_ledger_html(dossier)
    assert "Standout Strengths" in ledger
    assert "Rate-Based Watch-Outs" in ledger

    rc_elite = rating_card(df, row_elite)
    assert "Sports OVR" in rc_elite
    assert "Elite" in rc_elite
    assert POUNAMU in rc_elite
    assert f"97th %ile of all {row_elite['competition']} seasons" in rc_elite
    assert "50-Centered Impact Index" in rc_elite
    assert "Per 80" in rc_elite
    assert "Season Total" in rc_elite

    row_fallback = row_a.drop(labels=["sports_ovr", "all_time_pos_pct"], errors="ignore")
    expected_ovr = np.clip(74.0 + 8.0 * (float(row_fallback["impact_rating"]) - 50.0) / 15.0, 55.0, 99.0)
    assert abs(sports_ovr_value(row_fallback) - expected_ovr) < 1e-9
    rc_fallback = rating_card(df, row_fallback)
    assert f">{expected_ovr:.0f}</div>" in rc_fallback

    srows_a = scouting_rows(df, row_a, "Position", min_mins)
    srows_b = scouting_rows(df, row_b, "Position", min_mins)
    assert "class='sr'" in scouting_html(srows_a)

    mhtml, _, _ = mirrored_html(
        row_a["player_name"], row_b["player_name"], srows_a, srows_b, ["Attacking"]
    )
    assert "class='mr'" in mhtml

    rfig = radar_figure([("A", [50, 75, 90])], ["Carries", "Metres", "Passes"])
    assert rfig.layout.paper_bgcolor == "rgba(0,0,0,0)"
    assert rfig.layout.polar.bgcolor == "rgba(0,0,0,0)"

    vfig = venn_figure(["A", "B", "C"], {(0,): ["One"]})
    assert vfig.layout.paper_bgcolor == "rgba(0,0,0,0)"


def test_status_badges_single_highest_pill_and_freak_glyph() -> None:
    from ui.status_badges import FREAK_GLYPH, STATUS_LEGEND, freak_pill_html, status_pill_html, tier_glyph

    assert status_pill_html("Phenom") == "<span class='oc-phenom'>✦ PHENOM</span>"
    assert "▲ APEX" in status_pill_html("Apex") and "⚜️ SOVEREIGN" in status_pill_html("Sovereign")
    assert status_pill_html("") == ""
    assert FREAK_GLYPH == "★" and "★ STATISTICAL FREAK" in freak_pill_html()
    assert tier_glyph("Apex") == "▲" and tier_glyph("Phenom") == "✦"
    for glyph in ("✦", "▲", "⚜️", "👑", "💎", "★"):
        assert glyph in STATUS_LEGEND


def test_legends_all_positions_and_masthead_jersey_summary(synthetic_warehouse: dict[str, Path]) -> None:
    from rugby_platform.config import LEGENDS, SIMILARITY_CORE_FEATURES

    assert len(LEGENDS) == 12
    core_set = set(SIMILARITY_CORE_FEATURES)
    for label, (name, years, weights) in LEGENDS.items():
        assert isinstance(name, str) and len(years) >= 2, label
        assert set(weights).issubset(core_set), f"{label} has non-core keys: {set(weights) - core_set}"

    frames = load_warehouse_frames(synthetic_warehouse["db_path"])
    df = frames["df"]
    feat_df = build_era_adjusted_features(df, min_mins=200)
    df = df.join(build_ratings(df, min_mins=200))
    role_df = build_role_profiles(df, min_mins=200)
    row = df.iloc[0]
    dossier = scout_summary(df, feat_df, role_df, row, min_mins=200)
    hero = player_masthead_html(row, dossier, jersey_summary="#7 (4 starts, 320m)")
    assert "Lineups: #7 (4 starts, 320m)" in hero
