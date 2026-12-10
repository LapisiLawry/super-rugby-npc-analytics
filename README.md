# Super Rugby & NPC Analytics Engineering Platform

An end-to-end rugby analytics and data engineering platform built on Opta Super Rugby and Bunnings NPC match data (50 raw feeds from 2006 to 2027; 16,348 active Gold player-seasons and 452 team-seasons across 2009 to 2026).

Raw Opta JSONP feeds are messy in practice: schemas drift from 29 to 82 fields across eras, players split across duplicate IDs and spellings, mid-season transfers create duplicate keys, Opta position labels freeze on historical positions (e.g. Damian McKenzie tagged Full Back while playing 10), and upstream feeds contain sentinel values and broken percentages. This repo turns those feeds into a Bronze/Silver/Gold DuckDB + dbt Core warehouse, an automated 8-Dimension Data Quality gate, materialized Gold analytics marts, GitHub Actions CI, and a 10-tab Streamlit app tailored for scouts, analysts, and social media editors.

---

## Architecture

```mermaid
flowchart LR
    A["Opta JSONP Feeds (Local or Private S3/R2 Bucket)"] --> B["Python Ingestion & Replay Simulator"]
    B --> C["Bronze DuckDB + Parquet (Raw Feed & Schema Log)"]
    C --> D["dbt Core Warehouse (Seeds, Macros, Silver Dedup & Gold Marts)"]
    D --> E["Materialized Gold Analytics (Ratings, Roles, NPC->SR Translation)"]
    E --> F["8-Dimension DQ Gate (SQL Audit & Anomaly Log)"]
    E --> G["10-Tab Streamlit App (Scout Dossier, PNG Studio, Similarity, DQ)"]
    F --> G
```

### Key Engineering & Analytics Capabilities

1. **Storage & Cloud Sync (`src/rugby_platform/pipeline/storage.py`)**:
   - Abstracts local folders and any S3-compatible private bucket (Cloudflare R2, Supabase S3 Storage, AWS S3, or GCS S3-interop) so proprietary Opta `.txt` feeds stay private.
2. **Bronze Ingestion & Season Replay (`ingest.py`, `opta_parser.py`)**:
   - Deduplicates overlapping Opta dumps by `(competition_id, file_year)`, supports chronological season-by-season replay (`--simulate`), and isolates empty stubs and broken pre-2009 Super Rugby feeds.
3. **dbt Core Single-Source-of-Truth Warehouse (`dbt_project/`)**:
   - `seeds/team_name_fixes.csv` + `macros/standardize_position.sql` + `macros/era_masks.sql`: single source of truth for franchise names, `Wing`/`Full Back`/`Replacement` mapping, and era `NULL` masks.
   - `int_player_identities` & `int_player_seasons_dedup`: SQL window-function entity resolution, two-team transfer merging, zero-minute squad filtering, and rate-based weakness metrics (`behind_gainline_rate`, `missed_tackle_rate`, `bad_pass_rate`, `turnover_conceded_rate`).
   - `mart_player_seasons`, `mart_player_careers`, `mart_team_seasons`: Gold tables enriched with qualified `PERCENT_RANK`, `DENSE_RANK`, `RANK`, `LAG` YoY deltas, and `ROW_NUMBER`, plus `materialize.py` writing `mart_player_ratings`, `mart_player_roles`, and `mart_npc_sr_translation`.
4. **Fluid, Body-Type & Shape Similarity (`analytics/similarity.py`, `role_profiles.py`, `translation.py`)**:
   - Solves Opta's sticky position labels with 4 comparison scopes (`Fluid Cluster` e.g. `10 + 15 Playmakers`, `Exact Role`, `Unit`, `Whole Comp`), **body-type weighting (`height_cm` + `weight_kg`)**, `Plays like (shape only)` vs `Plays like & as well as`, cross-competition matching (`NPC <-> Super Rugby`), calibrated `Match Strength` bands, empirical `"Plays like"` soft role inference, and empirical `NPC -> Super Rugby` projections built from dual-competition player-years.
5. **Built for Three Stakeholders (`app/ui/tabs/`)**:
   - **Scout Dossier (Tab 1):** 10-second Strengths / Rate-Based Watch-Outs / Closest Twins card, `+/-` Impact Rating driver breakdown with percentile, `#1` to `#3` Honours (event-count guarded, zero shared zeros), Rare 2-Stat Combo Clubs, and NPC -> Super Rugby projections.
   - **Social Card Studio (Tab 2):** 1-click **1080x1350 PNG** export for `"Shining Lights"` spotlight cards and `"Then vs Now"` split cards + verified `"First Since / Only Player"` headlines.
   - **Full Analytics Suite (Tabs 3 to 10):** Cross-Era & All-Time Similarity, Leaderboard, Rankings & Team Efficiency Gold Mart, Graph Explorer with Combo Presets, Career Trajectory & All-Time Milestones, Roles & Legends, and Data Quality & Pipeline telemetry.

---

## Directory Structure

Designed for **predictability, fast onboarding, and token-efficient AI navigation**: every Python module owns one responsibility under ~250 lines, `AGENTS.md` maps the repo on one page (with `CLAUDE.md` and `GEMINI.md` adapters and scoped `CONTEXT.md` files), and [docs/architecture-and-directory.excalidraw](docs/architecture-and-directory.excalidraw) holds the editable whiteboard.

```text
super-rugby-npc-analytics/
├── AGENTS.md, CLAUDE.md, GEMINI.md        # Navigation constitution & AI adapters
├── .github/workflows/ci.yml               # GitHub Actions CI: ruff -> synthetic build -> dbt -> pytest
├── app/
│   ├── CONTEXT.md & streamlit_app.py      # 10-tab entrypoint + materialized fast-path
│   └── ui/
│       ├── tables.py, cards.py, charts.py # Reusable tables, HTML scouting cards, radar & Venn figures
│       └── tabs/                          # 1 file per tab (10 tabs total)
├── data/                                  # .gitignore'd raw, synthetic, DuckDB, Parquet & run logs
├── dbt_project/
│   ├── CONTEXT.md, dbt_project.yml        # dbt Core config targeting DuckDB
│   ├── seeds/ & macros/                   # Single source of truth for team fixes, positions & era masks
│   └── models/{staging,intermediate,marts}/
├── docs/
│   ├── CLOUD_DEPLOYMENT.md                # Free-tier R2/Supabase + Streamlit Cloud + Git push guide
│   └── architecture-and-directory.excalidraw
├── src/rugby_platform/
│   ├── config/                            # paths.py, stats.py, weights.py
│   ├── pipeline/                          # CONTEXT.md, storage.py, opta_parser.py, ingest.py, materialize.py, synthetic*.py, dq*.py
│   ├── analytics/                         # loader, percentiles, ratings, role_profiles, archetypes, similarity, careers, insights, translation, social_cards
│   └── cli.py
├── tests/                                 # Property, storage, DQ, and warehouse pytest suite
├── Makefile, pyproject.toml, requirements.txt
└── README.md
```

---

## Real Upstream Anomalies Audited Across 50 Opta Files

| Dimension | Finding in Raw Opta Feeds | Pipeline Handling |
| :--- | :--- | :--- |
| **Timeliness / Coverage** | 15 empty stub files + 3 pre-2009 Super Rugby files with broken minutes/carries + 163 zero-minute squad rows | Logged in `bronze.raw_ingestion_log`; quarantined or filtered before Gold (`2009-2026` Gold) |
| **Validity** | 368 non-positive weights (`weight = -1`), 948 player-season rows with `tackle_height_*_percentage > 1.0`, and 4 rows with ruck effectiveness `> 1.0` | Preserved in Bronze for audit; cleaned to `NULL` and backfilled in Silver |
| **Completeness** | 540 rows missing `dob`; 5,439 rows missing `position_id`; `Replacement 3/5/7` labels | Backfilled from adjacent seasons; mapped cleanly via `standardize_position.sql` |
| **Consistency** | Mixed-case `lineouts_Lost` across 35 feed files, 8,639 legacy `offload` rows, 2,652 franchise name variants, and `lineouts_to_own_player` semantic flip | Harmonized via `team_name_fixes.csv` seed and `stg_player_seasons.sql` |
| **Uniqueness** | Split `player_id`s across eras (4 merged) and 21 mid-season multi-team transfer rows | Merged via SQL window functions; `mart_player_seasons.row_id` tested 100% unique |
| **Reliability** | Tracked stat schema grows from 29 fields (2007) to 82 fields (2027) | Era `NULL` guards verified in dbt and DQ tests |

---

## Quickstart (Public Synthetic Mode)

No proprietary Opta files are committed to this repo. A deterministic synthetic generator creates Opta-formatted JSONP feeds (with planted anomalies) so anyone can run and test the full stack in 3 commands:

```bash
python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"
.venv/bin/python -m rugby_platform.cli generate-synthetic
.venv/bin/python -m rugby_platform.cli build-all --simulate
```

Launch the 10-tab Streamlit app:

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
