# Pipeline Context Contract

- **Inputs:** Opta JSONP dumps (`opta_20[58]_*.txt`) from local folder or private S3/R2 bucket (`storage.py`).
- **Process:** Parse raw feeds into `bronze.*` (`ingest.py`, `opta_parser.py`) preserving vendor errors, materialize `mart_player_ratings`, `mart_player_roles`, and `mart_npc_sr_translation` (`materialize.py`), then audit 8 quality dimensions (`dq.py`, `dq_checks.py`).
- **Outputs:** DuckDB tables (`bronze.*`, `main.mart_*`, `dq.*`), Parquet snapshots (`data/parquet/`), `dq_report.json`, and run logs (`data/runs/`).
