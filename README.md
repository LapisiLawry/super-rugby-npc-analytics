# Super Rugby & NPC Analytics Engineering Platform

An end-to-end rugby analytics and data engineering platform built over public Super Rugby and Bunnings NPC match statistics sourced from **New Zealand Provincial Rugby**, **Super Rugby**, and **RugbyPass** (50 seasonal feeds from 2006 to 2027; 16,348 active Gold player-seasons and 452 team-seasons across 2009 to 2026), presented through **The Silver Fern Almanac** 11-tab Streamlit application.

Upstream match feeds are messy in practice: schemas drift from 29 to 82 fields across eras, players split across duplicate IDs and spellings, mid-season transfers create duplicate keys, Opta position labels freeze on historical positions (e.g. Damian McKenzie tagged Full Back while playing 10), physical biometrics drift across seasons, and raw records contain sentinel values and broken percentages. This repo turns those feeds into a Bronze/Silver/Gold DuckDB + dbt Core warehouse, an automated 8-Dimension Data Quality gate, ground-truth match-day jersey tracking, materialized Gold analytics marts, GitHub Actions CI, and an editorial 11-tab Streamlit app tailored for scouts, analysts, and social media editors.

<p align="center">
  <img src="docs/screenshots/02_ones_to_watch_xv_sr_prop.jpg" alt="The Silver Fern Almanac: Ones To Watch XV Pitch Map and Scout Spotlight Card" width="100%" />
</p>

---

## Architecture

```mermaid
flowchart LR
    A["Opta Feeds + Match-Day Lineups"] --> B["Python Ingestion, Biometrics & Replay"]
    B --> C["Bronze DuckDB + Parquet (Raw Feed & Schema Log)"]
    C --> D["dbt Core Warehouse (Seeds, Macros, Silver Dedup & Gold Marts)"]
    D --> E["Materialized Gold Analytics (OVR, Roles, Status Tiers, NPC->SR)"]
    E --> F["8-Dimension DQ Gate (SQL Audit & Anomaly Log)"]
    E --> G["11-Tab Silver Fern Almanac App (Scout, Compare, Rankings, Data Engine)"]
    F --> G
```

### Key Engineering & Analytics Capabilities

1. **Storage & Cloud Sync (`src/rugby_platform/pipeline/storage.py`)**:
   - Abstracts local folders and any S3-compatible private bucket (Cloudflare R2, Supabase S3 Storage, AWS S3, or GCS S3-interop) so proprietary Opta `.txt` feeds stay private.
2. **Bronze Ingestion, Season Replay & Biometric Reconciliation (`ingest.py`, `opta_parser.py`)**:
   - Deduplicates overlapping Opta dumps by `(competition_id, file_year)`, supports chronological season-by-season replay (`--simulate`), reconciles conflicting height/weight records across a player's career (`biometrics_reconciled`), and isolates empty stubs and broken pre-2009 Super Rugby feeds.
3. **dbt Core Single-Source-of-Truth Warehouse (`dbt_project/`)**:
   - `seeds/{team_name_fixes,player_dob_overrides}.csv` + `macros/standardize_position.sql` + `macros/era_masks.sql`: single source of truth for franchise names, DOB corrections, `Wing`/`Full Back`/`Replacement` mapping, and era `NULL` masks.
   - `int_player_identities` & `int_player_seasons_dedup`: SQL window-function entity resolution, two-team transfer merging, zero-minute squad filtering, and rate-based weakness metrics (`behind_gainline_rate`, `missed_tackle_rate`, `bad_pass_rate`, `turnover_conceded_rate`).
   - `mart_player_seasons`, `mart_player_careers`, `mart_team_seasons`: Gold tables enriched with qualified `PERCENT_RANK`, `DENSE_RANK`, `RANK`, `LAG` YoY deltas, and `ROW_NUMBER`, plus `materialize.py` writing `mart_player_ratings`, `mart_player_roles`, and `mart_npc_sr_translation`.
4. **Match-Day Jersey Lineup History (`pipeline/jersey_history.py`, `analytics/otw.py`)**:
   - Combines compiled Super Rugby 2025-2026 match-day starting lineups (`match_lineups`) with historical Bronze Opta `position_id` shirts (`opta_ru4`) into `main.player_jersey_history`, driving exact `1-15` positional filtering across `Ones To Watch XV`, `Statistical Freaks XV`, `Rankings & Leaders`, `Team & Franchise Hub`, and `Social Card Studio`.
5. **Dual Rating System, Status Tiers & Empirical Playstyles (`ratings.py`, `status_tiers.py`, `similarity.py`, `translation.py`)**:
   - Combines **Sports OVR** (55-99 familiar scale) alongside **All-Time Competition Position %ile** and the **50-centered Impact Index + Per-80 Rating** so rotation players and high-impact specialists are judged fairly.
   - Assigns transparent multi-signal youth scouting tiers (**Prodigy**, **Rising Star**, **U24 Diamond Prospect**, **One To Watch**) and seasonal outlier tags (**Statistical Freak**, **Phenom**, **Apex**, **Sovereign**).
   - Solves Opta's sticky position labels with `Fluid Cluster` comparisons (`10 + 15 Playmakers`, `Back Three`), body-type frame weighting, `Plays like (shape only)` vs `Plays like & as well as`, cross-competition matching (`NPC <-> Super Rugby`), and empirical `NPC -> Super Rugby` projections built from dual-competition player-years.
6. **11-Tab Silver Fern Almanac (`app/streamlit_app.py`, `app/ui/tabs/`)**:
   - **Scout (4):** `Scout Dossier` (10-second Strength/Watch-Out/Twin card, `#1` honours, Rare 2-Stat Combos, tabbed Scouting/Radar/Projection/Stats), interactive `Ones To Watch XV` pitch map, `Statistical Freaks XV` pitch map, and 5-template `Social Card Studio` (1080x1350 Portrait & 1080x1920 Story PNG export with `Pub Debate` custom matchups and jersey/stat Top-5s).
   - **Compare (2):** Unified `Similarity Engine` (`Season Match` & `Full Career` modes with `Tune Engine` popover, same-age toggle, clickable mirrored club radars, and 1-click Social Studio export) and `Roles & Legends` (all-position playstyle explorer + 12 iconic Legend blueprints from Hookers to Fullbacks).
   - **Rankings (4):** Unified `Rankings & Leaders` (Player OVR rankings + club-coloured Top-10 Stat Leaders chart), `Team & Franchise Hub` (Team Identity Quadrant, MVP/Top U24 Spotlight, and Starting XV from lineup data), `Graph Explorer` (rugby combo presets + 3-circle Venn), and `Career Trajectory` (OVR/Per-80/percentile age curves with 2nd-player overlay & career milestones).
   - **Data Engine (1):** `Data Quality & Pipeline` (Medallion lineage summary, Biometric & Jersey telemetry, 8-Dimension DQ scorecard, schema evolution, and anomaly explorer).

---

## Directory Structure

Designed for **predictability, fast onboarding, and token-efficient AI navigation**: every Python module owns one responsibility under 280 lines, `AGENTS.md` maps the repo on one page (with `CLAUDE.md` and `GEMINI.md` adapters and scoped `CONTEXT.md` files), and [docs/architecture-and-directory.excalidraw](docs/architecture-and-directory.excalidraw) holds the editable whiteboard.

```text
super-rugby-npc-analytics/
├── AGENTS.md, CLAUDE.md, GEMINI.md        # Navigation constitution & AI adapters
├── .github/workflows/ci.yml               # GitHub Actions CI: ruff -> synthetic build -> dbt -> pytest
├── app/
│   ├── CONTEXT.md & streamlit_app.py      # 11-tab Silver Fern Almanac shell + materialized fast-path
│   └── ui/
│       ├── theme.py, masthead.py, tables.py, cards.py, charts.py, otw_card.py, status_badges.py
│       └── tabs/                          # 1 file per tab across 4 nav groups
├── data/                                  # .gitignore'd raw, synthetic, DuckDB, Parquet & run logs
├── dbt_project/
│   ├── CONTEXT.md, dbt_project.yml        # dbt Core config targeting DuckDB
│   ├── seeds/ & macros/                   # Single source of truth for team fixes, DOB overrides, positions & era masks
│   └── models/{staging,intermediate,marts}/
├── docs/
│   ├── CLOUD_DEPLOYMENT.md                # Free-tier R2/Supabase + Streamlit Cloud + Git push guide
│   └── architecture-and-directory.excalidraw
├── src/rugby_platform/
│   ├── config/                            # paths.py, stats.py, weights.py (12 all-position Legend blueprints)
│   ├── pipeline/                          # storage, opta_parser, ingest, jersey_history, materialize, synthetic, dq
│   ├── analytics/                         # loader, percentiles, ratings, role_profiles, status_tiers, otw, freaks, archetypes, similarity, careers, insights, translation, social_cards
│   └── cli.py
├── tests/                                 # Property, storage, DQ, warehouse, and UI theme pytest suite
├── Makefile, pyproject.toml, requirements.txt
└── README.md
```

---

## Real Upstream Anomalies Audited Across 50 Opta Files

| Dimension | Finding in Raw Opta Feeds | Pipeline Handling |
| :--- | :--- | :--- |
| **Timeliness / Coverage** | 15 empty stub files + 3 pre-2009 Super Rugby files with broken minutes/carries + 163 zero-minute squad rows | Logged in `bronze.raw_ingestion_log`; quarantined or filtered before Gold (`2009-2026` Gold) |
| **Validity** | 368 non-positive weights (`weight = -1`), 948 player-season rows with `tackle_height_*_percentage > 1.0`, and 4 rows with ruck effectiveness `> 1.0` | Preserved in Bronze for audit; cleaned to `NULL` and reconciled in Silver |
| **Completeness** | 540 rows missing `dob`; 5,439 rows missing `position_id`; `Replacement 3/5/7` labels | Backfilled via `player_dob_overrides.csv`, adjacent seasons, and `standardize_position.sql` |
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

Launch the Silver Fern Almanac Streamlit app:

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

Optionally enrich `main.player_jersey_history` with compiled match-day lineups and Bronze Opta shirt numbers:

```bash
.venv/bin/python -m rugby_platform.cli load-jerseys --csv /path/to/lineups.csv --competition "Super Rugby" --year 2026 --db ./data/warehouse/rugby_real.duckdb
.venv/bin/python -m rugby_platform.cli sync-opta-jerseys --db ./data/warehouse/rugby_real.duckdb
```

See [docs/CLOUD_DEPLOYMENT.md](docs/CLOUD_DEPLOYMENT.md) for the step-by-step free-tier deployment guide (private bucket + Streamlit Community Cloud + Git setup).

---

## App Preview & Gallery

<table>
  <tr>
    <td width="50%">
      <strong>Scout Dossier: 10-Second Summary & Fluid Twins</strong><br />
      <img src="docs/screenshots/01_scout_dossier_summary.jpg" alt="Scout Dossier 10-Second Summary and Twins" width="100%" />
    </td>
    <td width="50%">
      <strong>Team & Franchise Hub: Identity Quadrant & Squad Snapshot</strong><br />
      <img src="docs/screenshots/03_team_identity_quadrant.png" alt="Team and Franchise Identity Quadrant" width="100%" />
    </td>
  </tr>
</table>

<details>
<summary><strong>1. Scout Dossier Walkthrough (4 views: Masthead, Dual OVR Card, Scouting Report, Comparison Radar)</strong></summary>
<br />

| 10-Second Scout Summary & Fluid Twins | Dual Sports OVR + Impact Index & Archive Records |
| :---: | :---: |
| ![Scout Summary](docs/screenshots/01_scout_dossier_summary.jpg) | ![Sports OVR and Archive Records](docs/screenshots/01_scout_dossier_rating_records.png) |

| Full Scouting Report Ledger | Club-Coloured Radar & Twin Overlay |
| :---: | :---: |
| ![Scouting Report](docs/screenshots/01_scout_dossier_report.png) | ![Radar and Twins](docs/screenshots/01_scout_dossier_radar.jpg) |

</details>

<details>
<summary><strong>2. Ones To Watch XV Pitch Explorer (3 views: Super Rugby Starter, NPC Phenom, U24 Diamond Prospect)</strong></summary>
<br />

| Super Rugby 2026 #1 Loosehead Prop + Lineups | NPC 2026 #1 Phenom & Statistical Freak | NPC 2026 #15 Full Back U24 Diamond Prospect |
| :---: | :---: | :---: |
| ![OTW XV Super Rugby](docs/screenshots/02_ones_to_watch_xv_sr_prop.jpg) | ![OTW XV NPC Phenom](docs/screenshots/02_ones_to_watch_xv_npc_phenom.jpg) | ![OTW XV NPC Diamond Prospect](docs/screenshots/02_ones_to_watch_xv_npc_fb.jpg) |

</details>

<details>
<summary><strong>3. Social Card Studio: All 5 Almanac 1080x1350 PNG Templates</strong></summary>
<br />

| 1. Spotlight (The Hook) | 2. Breakout (YoY Progression) | 3. Only One (Rare Combo Outlier) |
| :---: | :---: | :---: |
| ![Social Card Spotlight](docs/screenshots/04_social_card_spotlight.jpg) | ![Social Card Breakout](docs/screenshots/04_social_card_breakout.jpg) | ![Social Card Only One](docs/screenshots/04_social_card_only_one.jpg) |

| 4. Then vs Now (Twin / Pub Debate) | 5. Top 5 Positional Leaderboard |
| :---: | :---: |
| ![Social Card Then vs Now](docs/screenshots/04_social_card_then_vs_now.jpg) | ![Social Card Top 5](docs/screenshots/04_social_card_top5.jpg) |

</details>

## Data Attribution & Licensing

- **Match & Lineup Data Sources:** Public seasonal match statistics and match-day team sheets sourced from **New Zealand Provincial Rugby (Bunnings NPC)**, **Super Rugby**, and **RugbyPass**. No third-party raw data files are redistributed in this repository; public clone/CI runs use the built-in synthetic generator.
- **Code License:** [MIT License](LICENSE) (c) 2026 Jasper Lawry.
