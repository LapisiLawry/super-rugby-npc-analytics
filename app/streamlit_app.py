"""The Silver Fern Almanac: Super Rugby & NPC Analytics Engineering App."""

from __future__ import annotations

import os
from pathlib import Path

import streamlit as st

from rugby_platform.analytics import (
    build_archetypes,
    build_era_adjusted_features,
    build_npc_sr_translation,
    build_ratings,
    build_role_profiles,
    load_warehouse_frames,
    player_directory,
)
from rugby_platform.cli import build_all
from rugby_platform.config import get_db_path, get_parquet_dir, get_raw_dir, get_synthetic_dir
from rugby_platform.pipeline.storage import get_storage_backend
from rugby_platform.pipeline.synthetic import generate_synthetic_dataset
from ui.tabs import (
    player_picker,
    tab_career,
    tab_data_quality,
    tab_freaks_xv,
    tab_graph,
    tab_legends,
    tab_ones_to_watch,
    tab_player,
    tab_rankings,
    tab_similarity,
    tab_social_studio,
    tab_team_hub,
)
from ui.theme import almanac_masthead_html, inject_almanac_css, register_plotly_template


def _apply_streamlit_secrets() -> None:
    try:
        for key in (
            "RUGBY_STORAGE_BACKEND", "RUGBY_BUCKET", "RUGBY_S3_ENDPOINT_URL",
            "RUGBY_S3_PREFIX", "AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "AWS_DEFAULT_REGION",
        ):
            if key in st.secrets and not os.getenv(key):
                os.environ[key] = str(st.secrets[key])
    except Exception:
        pass


def _ensure_warehouse() -> tuple[Path, str]:
    _apply_streamlit_secrets()
    db_path = get_db_path()
    if db_path.exists():
        return db_path, "Existing DuckDB Warehouse"

    parquet_dir = get_parquet_dir()
    backend = os.getenv("RUGBY_STORAGE_BACKEND", "local").strip().lower()
    if backend == "s3" and os.getenv("RUGBY_BUCKET"):
        cache_raw = Path("/tmp/rugby_opta_cache")
        files = get_storage_backend(raw_dir=cache_raw, parquet_dir=parquet_dir).sync_raw_to_local(cache_raw)
        if files:
            build_all(raw_dir=cache_raw, db_path=db_path, parquet_dir=parquet_dir, simulate=True)
            return db_path, "Private Cloud Bucket (S3/R2)"

    raw_dir = get_raw_dir()
    if raw_dir.exists() and any(raw_dir.glob("opta_20[58]_*.txt")):
        build_all(raw_dir=raw_dir, db_path=db_path, parquet_dir=parquet_dir, simulate=True)
        mode = "Synthetic Demo Feed" if raw_dir.resolve() == get_synthetic_dir().resolve() else "Local Raw Opta Feed"
        return db_path, mode

    syn_dir = get_synthetic_dir()
    generate_synthetic_dataset(syn_dir, seed=42)
    build_all(raw_dir=syn_dir, db_path=db_path, parquet_dir=parquet_dir, simulate=True)
    return db_path, "Synthetic Demo Feed"


@st.cache_data(show_spinner="Loading DuckDB Gold marts...")
def _load_frames(db_path_str: str, mtime: float) -> dict:
    return load_warehouse_frames(Path(db_path_str))


@st.cache_data(show_spinner="Adjusting seasons for era & body frame...")
def _cached_features(_df, min_mins: int, signature: str):
    return build_era_adjusted_features(_df, min_mins)


@st.cache_data(show_spinner=False)
def _cached_archetypes(_df, _feat_df, signature: str):
    return build_archetypes(_df, _feat_df)


@st.cache_data(show_spinner=False)
def _cached_directory(_df, signature: str):
    return player_directory(_df)


@st.cache_data(show_spinner="Calculating player ratings...")
def _cached_ratings(_df, min_mins: int, signature: str):
    return build_ratings(_df, min_mins)


@st.cache_data(show_spinner=False)
def _cached_roles(_df, min_mins: int, signature: str):
    return build_role_profiles(_df, min_mins)


@st.cache_data(show_spinner=False)
def _cached_translation(_df, min_mins: int, signature: str):
    return build_npc_sr_translation(_df, min_mins)


def main() -> None:
    st.set_page_config(
        page_title="The Silver Fern Almanac | Super Rugby & NPC",
        layout="wide",
        initial_sidebar_state="collapsed",
    )
    register_plotly_template()
    inject_almanac_css()

    db_path, mode_label = _ensure_warehouse()
    mtime = os.path.getmtime(db_path)
    frames = _load_frames(str(db_path), mtime)
    df = frames["df"]
    signature = f"{db_path.name}:{mtime}:{len(df)}"
    span = f"{int(df['year'].min())}-{int(df['year'].max())}"

    head_left, head_right = st.columns([4.6, 1.1], vertical_alignment="bottom")
    with head_left:
        st.html(almanac_masthead_html(span, df["player_id"].nunique(), len(df), mode_label))
    with head_right:
        with st.popover("Archive & Filters", width="stretch"):
            min_mins = st.slider(
                "Minimum qualifying minutes", 80, 600, int(st.session_state.get("min_mins", 300)), 20, key="min_mins"
            )
            st.caption(f"Source: {mode_label} | {len(df):,} Gold seasons")
            with st.expander("Seasons loaded"):
                st.dataframe(frames["health"][["Competition", "Season", "Player rows", "Stat fields", "Status"]], hide_index=True)

    feat_df = _cached_features(df, min_mins, f"{signature}:{min_mins}")
    arch = _cached_archetypes(df, feat_df, f"{signature}:{min_mins}")
    directory = _cached_directory(df, signature)

    mat_r = frames.get("mat_ratings", None)
    mat_roles = frames.get("mat_roles", None)
    mat_trans = frames.get("mat_translation", None)
    if min_mins == 300 and mat_r is not None and not mat_r.empty and len(mat_r) == len(df):
        ratings = mat_r.set_index("row_id").reindex(df["row_id"]).reset_index(drop=True)
        ratings.index = df.index
    else:
        ratings = _cached_ratings(df, min_mins, f"{signature}:{min_mins}")

    df = df.join(ratings)
    if (
        min_mins == 300
        and mat_roles is not None
        and not mat_roles.empty
        and len(mat_roles) == len(df)
        and "player_type_tag" in mat_roles.columns
    ):
        role_df = mat_roles.set_index("row_id").reindex(df["row_id"]).reset_index(drop=True)
        role_df.index = df.index
    else:
        role_df = _cached_roles(df, min_mins, f"{signature}:{min_mins}")

    trans_df = (
        mat_trans
        if (min_mins == 300 and mat_trans is not None and not mat_trans.empty)
        else _cached_translation(df, min_mins, f"{signature}:{min_mins}")
    )
    jersey_df = frames.get("jersey_history")

    def _page_studio() -> None:
        tab_social_studio(df, feat_df, role_df, directory, min_mins, jersey_df=jersey_df)

    studio_page = st.Page(_page_studio, title="Social Card Studio", url_path="studio")

    def _page_dossier() -> None:
        row, other, cohort = player_picker(df, directory)
        tab_player(df, feat_df, arch, role_df, trans_df, min_mins, row, other, cohort, jersey_df=jersey_df, studio_page=studio_page)

    dossier_page = st.Page(_page_dossier, title="Scout Dossier", url_path="dossier", default=True)

    def _page_otw() -> None:
        tab_ones_to_watch(df, feat_df, role_df, arch, directory, min_mins, dossier_page=dossier_page, jersey_df=jersey_df)

    def _page_freaks() -> None:
        tab_freaks_xv(df, feat_df, role_df, arch, directory, min_mins, dossier_page=dossier_page, jersey_df=jersey_df)

    def _page_similarity() -> None:
        tab_similarity(df, feat_df, directory, min_mins, arch=arch, cache_key=f"{signature}:{min_mins}", studio_page=studio_page)

    def _page_legends() -> None:
        tab_legends(df, feat_df, arch, directory, min_mins, role_df=role_df, dossier_page=dossier_page)

    def _page_rankings() -> None:
        tab_rankings(df, frames["team_seasons"], min_mins, jersey_df=jersey_df, role_df=role_df)

    def _page_teams() -> None:
        tab_team_hub(df, frames["team_seasons"], min_mins, jersey_df=jersey_df, role_df=role_df, dossier_page=dossier_page)

    def _page_graph() -> None:
        tab_graph(df, arch, directory, min_mins, role_df=role_df)

    def _page_career() -> None:
        tab_career(df, frames["careers"], directory, min_mins, arch)

    def _page_dq() -> None:
        tab_data_quality(
            frames["dq_dims"], frames["dq_checks"], frames["dq_anomalies"], frames["evolution"], frames["health"],
            df=df, team_seasons=frames["team_seasons"], careers=frames["careers"], jersey_df=jersey_df,
        )

    pages = {
        "Scout": [
            dossier_page,
            st.Page(_page_otw, title="Ones To Watch XV", url_path="ones-to-watch"),
            st.Page(_page_freaks, title="Statistical Freaks XV", url_path="freaks-xv"),
            studio_page,
        ],
        "Compare": [
            st.Page(_page_similarity, title="Similarity Engine", url_path="similarity"),
            st.Page(_page_legends, title="Roles & Legends", url_path="legends"),
        ],
        "Rankings": [
            st.Page(_page_rankings, title="Rankings & Leaders", url_path="rankings"),
            st.Page(_page_teams, title="Team & Franchise Hub", url_path="teams"),
            st.Page(_page_graph, title="Graph Explorer", url_path="explorer"),
            st.Page(_page_career, title="Career Trajectory", url_path="career"),
        ],
        "Data Engine": [
            st.Page(_page_dq, title="Data Quality & Pipeline", url_path="pipeline"),
        ],
    }
    pg = st.navigation(pages, position="top")
    pg.run()


if __name__ == "__main__":
    main()
