# Streamlit App Context Contract

- **Inputs:** Read-only DuckDB Gold marts (`mart_player_seasons`, `mart_player_ratings`, `mart_player_roles`, `mart_npc_sr_translation`, `mart_team_seasons`, `mart_player_careers`, `dq.*`).
- **Process:** Render 10 single-file tabs under `app/ui/tabs/` using pure helpers from `rugby_platform.analytics`. Keep business math out of UI files.
- **Outputs:** Interactive Streamlit views + downloadable 1080x1350 PNG spotlight and comparison cards.
