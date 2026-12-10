"""Tab 2: Social Card Studio (1080x1350 PNG Spotlight & Then-vs-Now Cards)."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from rugby_platform.analytics import (
    find_similar,
    first_since_records,
    honours_and_combos,
    render_spotlight_card,
    render_then_vs_now_card,
    scout_summary,
    scouting_rows,
    target_vector,
)
from rugby_platform.config import SIMILARITY_CORE_FEATURES
from ui.tables import season_label


def tab_social_studio(
    df: pd.DataFrame, feat_df: pd.DataFrame, role_df: pd.DataFrame, directory: pd.DataFrame, min_mins: int, row: pd.Series
) -> None:
    st.subheader("Social Card Studio (1080x1350 Instagram / LinkedIn Export)")
    st.caption("Generates ready-to-post portrait PNG graphics directly from Gold marts and era-adjusted percentiles.")

    mode = st.radio("Card Template", ["Shining Lights Spotlight", "Then vs Now (Legend / Twin Split)"], horizontal=True, key="soc_mode")
    dossier = scout_summary(df, feat_df, role_df, row, min_mins)
    honours, combos = honours_and_combos(df, row, min_mins)
    records = first_since_records(df, row, min_mins)

    if mode == "Shining Lights Spotlight":
        png = render_spotlight_card(row, dossier, honours, records)
        c1, c2 = st.columns([1.05, 1])
        with c1:
            st.image(png, caption=f"{row['player_name']} {season_label(row)} (1080x1350)", width=460)
        with c2:
            st.download_button(
                "Download 1080x1350 Spotlight PNG",
                data=png,
                file_name=f"{row['player_name'].lower().replace(' ', '_')}_{int(row['year'])}_spotlight.png",
                mime="image/png",
                key="soc_dl_spot",
            )
            st.markdown("##### Ready-to-Post Caption & Records")
            hook = records[0] if records else (
                f"{honours.iloc[0]['Rank']} in {honours.iloc[0]['Stat']}" if not honours.empty else dossier["plays_like"]
            )
            top_bullets = "\n".join(f"- {s['label']}: {s['value']:.2f}/80 ({s['pct']:.0f}th %ile)" for s in dossier["strengths"][:3])
            caption = (
                f"{row['player_name']} ({int(row['year'])} {row['team_name']}) is putting up serious numbers.\n"
                f"{hook}\n\n"
                f"{top_bullets}\n\n"
                f"#SuperRugby #NPC #RugbyAnalytics #NZRugby"
            )
            st.text_area("Copy IG / LinkedIn caption", value=caption, height=200, key="soc_cap")
            if records:
                st.markdown("**Verified 'First Since / Only Player' Headlines**")
                for r in records:
                    st.write(f"- {r}")
        return

    # Mode 2: Then vs Now Split Card
    vec = target_vector(df, feat_df, [row["row_id"]], SIMILARITY_CORE_FEATURES)
    twins = find_similar(
        df, feat_df, vec, row["pos_group"], unit=row["unit"], exclude_player=row["player_id"],
        comp="Both", min_mins=max(min_mins, 300), scope_mode="Fluid Cluster", body_weight=0.20, top_n=10,
    )
    if twins.empty:
        st.info("No qualifying comparison twin found for this season.")
        return

    options = {r["row_id"]: f"{r['Player']} ({r['Season']} {r['Comp']} - {r['Match Strength']} {r['Similarity %']}%)" for _, r in twins.iterrows()}
    picked_rid = st.selectbox("Compare against", list(options), format_func=options.get, key=f"soc_twin_{row['row_id']}")
    twin_meta = twins[twins["row_id"] == picked_rid].iloc[0]
    other = df[df["row_id"] == picked_rid].iloc[0]

    ra = {r["stat"]: r for r in scouting_rows(df, row, "Position", min_mins)}
    rb = {r["stat"]: r for r in scouting_rows(df, other, "Position", min_mins)}
    shared = [
        (ra[s]["label"], ra[s]["value"], ra[s]["pct"], rb[s]["value"], rb[s]["pct"])
        for s in SIMILARITY_CORE_FEATURES if s in ra and s in rb
    ]
    png_split = render_then_vs_now_card(other, row, twin_meta["Match Strength"], float(twin_meta["Similarity %"]), shared)
    c1, c2 = st.columns([1.05, 1])
    with c1:
        st.image(png_split, caption=f"{other['player_name']} vs {row['player_name']} (1080x1350)", width=460)
    with c2:
        st.download_button(
            "Download 1080x1350 Then-vs-Now PNG",
            data=png_split,
            file_name=f"{other['player_name'].lower().replace(' ', '_')}_vs_{row['player_name'].lower().replace(' ', '_')}.png",
            mime="image/png",
            key="soc_dl_split",
        )
        st.info(
            f"**Match Strength:** {twin_meta['Match Strength']} ({twin_meta['Similarity %']}%)\n\n"
            f"**Frame Check:** {other['player_name']} ({twin_meta['Frame']}) vs {row['player_name']} ({row.get('height_cm', '?'):.0f}cm / {row.get('weight_kg', '?'):.0f}kg)"
        )
