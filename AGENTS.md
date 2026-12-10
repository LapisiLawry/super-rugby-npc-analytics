# AGENTS.md

Super Rugby & NPC Analytics Engineering Platform: DuckDB + dbt Core warehouse, 8-Dimension Data Quality gate, and 9-tab Streamlit app over 20 years of Opta rugby feeds.

---

## Token-Saving Rules for AI Agents

1. **Skip large or generated files unless explicitly asked:**
   - Do NOT read `docs/*.excalidraw` (2,200+ lines of canvas JSON).
   - Do NOT read `data/`, `.venv/`, `dbt_project/target/`, or `dbt_project/logs/`.
2. **Read only the module you need:** Every Python module is split by single responsibility (~50 to 250 lines). Check the map below and jump straight to the exact file.

---

## Directory -> Responsibility Map

| Path | Owns | Dependency Direction |
| :--- | :--- | :--- |
| `src/rugby_platform/config/` | `paths.py` (env paths), `stats.py` (stat tiers/labels/aliases), `weights.py` (rating & archetype weights) | Leaf (no internal imports) |
| `src/rugby_platform/pipeline/` | `storage.py` (Local/S3), `opta_parser.py` (JSONP parse), `ingest.py` (Bronze DuckDB/Parquet), `synthetic*.py` (CI generator), `dq*.py` (8-Dimension SQL audit) | Imports `config` only |
| `src/rugby_platform/analytics/` | `loader.py`, `percentiles.py`, `ratings.py`, `archetypes.py`, `similarity.py`, `careers.py` (all Streamlit-independent) | Imports `config` + `pipeline.ingest` |
| `src/rugby_platform/cli.py` | CLI commands (`generate-synthetic`, `ingest`, `simulate`, `dbt`, `dq`, `build-all`, `sync-down`, `sync-up`) | Imports `config`, `pipeline` |
| `dbt_project/models/` | `staging/` (cleaning + drift fixes), `intermediate/` (ID merge, dedup, era NULLs, per-80s), `marts/` (Gold tables + tests) | Reads `bronze.*` |
| `app/streamlit_app.py` | Thin app shell + auto-bootstrap | Imports `analytics`, `pipeline`, `ui` |
| `app/ui/` | `tables.py`, `cards.py`, `charts.py`, and `tabs/` (1 file per tab: `leaderboard`, `rankings`, `player_lookup`, `graph_explorer`, `similarity`, `all_time`, `career`, `legends`, `data_quality`) | Imports `analytics`, `config` |
| `tests/` | `conftest.py`, `test_ingest.py`, `test_dq.py`, `test_analytics.py` | Tests `pipeline` & `analytics` |

---

## Standard Commands

```bash
.venv/bin/ruff check src app tests
.venv/bin/python -m rugby_platform.cli generate-synthetic
.venv/bin/python -m rugby_platform.cli build-all --simulate
.venv/bin/pytest -v
.venv/bin/streamlit run app/streamlit_app.py
```

---

## Hard Invariants

1. **Zero proprietary data in Git:** Never commit `opta_*.txt`, `*.duckdb`, `*.parquet`, `.env`, or secrets.
2. **Module size ceiling:** Keep Python files single-purpose and concise (aim under ~250 lines; split into a subpackage if a file grows past ~280 lines).
3. **Era NULL discipline:** Unrecorded historical stats (pre-2021 Tier 2, pre-2026 Tier 3, pre-2014/2016 turnovers) must remain `NULL`, never `0`.
4. **Gold primary key uniqueness:** `mart_player_seasons.row_id` (`competition|year|player_id`) must remain 100% unique.
5. **Documentation style:** Zero em dashes in `README.md` and `AGENTS.md`.
