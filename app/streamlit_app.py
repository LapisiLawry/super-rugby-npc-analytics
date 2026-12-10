"""Super Rugby & NPC Analytics Engineering Dashboard (9 Tabs).

Reads Gold marts from DuckDB (`read_only=True`). If the local DuckDB warehouse
does not exist yet (e.g., fresh clone or Streamlit Community Cloud deploy),
it bootstraps automatically from:
1. Configured cloud storage (`RUGBY_STORAGE_BACKEND=s3`) or local raw directory, OR
2. Deterministic synthetic demo dataset so the app always boots cleanly.
"""

from __future__ import annotations

import os
from pathlib import Path

import streamlit as st

from rugby_platform.analytics import (
    build_archetypes,
    build_era_adjusted_features,
    build_ratings,
    load_warehouse_frames,
    player_directory,
)
from rugby_platform.cli import build_all
from rugby_platform.config import get_db_path, get_parquet_dir, get_raw_dir, get_synthetic_dir
from rugby_platform.storage import get_storage_backend
from rugby_platform.synthetic import generate_synthetic_dataset
from ui.tab_data_quality import tab_data_quality
from ui.tabs_core import player_picker, tab_graph, tab_leaderboard, tab_player, tab_rankings
from ui.tabs_similarity import tab_all_time, tab_career, tab_legends, tab_similarity


def _apply_streamlit_secrets() -> None:
    """Propagate optional Streamlit Cloud secrets into env vars without failing if absent."""
    try:
        for key in (
            "RUGBY_STORAGE_BACKEND",
            "RUGBY_BUCKET",
            "RUGBY_S3_ENDPOINT_URL",
            "RUGBY_S3_PREFIX",
            "AWS_ACCESS_KEY_ID",
            "AWS_SECRET_ACCESS_KEY",
            "AWS_DEFAULT_REGION",
        ):
            if key in st.secrets and not os.getenv(key):
                os.environ[key] = str(st.secrets[key])
    except Exception:
        pass


def _ensure_warehouse() -> tuple[Path, str]:
    """Ensure Gold DuckDB exists; return `(db_path, mode_label)`."""
    _apply_streamlit_secrets()
    db_path = get_db_path()
    if db_path.exists():
        return db_path, "Existing DuckDB Warehouse"

    parquet_dir = get_parquet_dir()
    backend = os.getenv("RUGBY_STORAGE_BACKEND", "local").strip().lower()
    if backend == "s3" and os.getenv("RUGBY_BUCKET"):
        cache_raw = Path("/tmp/rugby_opta_cache")
        storage = get_storage_backend(raw_dir=cache_raw, parquet_dir=parquet_dir)
        files = storage.sync_raw_to_local(cache_raw)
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
    return db_path, "Synthetic Demo Feed (Auto-Generated)"


@st.cache_data(show_spinner="Loading DuckDB Gold marts...")
def _load_frames(db_path_str: str, mtime: float) -> dict:
    return load_warehouse_frames(Path(db_path_str))


@st.cache_data(show_spinner="Adjusting every season for era...")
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


def main() -> None:
    st.set_page_config(page_title="Super Rugby & NPC Analytics Platform", layout="wide", initial_sidebar_state="expanded")
    st.title("Super Rugby & NPC Analytics Engineering Platform")

    db_path, mode_label = _ensure_warehouse()
    mtime = os.path.getmtime(db_path)
    frames = _load_frames(str(db_path), mtime)
    df = frames["df"]
    health = frames["health"]
    evolution = frames["evolution"]
    dq_dims = frames["dq_dims"]
    dq_checks = frames["dq_checks"]
    dq_anomalies = frames["dq_anomalies"]

    signature = f"{db_path.name}:{mtime}:{len(df)}"
    with st.sidebar:
        st.header("Warehouse & Settings")
        st.info(f"Source: **{mode_label}**")
        st.success(f"Loaded **{len(df):,}** Gold player-seasons for **{df['player_id'].nunique():,}** players.")
        min_mins = st.slider("Minimum qualifying minutes", 80, 600, 300, 20)
        with st.expander("Seasons loaded"):
            st.dataframe(health[["Competition", "Season", "Player rows", "Stat fields", "Status"]], hide_index=True)

    feat_df = _cached_features(df, min_mins, f"{signature}:{min_mins}")
    arch = _cached_archetypes(df, feat_df, f"{signature}:{min_mins}")
    directory = _cached_directory(df, signature)
    df = df.join(_cached_ratings(df, min_mins, f"{signature}:{min_mins}"))

    tabs = st.tabs([
        "Leaderboard",
        "Rankings",
        "Player Lookup",
        "Graph Explorer",
        "Cross-Era Similarity",
        "All-Time Similarity",
        "Career Trajectory",
        "Roles & Legends",
        "Data Quality & Pipeline",
    ])
    with tabs[0]:
        tab_leaderboard(df, min_mins)
    with tabs[1]:
        tab_rankings(df, min_mins)
    with tabs[2]:
        row, other, cohort = player_picker(df, directory)
        tab_player(df, feat_df, arch, min_mins, row, other, cohort)
    with tabs[3]:
        tab_graph(df, arch, directory, min_mins)
    with tabs[4]:
        tab_similarity(df, feat_df, min_mins, row)
    with tabs[5]:
        tab_all_time(df, feat_df, arch, directory, min_mins, f"{signature}:{min_mins}")
    with tabs[6]:
        tab_career(df, directory, min_mins, arch)
    with tabs[7]:
        tab_legends(df, feat_df, arch, directory, min_mins)
    with tabs[8]:
        tab_data_quality(dq_dims, dq_checks, dq_anomalies, evolution, health)


if __name__ == "__main__":
    main()
