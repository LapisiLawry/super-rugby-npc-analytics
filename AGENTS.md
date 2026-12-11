# AGENTS.md

Super Rugby & NPC Analytics Engineering Platform: DuckDB + dbt Core warehouse, 8-Dimension Data Quality gate, and 11-tab Silver Fern Almanac Streamlit app over Opta rugby feeds (Gold coverage 2009 to 2026).

---

## Token-Saving Rules for AI Agents

1. **Skip large or generated files unless explicitly asked:**
   - Do NOT read `docs/*.excalidraw` (2,200+ lines of canvas JSON).
   - Do NOT read `data/`, `.venv/`, `dbt_project/target/`, or `dbt_project/logs/`.
2. **Read only the module you need:** Every Python module is split by single responsibility (~40 to 275 lines).

---

## Task Routing Table

| If the task is... | Read first | Edit | Run to verify |
| :--- | :--- | :--- | :--- |
| Ingestion, cloud sync, or DQ audit | `src/rugby_platform/pipeline/CONTEXT.md` | `pipeline/{storage,ingest,jersey_history,dq_checks,materialize}.py` | `.venv/bin/pytest tests/test_ingest.py tests/test_dq.py tests/test_storage.py` |
| SQL models, seeds, or era masks | `dbt_project/CONTEXT.md` | `dbt_project/{seeds,macros,models}/` | `.venv/bin/python -m rugby_platform.cli build-all` |
| Ratings, similarity, OTW, or cards | `src/rugby_platform/analytics/__init__.py` | `analytics/{ratings,role_profiles,status_tiers,otw,freaks,similarity,careers,insights,translation,social_cards}.py` | `.venv/bin/pytest tests/test_analytics.py` |
| UI tabs or PNG Studio | `app/CONTEXT.md` | `app/ui/tabs/<tab>.py` | `.venv/bin/ruff check app && .venv/bin/pytest -v` |

---

## Directory -> Responsibility Map

| Path | Owns | Dependency Direction |
| :--- | :--- | :--- |
| `src/rugby_platform/config/` | `paths.py`, `stats.py` (fluid clusters, rate stats), `weights.py` (12 all-position Legend blueprints) | Leaf (no internal imports) |
| `src/rugby_platform/pipeline/` | `storage.py`, `opta_parser.py`, `ingest.py`, `jersey_history.py`, `materialize.py`, `synthetic*.py`, `dq*.py` | Imports `config`, `analytics` |
| `src/rugby_platform/analytics/` | `loader.py`, `percentiles.py`, `ratings.py`, `role_profiles.py`, `status_tiers.py`, `otw.py`, `freaks.py`, `archetypes.py`, `similarity.py`, `careers.py`, `insights.py`, `translation.py`, `social_cards.py` | Imports `config` + `pipeline` |
| `src/rugby_platform/cli.py` | CLI commands (`generate-synthetic`, `ingest`, `simulate`, `dbt`, `dq`, `build-all`, `load-jerseys`, `sync-opta-jerseys`, `sync-down`, `sync-up`) | Imports `config`, `pipeline` |
| `dbt_project/` | `seeds/{team_name_fixes,player_dob_overrides}.csv`, `macros/`, `models/{staging,intermediate,marts}/` | Reads `bronze.*` |
| `app/streamlit_app.py` | Silver Fern Almanac shell (`Scout`, `Compare`, `Rankings`, `Data Engine`) + materialized Gold fast-path | Imports `analytics`, `pipeline`, `ui` |
| `app/ui/` | `theme.py`, `masthead.py`, `otw_card.py`, `status_badges.py`, `tables.py`, `cards.py`, `charts.py`, and `tabs/` | Imports `analytics`, `config` |
| `tests/` | `conftest.py`, `test_ingest.py`, `test_dq.py`, `test_storage.py`, `test_analytics.py`, `test_ui_theme.py` | Tests `pipeline`, `analytics`, `ui` |

---

## Hard Invariants

1. **Zero proprietary data in Git:** Never commit `opta_*.txt`, `*.duckdb`, `*.parquet`, `data/runs/`, `.env`, or secrets.
2. **Module size ceiling:** Keep Python files single-purpose and strictly `<= 280` lines.
3. **Era NULL discipline & zero-min guard:** Unrecorded historical stats must remain `NULL`, never `0`; zero-minute squad rows are excluded before Gold.
4. **Rate-based weaknesses & event guards:** Never rank raw error counts as weaknesses or surface shared-zero `#1` honours.
5. **Documentation style:** Zero em dashes in `README.md`, `AGENTS.md`, and `app/CONTEXT.md`.
