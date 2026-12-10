"""Property and stakeholder feature tests for analytics, insights, translation, and PNG cards."""

from __future__ import annotations

import io
from pathlib import Path

from PIL import Image

from rugby_platform.analytics import (
    build_archetypes,
    build_career_table,
    build_era_adjusted_features,
    build_npc_sr_translation,
    build_otw_board,
    build_ratings,
    build_role_profiles,
    build_scout_narrative,
    filter_jersey_pool,
    find_similar,
    find_similar_careers,
    first_since_records,
    honours_and_combos,
    load_warehouse_frames,
    percentile_series,
    player_directory,
    project_npc_to_super_rugby,
    render_spotlight_card,
    render_then_vs_now_card,
    scout_summary,
    target_vector,
)
from rugby_platform.config import ARCHETYPES, HOOKER_ONLY_STATS, SIMILARITY_CORE_FEATURES


def test_ones_to_watch_xv_engine(synthetic_warehouse: dict[str, Path]) -> None:
    frames = load_warehouse_frames(synthetic_warehouse["db_path"])
    df = frames["df"]
    min_mins = 200
    feat_df = build_era_adjusted_features(df, min_mins=min_mins)
    df = df.join(build_ratings(df, min_mins=min_mins))
    role_df = build_role_profiles(df, min_mins=min_mins)
    arch = build_archetypes(df, feat_df)

    sr_latest = int(df[df["competition"] == "Super Rugby"]["year"].max())
    season_sr = df[(df["competition"] == "Super Rugby") & (df["year"] == sr_latest)]
    for jersey in range(1, 16):
        pool, _ = filter_jersey_pool(season_sr, jersey, arch=arch)
        assert not pool.empty, f"Empty pool for jersey {jersey}"

    board = build_otw_board(
        df, feat_df, role_df, arch, competition="Super Rugby", year=sr_latest, jersey=8, min_mins=min_mins, top_n=5
    )
    top_ids = {p["player_id"] for p in board["top_performers"]}
    otw_ids = {p["player_id"] for p in board["ones_to_watch"]}
    assert top_ids.isdisjoint(otw_ids)
    assert board["top_performers"]
    assert board["ones_to_watch"]
    assert all(p.get("otw_reason") for p in board["ones_to_watch"])

    sample = board["ones_to_watch"][0]
    row = df[df["row_id"] == sample["row_id"]].iloc[0]
    dossier = scout_summary(df, feat_df, role_df, row, min_mins=min_mins)
    narrative = build_scout_narrative(row, dossier, sample)
    assert len(narrative.split(".")) >= 3
    assert "\u2014" not in narrative


def test_ratings_archetypes_roles_and_similarity_properties(synthetic_warehouse: dict[str, Path]) -> None:
    frames = load_warehouse_frames(synthetic_warehouse["db_path"])
    df = frames["df"]
    min_mins = 200

    feat_df = build_era_adjusted_features(df, min_mins=min_mins)
    assert len(feat_df) == len(df)

    ratings = build_ratings(df, min_mins=min_mins)
    df = df.join(ratings)
    assert df["impact_rating"].notna().sum() > 100
    assert df["impact_rating"].dropna().between(0, 99).all()
    assert df["rating_pct"].dropna().between(0, 100).all()

    # Property: constant shift on a stat leaves era-adjusted z/percentile identical
    df_shifted = df.copy()
    df_shifted["tackles_p80"] = df_shifted["tackles_p80"] + 25.0
    feat_shifted = build_era_adjusted_features(df_shifted, min_mins=min_mins)
    diff = (feat_shifted["tackles__p80_pct"] - feat_df["tackles__p80_pct"]).abs().dropna().max()
    assert diff < 1e-9

    # Property: percentile_series is monotonic
    sample_vals = df["carries_p80"].dropna().head(30)
    pcts = percentile_series(sample_vals)
    assert pcts.loc[sample_vals.idxmax()] >= pcts.loc[sample_vals.idxmin()]

    arch = build_archetypes(df, feat_df)
    assert not arch.empty
    assert ((arch[list(ARCHETYPES)].sum(axis=1) - 100.0).abs() < 1e-4).all()

    role_df = build_role_profiles(df, min_mins=min_mins)
    assert len(role_df) == len(df)
    assert role_df["plays_like_label"].str.contains("Plays like").all()
    assert {"player_type_tag", "freak_tag"}.issubset(role_df.columns)
    assert (role_df.loc[df["minutes_played_total"] >= min_mins, "player_type_tag"].str.len() > 0).all()

    # Gold biometric consistency: height_cm_raw / weight_kg_raw / biometrics_reconciled + zero >=5cm player height jumps
    assert {"height_cm_raw", "weight_kg_raw", "biometrics_reconciled"}.issubset(df.columns)
    h_span = df.groupby("player_id")["height_cm"].agg(lambda s: s.max() - s.min() if s.notna().any() else 0.0)
    assert (h_span < 5.0).all()

    directory = player_directory(df)
    assert len(directory) == df["player_id"].nunique()

    # Property: self-match similarity == 100.0
    sample_row = df[(df["pos_group"] == "Full Back") & (df["minutes_played_total"] >= min_mins)].iloc[0]
    vec = target_vector(df, feat_df, [sample_row["row_id"]], SIMILARITY_CORE_FEATURES)
    self_matches = find_similar(
        df, feat_df, vec, sample_row["pos_group"], unit=sample_row["unit"],
        exclude_player=None, comp=sample_row["competition"], min_mins=min_mins,
        scope_mode="Exact Role", one_per_player=False, top_n=10,
    )
    self_hit = self_matches[self_matches["row_id"] == sample_row["row_id"]]
    assert not self_hit.empty
    assert self_hit.iloc[0]["Similarity %"] == 100.0

    # Fluid cluster + body-type + style_only toggle work cleanly
    fluid_matches = find_similar(
        df, feat_df, vec, sample_row["pos_group"], unit=sample_row["unit"],
        exclude_player=sample_row["player_id"], comp="Both", min_mins=min_mins,
        scope_mode="Fluid Cluster", body_weight=0.25, style_only=True, top_n=5,
    )
    assert not fluid_matches.empty
    assert "Match Strength" in fluid_matches.columns

    career, profile = build_career_table(df, feat_df, arch, scope="Both", min_mins=min_mins)
    c_matches = find_similar_careers(
        career, profile, vec, sample_row["pos_group"], exclude=sample_row["player_id"], min_career=400, top_n=5
    )
    assert not c_matches.empty


def test_stakeholder_insights_translation_and_png_cards(synthetic_warehouse: dict[str, Path]) -> None:
    frames = load_warehouse_frames(synthetic_warehouse["db_path"])
    df = frames["df"]
    min_mins = 200
    feat_df = build_era_adjusted_features(df, min_mins=min_mins)
    df = df.join(build_ratings(df, min_mins=min_mins))
    role_df = build_role_profiles(df, min_mins=min_mins)

    npc_row = df[(df["competition"] == "NPC") & (df["pos_group"] == "Full Back") & (df["minutes_played_total"] >= min_mins)].iloc[0]
    dossier = scout_summary(df, feat_df, role_df, npc_row, min_mins=min_mins)
    assert "drivers" in dossier
    # Non-hookers must never have Hooker Throws Won/Lost in strengths or honours
    assert all(s["stat"] not in HOOKER_ONLY_STATS for s in dossier["strengths"])

    honours, combos = honours_and_combos(df, npc_row, min_mins=min_mins)
    if not honours.empty:
        assert not honours["Stat"].str.contains("Hooker Throws").any()
        assert (honours["Per 80"] > 0).all()

    records = first_since_records(df, npc_row, min_mins=min_mins)
    png_spot = render_spotlight_card(npc_row, dossier, honours, records)
    img1 = Image.open(io.BytesIO(png_spot))
    assert img1.size == (1080, 1350)

    other_row = df[(df["competition"] == "Super Rugby") & (df["minutes_played_total"] >= min_mins)].iloc[0]
    png_split = render_then_vs_now_card(other_row, npc_row, "Strong", 86.5, [("Carries", 10.2, 82.0, 11.4, 95.0)])
    img2 = Image.open(io.BytesIO(png_split))
    assert img2.size == (1080, 1350)

    trans_df = build_npc_sr_translation(df, min_mins=min_mins)
    assert not trans_df.empty
    proj = project_npc_to_super_rugby(df, trans_df, npc_row, min_mins=min_mins)
    assert not proj.empty
