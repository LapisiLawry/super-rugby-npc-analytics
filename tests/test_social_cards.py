"""Tests for Silver Fern Almanac social cards, bundled OFL fonts, word-wrapping, and 20-name stress test."""

from __future__ import annotations

import io
from pathlib import Path

import pandas as pd
import pytest
from PIL import Image, ImageDraw, ImageFont

from rugby_platform.analytics import (
    build_era_adjusted_features,
    build_ratings,
    build_role_profiles,
    first_since_records,
    honours_and_combos,
    load_warehouse_frames,
    scout_summary,
    scouting_rows,
)
from rugby_platform.analytics.social_cards import (
    breakout_stat_jumps,
    render_breakout_card,
    render_only_one_card,
    render_spotlight_card,
    render_then_vs_now_card,
    render_top5_card,
)
from rugby_platform.analytics.social_templates import (
    CANVAS,
    FONT_DIR,
    FONT_FILES,
    OBSIDIAN,
    extract_ovr_metrics,
    fit_wrapped,
    load_font,
    wrap_text,
)
from rugby_platform.config import SIMILARITY_CORE_FEATURES

LONG_PLAYERS = [
    "Fanguna Apea Tau Junior Fifita", "Jacob Ratumaitavuki-Kneepkens", "Isaac Ratumaitavuki-Kneepkens",
    "Sinclair Dominikovich-Murray", "Nicolaas Janse van Rensburg", "Benhard Janse van Rensburg",
    "Siviwe Sonwabile Soyizwapi", "Santiago Gonzalez Iglesias", "Nick Champion de Crespigny",
    "Tyrone Elkington-MacDonald", "Johnny Faletagoa'i-Malase", "Harry McLaughlin-Phillips",
    "Kapu Broughton-Winterburn", "Rohan Janse van Rensburg", "Dayan van der Westhuizen",
    "Lucas Gonzalez Amorosino", "Hayden Thompson-Stringer", "Sorovakatini Tuifagalele",
    "Ewald van der Westhuizen", "Dennon Robinson-Bartlett",
]

LONG_TEAMS = [
    "Melbourne Rebels / Queensland Reds", "Melbourne Rebels / NSW Waratahs", "Taranaki / Counties Manukau",
    "Crusaders / Moana Pasifika", "Auckland / North Harbour", "Hurricanes / Highlanders",
    "Waikato / Bay of Plenty", "North Harbour / Waikato", "Wellington / Southland",
    "Southland / Canterbury", "Blues / Moana Pasifika", "Auckland / Canterbury",
    "Canterbury / Auckland", "North Harbour / Otago", "Taranaki / Manawatū",
    "Canterbury / Tasman", "Canterbury / Otago", "Chiefs / Crusaders",
    "Otago / Southland", "Counties Manukau",
]


@pytest.fixture(scope="module")
def card_context(synthetic_warehouse: dict[str, Path]) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, int]:
    frames = load_warehouse_frames(synthetic_warehouse["db_path"])
    df = frames["df"]
    min_mins = 200
    feat_df = build_era_adjusted_features(df, min_mins=min_mins)
    df = df.join(build_ratings(df, min_mins=min_mins))
    role_df = build_role_profiles(df, min_mins=min_mins)
    return df, feat_df, role_df, min_mins


def _assert_png_almanac(raw: bytes, expected_size: tuple[int, int]) -> Image.Image:
    img = Image.open(io.BytesIO(raw))
    assert img.size == expected_size
    assert img.getpixel((10, 10)) == OBSIDIAN
    assert img.getpixel((10, 120)) == CANVAS
    return img


def test_bundled_ofl_fonts_and_word_wrapping() -> None:
    for fname in FONT_FILES.values():
        fpath = FONT_DIR / fname
        assert fpath.exists(), f"Missing bundled font: {fpath}"
        assert ImageFont.truetype(str(fpath), size=28) is not None

    img = Image.new("RGB", (1080, 1350), CANVAS)
    draw = ImageDraw.Draw(img)
    font = load_font("serif", 42)
    lines = wrap_text(draw, "Jacob Ratumaitavuki-Kneepkens", font, 420)
    assert all(draw.textlength(line, font=font) <= 420 for line in lines)
    assert all("Kneepken" not in ln or "Kneepkens" in ln for ln in lines)

    fit_f, fit_lines, _ = fit_wrapped(draw, "Melbourne Rebels / Queensland Reds", 420, "sans_bold", 22, 14, 2)
    assert len(fit_lines) <= 2
    assert all(draw.textlength(line, font=fit_f) <= 420 for line in fit_lines)


def test_all_five_templates_portrait_and_story(card_context: tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, int]) -> None:
    df, feat_df, role_df, min_mins = card_context
    qual = df[df["minutes_played_total"] >= min_mins].copy()
    row_a, row_b = qual.iloc[0].copy(), qual.iloc[1].copy()
    row_a["sports_ovr"], row_a["all_time_pos_pct"] = 92.4, 96.5
    dossier = dict(scout_summary(df, feat_df, role_df, row_a, min_mins=min_mins), freak_tag="Statistical Freak")
    honours, combos = honours_and_combos(df, row_a, min_mins=min_mins)
    records = first_since_records(df, row_a, min_mins=min_mins) or [
        f"Only {row_a['pos_group']} in {row_a['competition']} history with 12+ carries/80 & 4.0+ defenders beaten/80."
    ]
    m = extract_ovr_metrics(row_a, dossier)
    assert m["ovr"] == 92.4 and m["all_time_pct"] == 96.5 and "gms" in m["sample"]

    ra = {r["stat"]: r for r in scouting_rows(df, row_a, "Position", min_mins)}
    rb = {r["stat"]: r for r in scouting_rows(df, row_b, "Position", min_mins)}
    shared = [(ra[s]["label"], ra[s]["value"], ra[s]["pct"], rb[s]["value"], rb[s]["pct"]) for s in SIMILARITY_CORE_FEATURES if s in ra and s in rb]
    prev_sim = row_a.copy()
    prev_sim["year"], prev_sim["impact_rating"], prev_sim["rating_per80"], prev_sim["minutes_played_total"] = int(row_a["year"]) - 1, 51.0, 53.0, 240
    jumps = breakout_stat_jumps(prev_sim, row_a)
    leaders = qual.sort_values("impact_rating", ascending=False).head(5)

    for aspect, dims in (("portrait", (1080, 1350)), ("story", (1080, 1920))):
        _assert_png_almanac(render_spotlight_card(row_a, dossier, honours, records, aspect=aspect), dims)
        _assert_png_almanac(render_breakout_card(row_a, prev_sim, dossier, jumps, aspect=aspect), dims)
        _assert_png_almanac(render_only_one_card(row_a, dossier, records, combos=combos, aspect=aspect), dims)
        _assert_png_almanac(render_then_vs_now_card(row_a, row_b, "Strong Twin", 88.2, shared, aspect=aspect), dims)
        _assert_png_almanac(
            render_top5_card(
                leaders, "2025 Super Rugby · Top 5 Performers", "Ranked by Sports OVR · Era-Adjusted Gold Archive",
                stat_label="Sports OVR", stat_col="sports_ovr", highlight_player_id=row_a["player_id"], aspect=aspect,
            ),
            dims,
        )


def test_twenty_longest_player_and_team_names_stress(card_context: tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, int]) -> None:
    df, feat_df, role_df, min_mins = card_context
    base_row = df[df["minutes_played_total"] >= min_mins].iloc[0].copy()
    dossier = dict(
        scout_summary(df, feat_df, role_df, base_row, min_mins=min_mins),
        freak_tag="Statistical Freak", player_type_tag="Ball-Carrying Back-Row",
    )
    honours = pd.DataFrame([{"Scope": "Exact Role (24)", "Stat": "Defenders Beaten", "Rank": "#1 of 24", "Per 80": 5.2}])
    records = ["First Loose Forward in Super Rugby since 2019 with 10+ carries/80 & 4.0+ defenders beaten/80."]

    stressed_rows = []
    for idx, (pname, tname) in enumerate(zip(LONG_PLAYERS, LONG_TEAMS)):
        r = base_row.copy()
        r["player_name"], r["team_name"], r["sports_ovr"], r["all_time_pos_pct"] = pname, tname, 90.0, 94.0
        stressed_rows.append(r)
        aspect = "story" if idx % 2 else "portrait"
        dims = (1080, 1920) if aspect == "story" else (1080, 1350)
        img = _assert_png_almanac(render_spotlight_card(r, dossier, honours, records, aspect=aspect), dims)
        for py in range(80, dims[1] - 60, 20):
            assert img.getpixel((1065, py)) == CANVAS

    _assert_png_almanac(
        render_then_vs_now_card(
            stressed_rows[1], stressed_rows[0], "Strong Era Twin", 89.4,
            [("Carries / 80", 11.4, 88.0, 12.1, 93.0), ("Defenders Beaten / 80", 4.1, 91.0, 4.4, 95.0)], aspect="story",
        ),
        (1080, 1920),
    )
    _assert_png_almanac(
        render_top5_card(
            pd.DataFrame(stressed_rows[:5]), "Super Rugby · Longest Name Stress Leaderboard",
            "Testing 30-char hyphenated names & dual-franchise headers", aspect="portrait",
        ),
        (1080, 1350),
    )
