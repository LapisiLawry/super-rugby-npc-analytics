"""Tests for era-adjusted features, composite impact ratings, archetypes, and similarity."""

from __future__ import annotations

from pathlib import Path

from rugby_platform.analytics import (
    build_archetypes,
    build_career_table,
    build_era_adjusted_features,
    build_ratings,
    find_similar,
    find_similar_careers,
    load_warehouse_frames,
    player_directory,
    target_vector,
)
from rugby_platform.config import ARCHETYPES, SIMILARITY_CORE_FEATURES


def test_ratings_archetypes_and_similarity(synthetic_warehouse: dict[str, Path]) -> None:
    frames = load_warehouse_frames(synthetic_warehouse["db_path"])
    df = frames["df"]
    min_mins = 200

    feat_df = build_era_adjusted_features(df, min_mins=min_mins)
    assert len(feat_df) == len(df)

    ratings = build_ratings(df, min_mins=min_mins)
    df = df.join(ratings)
    assert df["impact_rating"].notna().sum() > 100
    assert df["impact_rating"].dropna().between(0, 99).all()

    arch = build_archetypes(df, feat_df)
    assert not arch.empty
    role_sum = arch[list(ARCHETYPES)].sum(axis=1)
    assert ((role_sum - 100.0).abs() < 1e-4).all()

    directory = player_directory(df)
    assert len(directory) == df["player_id"].nunique()

    sample_row = df[(df["pos_group"] == "Loose Forward") & (df["minutes_played_total"] >= min_mins)].iloc[0]
    vec = target_vector(df, feat_df, [sample_row["row_id"]], SIMILARITY_CORE_FEATURES)
    matches = find_similar(
        df, feat_df, vec, sample_row["pos_group"], exclude_player=sample_row["player_id"], min_mins=min_mins, top_n=5
    )
    assert not matches.empty
    assert matches["Similarity %"].between(0, 100).all()

    career, profile = build_career_table(df, feat_df, arch, scope="Both", min_mins=min_mins)
    assert not career.empty
    c_matches = find_similar_careers(
        career, profile, vec, sample_row["pos_group"], exclude=sample_row["player_id"], min_career=400, top_n=5
    )
    assert not c_matches.empty
