# Super Rugby & NPC Analytics Engineering Platform

An end-to-end rugby analytics and data engineering platform built on 20 years of Opta Super Rugby and Bunnings NPC match data (17,876 player-seasons, 494 team-seasons across 2006 to 2027).

Raw Opta JSONP feeds are messy in practice: schemas drift from 29 to 82 fields across eras, players split across duplicate IDs and spellings, mid-season transfers create duplicate keys, and upstream feeds contain sentinel values and broken percentages. This repo wraps the rugby domain model in a Bronze/Silver/Gold DuckDB + dbt Core warehouse, an automated 8-Dimension Data Quality gate, an incremental season replay simulator, cloud object storage integration, GitHub Actions CI, and a 9-tab Streamlit app.

---

## Architecture

```mermaid
flowchart LR
    A["Opta JSONP Feeds (Local or Private S3/R2 Bucket)"] --> B["Python Ingestion & Replay Simulator"]
    B --> C["Bronze DuckDB + Parquet (Raw Feed & Schema Log)"]
    C --> D["dbt Core SQL Warehouse (Silver Deduplication & Gold Marts)"]
    D --> E["8-Dimension Data Quality Gate (SQL Audit & Anomaly Log)"]
    D --> F["9-Tab Streamlit App (Ratings, Similarity & DQ Telemetry)"]
    E --> F
```

### What Each Layer Does

1. **Storage & Cloud Sync (`src/rugby_platform/pipeline/storage.py`)**:
   - Abstracts local directories and any S3-compatible private bucket (Cloudflare R2, Supabase S3 Storage, AWS S3, or GCS S3-interop) so proprietary Opta `.txt` feeds stay out of public Git.
2. **Bronze Ingestion & Season Replay (`src/rugby_platform/pipeline/ingest.py`, `opta_parser.py`)**:
   - Deduplicates overlapping Opta dumps by `(competition_id, file_year)`.
   - Supports chronological season-by-season replay (`--simulate`) to log schema drift across eras.
   - Isolates empty stubs and broken pre-2009 Super Rugby feeds without dropping audit history.
3. **dbt Core Silver & Gold Warehouse (`dbt_project/`)**:
   - `stg_player_seasons` & `stg_team_seasons`: standardizes franchise names (`Brumbies` -> `ACT Brumbies`, `Manawatu` -> `Manawatū`), maps positions, harmonizes `lineouts_Lost` casing, and resolves the Opta semantic shift between `lineouts_to_own_player` and `lineout_takes`.
   - `int_player_identities`: SQL window-function entity resolution merging split Opta `player_id`s sharing normalized name + DOB and backfilling missing height, weight, and positions across seasons.
   - `int_player_seasons_dedup`: merges mid-season two-team transfers, enforces strict era `NULL` masks (so unrecorded historical stats are never treated as zeros), and derives per-80-minute metrics.
   - `mart_player_seasons`, `mart_player_careers`, `mart_team_seasons`: Gold tables enriched with SQL window functions (`PERCENT_RANK`, `DENSE_RANK`, `RANK`, `LAG`, `ROW_NUMBER`) and dbt schema tests.
4. **8-Dimension Data Quality Gate (`src/rugby_platform/pipeline/dq.py`, `dq_checks.py`)**:
   - Scores Completeness, Validity, Consistency, Uniqueness, Timeliness, Integrity, Accuracy, and Reliability in SQL and surfaces raw anomalies inside Tab 9 of the app.
5. **Modular Analytics & 9-Tab App (`src/rugby_platform/analytics/`, `app/`)**:
   - Pure Python ratings, archetypes, percentiles, and cross-era similarity live in `analytics/`, while `app/ui/tabs/` isolates one file per tab: **Leaderboard**, **Rankings**, **Player Lookup**, **Graph Explorer**, **Cross-Era Similarity**, **All-Time Similarity**, **Career Trajectory**, **Roles & Legends**, and **Data Quality & Pipeline**.

---

## Directory Structure

Designed for **predictability, fast onboarding, and token-efficient AI navigation**: every module owns one responsibility under ~250 lines, and [AGENTS.md](AGENTS.md) provides a 1-page codebase map. Explore or edit the visual whiteboard in [docs/architecture-and-directory.excalidraw](docs/architecture-and-directory.excalidraw) (open in [excalidraw.com](https://excalidraw.com) or the VS Code Excalidraw extension):

```text
super-rugby-npc-analytics/
├── AGENTS.md                              # 1-page navigation map & token-saving rules for humans & AI
├── .github/workflows/ci.yml               # GitHub Actions CI: ruff -> synthetic build -> dbt -> pytest
├── app/
│   ├── streamlit_app.py                   # Entrypoint + auto-bootstrap (cloud bucket, local, or synthetic)
│   └── ui/
│       ├── tables.py, cards.py, charts.py # Reusable tables, HTML scouting cards, radar & Venn figures
│       └── tabs/                          # 1 file per tab (9 tabs total)
├── data/                                  # .gitignore'd local raw, synthetic, DuckDB & Parquet layers
├── dbt_project/
│   ├── dbt_project.yml & profiles.yml     # dbt Core config targeting DuckDB
│   └── models/{staging,intermediate,marts}/
├── docs/
│   ├── CLOUD_DEPLOYMENT.md                # Free-tier R2/Supabase + Streamlit Cloud + Git push guide
│   └── architecture-and-directory.excalidraw
├── src/rugby_platform/
│   ├── config/                            # paths.py, stats.py, weights.py
│   ├── pipeline/                          # storage.py, opta_parser.py, ingest.py, synthetic*.py, dq*.py
│   ├── analytics/                         # loader.py, percentiles.py, ratings.py, archetypes.py, similarity.py, careers.py
│   └── cli.py
├── tests/                                 # Automated pytest suite
├── Makefile, pyproject.toml, requirements.txt
└── README.md
```

---

## Real Upstream Anomalies Audited Across 50 Opta Files

Running the pipeline against the full Super Rugby (2006 to 2026) and NPC (2013 to 2027) archive surfaced real data quality findings:

| Dimension | Finding in Raw Opta Feeds | Pipeline Handling |
| :--- | :--- | :--- |
| **Timeliness / Coverage** | 15 empty stub files + 3 pre-2009 Super Rugby files with broken minutes/carries | Logged in `bronze.raw_ingestion_log` and quarantined from Gold marts |
| **Validity** | 368 non-positive weights (`weight = -1`), 948 player-season rows with `tackle_height_*_percentage > 1.0`, and 4 rows with ruck effectiveness `> 1.0` | Preserved in Bronze for audit; cleaned to `NULL` and backfilled in Silver |
| **Completeness** | 540 rows missing `dob`; 5,439 rows missing `position_id` | Backfilled from adjacent seasons; fallback to `regular_position` |
| **Consistency** | Mixed-case `lineouts_Lost` across 35 feed files, 8,639 legacy `offload` rows, 2,652 franchise name variants, and `lineouts_to_own_player` semantic flip | Harmonized in `stg_player_seasons` and `stg_team_seasons` |
| **Uniqueness** | Split `player_id`s across eras (4 merged) and 21 mid-season multi-team transfer rows | Merged via SQL window functions; `mart_player_seasons.row_id` tested 100% unique (16,511 Gold rows) |
| **Reliability** | Tracked stat schema grows from 29 fields (2007) to 82 fields (2027) | Era `NULL` guards verified in dbt and DQ tests |

---

## Quickstart (Public Synthetic Mode)

No proprietary Opta files are committed to this repo. A deterministic synthetic generator creates Opta-formatted JSONP feeds (with planted anomalies) so anyone can run and test the full stack in 3 commands:

```bash
python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"
.venv/bin/python -m rugby_platform.cli generate-synthetic
.venv/bin/python -m rugby_platform.cli build-all --simulate
```

Launch the 9-tab Streamlit app:

```bash
.venv/bin/streamlit run app/streamlit_app.py
```

Run lint and tests:

```bash
.venv/bin/ruff check src app tests
.venv/bin/pytest -v
```

---

## Running With Private Opta Data or Cloud Storage

Point `RUGBY_RAW_DIR` at your local raw folder or configure a private S3-compatible bucket (Cloudflare R2 / Supabase Storage / AWS S3):

```bash
RUGBY_RAW_DIR="/path/to/opta_feeds" \
RUGBY_DB_PATH="./data/warehouse/rugby_real.duckdb" \
.venv/bin/python -m rugby_platform.cli build-all --simulate
```

See [docs/CLOUD_DEPLOYMENT.md](docs/CLOUD_DEPLOYMENT.md) for the step-by-step free-tier deployment guide (private bucket + Streamlit Community Cloud + Git setup).
