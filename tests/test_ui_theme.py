"""Tests for Silver Fern Almanac (Template D) theme, cards, and transparent Plotly helpers."""

from __future__ import annotations

import sys
from pathlib import Path

import plotly.io as pio

APP_DIR = Path(__file__).resolve().parents[1] / "app"
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

from rugby_platform.analytics import (  # noqa: E402
    build_era_adjusted_features,
    build_ratings,
    build_role_profiles,
    build_scout_narrative,
    load_warehouse_frames,
    scout_summary,
    scouting_rows,
)
from ui.cards import mirrored_html, player_masthead_html, rating_card, scout_ledger_html, scouting_html  # noqa: E402
from ui.charts import radar_figure, venn_figure  # noqa: E402
from ui.otw_card import otw_player_card_html  # noqa: E402
from ui.theme import POUNAMU, club_colour, register_plotly_template  # noqa: E402


def test_almanac_theme_cards_and_charts(synthetic_warehouse: dict[str, Path]) -> None:
    assert club_colour("North Harbour") == "#7A1C33"
    assert club_colour("Crusaders / Canterbury") == "#B81D24"
    assert club_colour("Unknown Club") == POUNAMU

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
    row_a = qual.iloc[0]
    row_b = qual.iloc[1]
    dossier = scout_summary(df, feat_df, role_df, row_a, min_mins=min_mins)

    hero = player_masthead_html(row_a, dossier)
    assert club_colour(row_a["team_name"]) in hero
    assert str(row_a["player_name"]) in hero
    assert str(dossier["player_type_tag"]).upper() in hero

    dossier_freak = dict(dossier, freak_tag="Analytical Freak")
    assert "ANALYTICAL FREAK" in player_masthead_html(row_a, dossier_freak)

    narrative = build_scout_narrative(row_a, dossier)
    otw_html = otw_player_card_html(df, row_a, dossier, narrative, {"otw_reason": "U23 Breakout"})
    assert "Scout Verdict" in otw_html
    assert "OTW · U23 BREAKOUT" in otw_html

    ledger = scout_ledger_html(dossier)
    assert "Standout Strengths" in ledger
    assert "Rate-Based Watch-Outs" in ledger

    rc = rating_card(df, row_a)
    assert "Impact Rating" in rc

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
