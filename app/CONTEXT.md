# Streamlit App Context Contract

- **Inputs:** Read-only DuckDB Gold marts (`mart_player_seasons`, `mart_player_ratings`, `mart_player_roles`, `mart_npc_sr_translation`, `mart_team_seasons`, `mart_player_careers`, `dq.*`).
- **Design System:** Silver Fern Almanac (`.streamlit/config.toml` + `app/ui/theme.py`), warm bone canvas (`#F4F1EA`), matte obsidian top navigation (`#161618`) grouped into 4 menus (`Scout`, `Compare`, `Rankings`, `Data Engine`), `st.popover` archive filters, 1px hairline rules, editorial serif headings, tabular monospace numerals, and dynamic club accents.
- **Process:** Render 12 single-file views under `app/ui/tabs/` (including `Ones To Watch XV` and `Statistical Freaks XV` pitch selectors) via `st.navigation(position="top")` using pure helpers from `rugby_platform.analytics`. Keep business math out of UI files.
- **Outputs:** Editorial Streamlit views + downloadable 1080x1350 and 1080x1920 PNG spotlight and comparison cards.
