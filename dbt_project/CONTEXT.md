# dbt Warehouse Context Contract

- **Inputs:** `bronze.raw_player_seasons`, `bronze.raw_team_seasons`, and seed `seeds/team_name_fixes.csv`.
- **Process:** Clean & standardize positions via `macros/standardize_position.sql`, filter zero-minute rows (`minutes_played_total > 0`), merge split IDs & two-team transfers, apply era NULL masks via `macros/era_masks.sql`, compute rate-based weakness metrics and qualified (`>=300m`) SQL window percentiles.
- **Outputs:** `main.mart_player_seasons` (Gold 2009-2026), `main.mart_player_careers`, `main.mart_team_seasons` + schema tests (`unique`, `not_null`, `accepted_values`).
