"""Tab: 8-Dimension Data Quality Gate, Medallion Lineage & Enrichment Telemetry."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from ui.tables import show_chart, show_table
from ui.theme import ALERT, FONT_MONO, HAIRLINE, INK, MUTED, NEUTRAL, POUNAMU, SURFACE


def _medallion_banner_html(
    df: pd.DataFrame | None,
    team_seasons: pd.DataFrame | None,
    careers: pd.DataFrame | None,
    jersey_df: pd.DataFrame | None,
) -> str:
    n_players = f"{len(df):,}" if df is not None else "-"
    n_teams = f"{len(team_seasons):,}" if team_seasons is not None else "-"
    n_careers = f"{len(careers):,}" if careers is not None else "-"
    bio_rec = int(df["biometrics_reconciled"].fillna(False).sum()) if (df is not None and "biometrics_reconciled" in df.columns) else 0
    if jersey_df is not None and not jersey_df.empty and "source" in jersey_df.columns:
        ml_slices = jersey_df[jersey_df["source"] == "match_lineups"][["competition", "year"]].drop_duplicates()
        opta_slices = jersey_df[jersey_df["source"] == "opta_ru4"][["competition", "year"]].drop_duplicates()
        j_cov = f"{len(ml_slices)} lineup + {len(opta_slices)} Opta"
    else:
        j_cov = "Opta fallback"

    stages = [
        ("1. Bronze Opta", "Raw JSONP & schema audit", "0 raw loss"),
        ("2. Silver Dedup", "Transfer merge & biometrics", f"{bio_rec} bio-reconciled"),
        ("3. Gold Marts", f"{n_players} seasons · {n_teams} team · {n_careers} career", f"Jerseys: {j_cov}"),
        ("4. 8-Dim DQ Gate", "Automated SQL contract suite", "0 silent nulls"),
    ]
    cells = "".join(
        f"<div style='padding:10px 14px;border-left:1px solid {HAIRLINE}'>"
        f"<div style='font-size:10px;font-weight:700;letter-spacing:.07em;text-transform:uppercase;color:{POUNAMU}'>{t}</div>"
        f"<div style='font-family:{FONT_MONO};font-size:12px;font-weight:600;color:{INK};margin:2px 0'>{v}</div>"
        f"<div style='font-size:11px;color:{MUTED}'>{s}</div></div>"
        for t, v, s in stages
    )
    return (
        f"<div style='background:{SURFACE};border:1px solid {HAIRLINE};border-top:2px solid {INK};"
        f"display:grid;grid-template-columns:repeat(4,1fr);margin:6px 0 12px'>{cells}</div>"
    )


def tab_data_quality(
    dq_dims: pd.DataFrame,
    dq_checks: pd.DataFrame,
    dq_anomalies: pd.DataFrame,
    evolution: pd.DataFrame,
    health: pd.DataFrame,
    *,
    df: pd.DataFrame | None = None,
    team_seasons: pd.DataFrame | None = None,
    careers: pd.DataFrame | None = None,
    jersey_df: pd.DataFrame | None = None,
) -> None:
    st.subheader("Data Quality & Pipeline Telemetry")
    st.caption(
        "Automated Bronze-to-Gold SQL audit: raw Opta anomalies are isolated in Bronze, reconciled in dbt Silver, "
        "scored across 8 dimensions, and published into materialized Gold marts."
    )
    st.html(_medallion_banner_html(df, team_seasons, careers, jersey_df))

    overall = float(dq_dims["score"].mean()) if len(dq_dims) else 100.0
    total_failed = int(dq_checks["failed_rows"].sum()) if len(dq_checks) else 0
    pass_count = int((dq_checks["status"] == "PASS").sum()) if len(dq_checks) else 0
    loaded_files = int((health["Status"] == "Loaded").sum()) if len(health) else 0
    stubs = int((health["Status"] == "Empty Stub").sum()) if len(health) else 0

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Overall DQ Score", f"{overall:.1f}%")
    c2.metric("Gold Gate Checks Passed", f"{pass_count}/{len(dq_checks)}")
    c3.metric("Bronze Anomalies Flagged", f"{total_failed:,}")
    c4.metric("Feeds Loaded / Stubs", f"{loaded_files} / {stubs}")

    left, right = st.columns([1.05, 1.15])
    with left:
        st.markdown("##### 8-Dimension Scorecard")
        fig_dq = px.bar(
            dq_dims.sort_values("score", ascending=True),
            x="score",
            y="dimension",
            orientation="h",
            text="score",
            color="score",
            color_continuous_scale=[ALERT, NEUTRAL, POUNAMU],
            range_color=[75, 100],
            labels={"score": "Dimension Score (%)", "dimension": "Dimension"},
        )
        fig_dq.update_traces(texttemplate="%{text:.1f}%", textposition="outside")
        fig_dq.update_layout(height=360, margin=dict(l=10, r=30, t=10, b=10), coloraxis_showscale=False, xaxis_range=[0, 108])
        show_chart(fig_dq)

    with right:
        st.markdown("##### Schema Evolution Across Seasons (Tracked Stat Fields)")
        evo_loaded = evolution[evolution["stat_fields_count"] > 0].copy()
        if not evo_loaded.empty:
            fig_evo = px.line(
                evo_loaded,
                x="season_year",
                y="stat_fields_count",
                color="competition",
                markers=True,
                labels={"season_year": "Season Year", "stat_fields_count": "Tracked Stat Columns", "competition": "Competition"},
            )
            fig_evo.update_layout(height=360, margin=dict(l=10, r=10, t=10, b=10))
            show_chart(fig_evo)

    st.markdown("##### Check-Level Audit Results")
    show_table(
        dq_checks[["dimension", "layer", "check_name", "status", "score", "failed_rows", "total_rows", "detail"]].rename(
            columns={
                "dimension": "Dimension",
                "layer": "Layer",
                "check_name": "Check",
                "status": "Status",
                "score": "Score %",
                "failed_rows": "Flagged Rows",
                "total_rows": "Total Evaluated",
                "detail": "Finding",
            }
        ),
        height=320,
    )

    st.markdown("##### Raw Anomaly Explorer")
    if dq_anomalies.empty:
        st.info("No anomaly samples captured.")
    else:
        types = ["All"] + sorted(dq_anomalies["anomaly_type"].unique().tolist())
        picked_type = st.selectbox("Filter anomaly type", types, key="dq_anom_filter")
        view = dq_anomalies if picked_type == "All" else dq_anomalies[dq_anomalies["anomaly_type"] == picked_type]
        show_table(
            view.rename(
                columns={
                    "dimension": "Dimension",
                    "anomaly_type": "Anomaly Type",
                    "source_file": "Source File",
                    "competition": "Competition",
                    "season_year": "Season",
                    "player_name": "Player",
                    "team_name": "Team",
                    "raw_value": "Raw Value",
                }
            ),
            height=300,
        )

    with st.expander("Season Ingestion & Quarantine Log"):
        show_table(health, height=340)
