"""Property and stakeholder feature tests for analytics, insights, translation, and PNG cards."""

from __future__ import annotations

import io
from pathlib import Path

import pandas as pd
from PIL import Image

from rugby_platform.analytics import (
    build_archetypes,
    build_career_table,
    build_era_adjusted_features,
    build_freaks_board,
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
    ovr_tier,
    percentile_series,
    player_directory,
    project_npc_to_super_rugby,
    render_spotlight_card,
    render_then_vs_now_card,
    scout_summary,
    target_vector,
)
from rugby_platform.analytics.role_profiles import ROLE_SHAPE_FEATURES, _classify_tags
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
    for item in board["top_performers"]:
        assert item["is_dual"] == (item["player_id"] in otw_ids)
    tier_order = {"Prodigy": 0, "Rising Star": 1, "Diamond Prospect": 2, "One To Watch": 3}
    prev_rank = -1
    diamond_count = 0
    for item in board["ones_to_watch"]:
        assert item["is_dual"] == (item["player_id"] in top_ids)
        assert item["otw_tier"] in tier_order
        assert isinstance(item["signals"], dict) and len(item["signals"]) == 5
        assert {"Per-80 Impact", "U24"}.issubset(item["signals"])
        assert "Low-Min Spark" not in item["signals"] and "U23" not in item["signals"]
        assert item["signal_count"] == sum(item["signals"].values())
        if item["minutes"] < 250:
            assert item["otw_tier"] not in {"Prodigy", "Diamond Prospect"}
        if item["otw_tier"] in {"Prodigy", "Diamond Prospect"}:
            assert item["minutes"] >= 250 and item["rating_per80"] >= 50.0 and item["signal_count"] >= 3
            assert item["age"] is None or item["age"] < 24.0
        if item["otw_tier"] == "Diamond Prospect":
            diamond_count += 1
        assert tier_order[item["otw_tier"]] >= prev_rank
        prev_rank = tier_order[item["otw_tier"]]
    assert diamond_count <= 3
    assert board["rs_cutoff"] >= 0 and board["qual_pool_n"] >= 0
    assert board["top_performers"]
    assert board["ones_to_watch"]
    assert all(p.get("otw_reason") for p in board["ones_to_watch"])
    assert 55.0 <= board["top_performers"][0]["sports_ovr"] <= 99.0
    assert 0.0 <= board["top_performers"][0]["all_time_pos_pct"] <= 100.0

    freak_board = build_freaks_board(
        df, role_df, arch, competition="Both", year="All Seasons", jersey=8, top_n=10
    )
    assert all(f["freak_tag"] == "Statistical Freak" for f in freak_board["freaks"])

    sample = board["ones_to_watch"][0]
    assert 55.0 <= sample["sports_ovr"] <= 99.0
    row = df[df["row_id"] == sample["row_id"]].iloc[0]
    dossier = scout_summary(df, feat_df, role_df, row, min_mins=min_mins)
    narrative = build_scout_narrative(row, dossier, sample)
    assert len(narrative.split(".")) >= 3
    assert "OVR " in narrative
    assert "Per-80" in narrative
    assert "Rising Star" not in narrative
    assert "\u2014" not in narrative

    freak_narrative = build_scout_narrative(row, dict(dossier, freak_tag="Statistical Freak"))
    assert "Statistical Freak" in freak_narrative
    assert "Analytical Freak" not in freak_narrative
    assert "\u2014" not in freak_narrative


def test_ratings_archetypes_roles_and_similarity_properties(synthetic_warehouse: dict[str, Path]) -> None:
    frames = load_warehouse_frames(synthetic_warehouse["db_path"])
    assert {"sports_ovr", "all_time_pos_pct"}.issubset(frames["mat_ratings"].columns)
    assert {"plays_like_label", "player_type_tag", "freak_tag"}.issubset(frames["mat_roles"].columns)
    df = frames["df"]
    min_mins = 200

    feat_df = build_era_adjusted_features(df, min_mins=min_mins)
    assert len(feat_df) == len(df)

    ratings = build_ratings(df, min_mins=min_mins)
    df = df.join(ratings)
    assert df["impact_rating"].notna().sum() > 100
    assert df["impact_rating"].dropna().between(0, 99).all()
    assert df["sports_ovr"].dropna().between(55, 99).all()
    assert df["rating_pct"].dropna().between(0, 100).all()
    assert df["all_time_pos_pct"].dropna().between(0, 100).all()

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
    non_empty_labels = role_df.loc[role_df["plays_like_label"] != "", "plays_like_label"]
    assert not non_empty_labels.empty
    assert non_empty_labels.str.contains("Plays like").all()
    assert {"player_type_tag", "freak_tag"}.issubset(role_df.columns)
    assert "Analytical Freak" not in set(role_df["freak_tag"])
    assert (role_df.loc[df["minutes_played_total"] >= min_mins, "player_type_tag"].str.len() > 0).any()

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


def test_ovr_tier_statistical_freak_and_centered_tags() -> None:
    assert ovr_tier(92.0) == ("Elite", "#1B4332")
    assert ovr_tier(86.0) == ("Excellent", "#2B4C6F")
    assert ovr_tier(80.0) == ("Standout", "#4A6B5D")
    assert ovr_tier(74.0) == ("Solid", "#161618")
    assert ovr_tier(68.0) == ("Developing", "#991B1B")

    base = {
        "pos_group": "Loose Forward", "rating_group": "Loose Forward", "minutes_played_total": 450,
        "impact_rating": 65.0, "rating_per80": 68.0,
        "area_Scoring": 60.0, "area_Carrying": 60.0, "area_Distribution": 60.0,
        "area_Defence": 60.0, "area_Breakdown": 60.0, "area_Set Piece": 60.0, "area_Discipline": 60.0,
    }
    assert _classify_tags(pd.Series(base), min_mins=300) == ("", "")

    tilted = dict(base, area_Breakdown=92.0, area_Carrying=50.0, area_Scoring=50.0)
    tag, freak = _classify_tags(pd.Series(tilted), min_mins=300)
    assert tag == "Breakdown Menace"
    assert freak == ""

    assert _classify_tags(pd.Series(dict(base, rating_per80=82.5)), min_mins=300)[1] == "Statistical Freak"
    assert _classify_tags(pd.Series(dict(base, impact_rating=86.5)), min_mins=300)[1] == "Statistical Freak"
    combo_freak = dict(base, rating_per80=76.5, area_Carrying=86.0, area_Breakdown=88.0, area_Defence=85.5)
    assert _classify_tags(pd.Series(combo_freak), min_mins=300)[1] == "Statistical Freak"
    assert _classify_tags(pd.Series(dict(base, minutes_played_total=200, rating_per80=88.0)), min_mins=300)[1] == ""

    ob = dict(base, pos_group="Outside Back", rating_group="Outside Back", area_Scoring=90.0, area_Carrying=88.0, area_Kicking=40.0, area_Distribution=45.0, area_Defence=45.0, area_Breakdown=45.0, area_Discipline=45.0)
    assert _classify_tags(pd.Series(ob), min_mins=300)[0] == "Lethal Finisher"


def test_centered_role_inference_hooker_vs_prop_and_suppression() -> None:
    rows = []
    profiles = {
        "Prop": {"carries_p80": 7.0, "metres_p80": 25.0, "tackles_p80": 14.0, "lineouts_won_p80": 0.0, "lineout_actions_p80": 0.0},
        "Hooker": {"carries_p80": 7.2, "metres_p80": 28.0, "tackles_p80": 13.5, "lineouts_won_p80": 12.0, "lineout_actions_p80": 0.2},
        "Halfback": {"passes_p80": 75.0, "kicks_from_hand_p80": 8.0, "carries_p80": 4.0, "tackles_p80": 8.0},
        "First Five": {"passes_p80": 25.0, "kicks_from_hand_p80": 12.0, "goal_points_p80": 9.0, "metres_p80": 45.0},
        "Wing": {"metres_p80": 75.0, "clean_breaks_p80": 2.0, "defenders_beaten_p80": 4.5, "tackles_p80": 5.0},
    }
    for role, vals in profiles.items():
        for i in range(4):
            r = {col: 0.0 for col in ROLE_SHAPE_FEATURES}
            r.update(vals)
            r["carries_p80"] += i * 0.2
            r.update({
                "competition": "Super Rugby", "year": 2026, "pos_group": role, "minutes_played_total": 500,
                "height_cm": 185.0, "weight_kg": 100.0, "impact_rating": 65.0, "rating_per80": 65.0,
            })
            rows.append(r)
    base_df = pd.DataFrame(rows)
    flat_hooker = {col: float(base_df[col].mean()) for col in ROLE_SHAPE_FEATURES}
    flat_hooker.update({
        "competition": "Super Rugby", "year": 2026, "pos_group": "Hooker", "minutes_played_total": 500,
        "height_cm": 185.0, "weight_kg": 100.0, "impact_rating": 65.0, "rating_per80": 65.0,
    })
    df = pd.concat([base_df, pd.DataFrame([flat_hooker])], ignore_index=True)
    out = build_role_profiles(df, min_mins=300)
    assert (out.iloc[4:8]["inferred_primary"] == "Hooker").all()
    assert (out.iloc[0:4]["inferred_primary"] == "Prop").all()
    assert out.iloc[-1]["inferred_primary_pct"] < 35.0
    assert out.iloc[-1]["plays_like_label"] == ""


def test_jersey_history_overrides_opta_and_keeps_bench_sparks(
    synthetic_warehouse: dict[str, Path], tmp_path: Path
) -> None:
    from rugby_platform.pipeline.jersey_history import load_jersey_history_csv, player_jersey_summary

    db_path = synthetic_warehouse["db_path"]
    df = load_warehouse_frames(db_path)["df"]
    sr_yr = int(df[df["competition"] == "Super Rugby"]["year"].max())
    sr = df[(df["competition"] == "Super Rugby") & (df["year"] == sr_yr)]

    flanker = sr[sr["pos_group"] == "Loose Forward"].iloc[0]
    props = sr[sr["pos_group"] == "Prop"]
    prop_starter, prop_bench = props.iloc[0], props.iloc[1]

    csv_path = tmp_path / "jerseys.csv"
    rows = [
        {"team": flanker["team_name"], "player": flanker["player_name"], "player_key": "k1", "shirt_number": 7, "games_at_position": 4, "minutes_at_position": 320},
        {"team": flanker["team_name"], "player": flanker["player_name"], "player_key": "k1", "shirt_number": 8, "games_at_position": 4, "minutes_at_position": 260},
        {"team": flanker["team_name"], "player": flanker["player_name"], "player_key": "k1", "shirt_number": 20, "games_at_position": 2, "minutes_at_position": 0},
        {"team": prop_starter["team_name"], "player": prop_starter["player_name"], "player_key": "k2", "shirt_number": 3, "games_at_position": 5, "minutes_at_position": 350},
        {"team": prop_bench["team_name"], "player": prop_bench["player_name"], "player_key": "k3", "shirt_number": 18, "games_at_position": 6, "minutes_at_position": 0},
    ]
    pd.DataFrame(rows).to_csv(csv_path, index=False)

    res = load_jersey_history_csv(csv_path, db_path, competition="Super Rugby", year=sr_yr)
    assert res["players_matched"] == 3 and res["rows_loaded"] == 5

    frames = load_warehouse_frames(db_path)
    jdf = frames["jersey_history"]
    assert not jdf.empty
    assert "#7 (4 starts, 320m) · #8 (4 starts, 260m) · Bench (2)" == player_jersey_summary(jdf, str(flanker["row_id"]))

    sr_slice = frames["df"][(frames["df"]["competition"] == "Super Rugby") & (frames["df"]["year"] == sr_yr)]
    p6, _ = filter_jersey_pool(sr_slice, 6, jersey_df=jdf)
    p7, _ = filter_jersey_pool(sr_slice, 7, jersey_df=jdf)
    p8, _ = filter_jersey_pool(sr_slice, 8, jersey_df=jdf)
    assert flanker["row_id"] not in set(p6["row_id"])
    assert flanker["row_id"] in set(p7["row_id"]) and flanker["row_id"] in set(p8["row_id"])

    p1, _ = filter_jersey_pool(sr_slice, 1, jersey_df=jdf)
    p3, _ = filter_jersey_pool(sr_slice, 3, jersey_df=jdf)
    assert prop_starter["row_id"] in set(p3["row_id"]) and prop_starter["row_id"] not in set(p1["row_id"])
    assert prop_bench["row_id"] in set(p3["row_id"]) and prop_bench["row_id"] not in set(p1["row_id"])

    from rugby_platform.pipeline.ingest import duckdb_conn
    from rugby_platform.pipeline.jersey_history import load_opta_position_ids_from_bronze

    # Seed Bronze position_id_raw for a historical season and confirm sync respects existing match_lineups
    npc_row = df[df["competition"] == "NPC"].iloc[0]
    with duckdb_conn(db_path, read_only=False) as con:
        con.execute(
            "UPDATE bronze.raw_player_seasons SET position_id_raw = '7' "
            "WHERE competition = ? AND season_year = ? AND player_id = ?",
            [npc_row["competition"], int(npc_row["year"]), npc_row["player_id"]],
        )
    sync_res = load_opta_position_ids_from_bronze(db_path)
    assert sync_res["rows_loaded"] >= 1
    jdf2 = load_warehouse_frames(db_path)["jersey_history"]
    assert set(jdf2[jdf2["year"] == sr_yr]["source"]) == {"match_lineups"}
    assert player_jersey_summary(jdf2, str(npc_row["row_id"])) == "Opta Jersey: #7"


def test_season_status_phenom_apex_sovereign_and_highest_badge_wins() -> None:
    from rugby_platform.analytics import build_season_status, display_tier

    rows = [
        # (row_id, impact, age, minutes)
        ("a", 95.0, 22.0, 600),  # Apex + U24 -> Phenom
        ("b", 94.0, 29.0, 600),  # Apex, too old -> Apex
        ("c", 93.0, None, 600),  # Apex, unknown DOB -> 23.5 default -> Phenom
        ("d", 92.0, 30.0, 600),
        ("e", 91.0, 31.0, 600),
        ("f", 90.0, 21.0, 600),  # 6th overall: not Apex, but a top Prodigy -> Sovereign
        ("g", 89.0, 20.0, 260),  # Prodigy under min_mins still ranks for Sovereign
        ("h", 99.0, 20.0, 100),  # best rating but under min_mins -> never Apex
    ]
    df = pd.DataFrame(
        [{"row_id": r, "competition": "NPC", "year": 2026, "impact_rating": i, "rating_per80": i, "age": a, "minutes_played_total": m} for r, i, a, m in rows]
        + [{"row_id": "sr", "competition": "Super Rugby", "year": 2026, "impact_rating": 99.0, "rating_per80": 99.0, "age": 21.0, "minutes_played_total": 900}]
    )
    status = build_season_status(df, "NPC", 2026, min_mins=300, prodigy_row_ids={"a", "f", "g"})
    assert status == {"a": "Phenom", "b": "Apex", "c": "Phenom", "d": "Apex", "e": "Apex", "f": "Sovereign", "g": "Sovereign"}
    assert "sr" not in status and "h" not in status  # competitions ranked separately; min-minutes guard

    assert display_tier("Prodigy", "Phenom") == "Phenom"
    assert display_tier("Prodigy", "Sovereign") == "Sovereign"
    assert display_tier("Diamond Prospect", "") == "Diamond Prospect"
    assert display_tier("", "Apex") == "Apex"
