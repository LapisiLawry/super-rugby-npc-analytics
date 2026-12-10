"""Tab 9: 8-Dimension Data Quality Gate, Anomaly Explorer, and Schema Evolution."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from ui.tables import show_chart, show_table
from ui.theme import ALERT, NEUTRAL, POUNAMU


def tab_data_quality(
    dq_dims: pd.DataFrame,
    dq_checks: pd.DataFrame,
    dq_anomalies: pd.DataFrame,
    evolution: pd.DataFrame,
    health: pd.DataFrame,
) -> None:
    st.subheader("8-Dimension Data Quality & Pipeline Telemetry")
    st.caption(
        "Automated Bronze-to-Gold SQL audit mirroring enterprise data-quality governance: "
        "raw Opta anomalies are isolated in Bronze, audited across 8 dimensions, and cleaned cleanly in dbt Silver/Gold models."
    )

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
