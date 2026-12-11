"""Command-line interface for ingestion, incremental replay, dbt build, materialization, DQ audit, and sync."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from rugby_platform.config import (
    DBT_PROJECT_DIR,
    PACKAGE_ROOT,
    get_db_path,
    get_parquet_dir,
    get_raw_dir,
    get_synthetic_dir,
)
from rugby_platform.pipeline.dq import run_data_quality_audit
from rugby_platform.pipeline.ingest import duckdb_conn, ingest_to_bronze
from rugby_platform.pipeline.jersey_history import load_jersey_history_csv, load_opta_position_ids_from_bronze
from rugby_platform.pipeline.materialize import materialize_gold_analytics
from rugby_platform.pipeline.storage import get_storage_backend
from rugby_platform.pipeline.synthetic import generate_synthetic_dataset


def run_dbt_build(db_path: Path) -> None:
    """Execute `dbt build` (seeds + models + tests) against target DuckDB and export Gold Parquet."""
    env = os.environ.copy()
    env["RUGBY_DB_PATH"] = str(Path(db_path).resolve())
    dbt_bin = Path(sys.executable).parent / "dbt"
    cmd = [str(dbt_bin) if dbt_bin.exists() else "dbt", "build", "--profiles-dir", "."]
    res = subprocess.run(cmd, cwd=str(DBT_PROJECT_DIR), env=env, check=False)
    if res.returncode != 0:
        raise RuntimeError(f"dbt build failed with exit code {res.returncode}")

    parquet_gold = get_parquet_dir() / "gold"
    parquet_gold.mkdir(parents=True, exist_ok=True)
    with duckdb_conn(db_path, read_only=True) as con:
        for table in ("mart_player_seasons", "mart_player_careers", "mart_team_seasons"):
            out_pq = (parquet_gold / f"{table}.parquet").as_posix()
            con.execute(f"COPY main.{table} TO '{out_pq}' (FORMAT PARQUET);")


def build_all(raw_dir: Path, db_path: Path, parquet_dir: Path, simulate: bool = False) -> None:
    """Run Bronze ingestion -> dbt Core Silver/Gold build -> Gold materialization -> 8-Dimension DQ audit."""
    t0 = time.monotonic()
    summary = ingest_to_bronze(
        raw_dir=raw_dir,
        db_path=db_path,
        parquet_dir=parquet_dir,
        simulate_incremental=simulate,
    )
    print(
        f"[ingest] files={summary.files_discovered} loaded={summary.files_loaded} "
        f"stubs={summary.empty_stubs} quarantined={summary.quarantined} "
        f"player_rows={summary.player_rows:,} team_rows={summary.team_rows:,}"
    )
    run_dbt_build(db_path)
    print("[dbt] Seeds, Silver & Gold models + schema tests passed.")
    mat_counts = materialize_gold_analytics(db_path=db_path, parquet_dir=parquet_dir, min_mins=300)
    print(f"[materialize] {mat_counts}")
    dq = run_data_quality_audit(db_path=db_path, parquet_dir=parquet_dir)
    print(f"[dq] 8-Dimension overall score={dq.overall_score:.2f}% ({len(dq.checks)} checks)")

    runs_dir = PACKAGE_ROOT / "data" / "runs"
    runs_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc)
    run_log = {
        "timestamp": ts.isoformat(),
        "raw_dir": str(raw_dir),
        "db_path": str(db_path),
        "simulate": simulate,
        "files_loaded": summary.files_loaded,
        "stubs": summary.empty_stubs,
        "quarantined": summary.quarantined,
        "materialized": mat_counts,
        "dq_overall_score": dq.overall_score,
        "duration_sec": round(time.monotonic() - t0, 2),
    }
    (runs_dir / f"run_{ts.strftime('%Y%m%dT%H%M%SZ')}.json").write_text(json.dumps(run_log, indent=2), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="rugby-platform")
    sub = parser.add_subparsers(dest="command", required=True)

    p_syn = sub.add_parser("generate-synthetic", help="Generate deterministic synthetic Opta JSONP files")
    p_syn.add_argument("--out-dir", type=Path, default=get_synthetic_dir())
    p_syn.add_argument("--seed", type=int, default=42)

    for cmd_name in ("ingest", "simulate", "build-all"):
        p = sub.add_parser(cmd_name)
        p.add_argument("--raw-dir", type=Path, default=get_raw_dir())
        p.add_argument("--db-path", type=Path, default=get_db_path())
        p.add_argument("--parquet-dir", type=Path, default=get_parquet_dir())
        if cmd_name == "build-all":
            p.add_argument("--simulate", action="store_true")

    p_dbt = sub.add_parser("dbt", help="Run dbt build against existing Bronze DuckDB")
    p_dbt.add_argument("--db-path", type=Path, default=get_db_path())

    p_dq = sub.add_parser("dq", help="Run 8-Dimension Data Quality audit")
    p_dq.add_argument("--db-path", type=Path, default=get_db_path())
    p_dq.add_argument("--parquet-dir", type=Path, default=get_parquet_dir())

    p_down = sub.add_parser("sync-down", help="Download raw Opta files from configured cloud storage")
    p_down.add_argument("--dest-dir", type=Path, default=get_raw_dir())

    p_up = sub.add_parser("sync-up", help="Upload Gold/Bronze Parquet marts to configured cloud storage")
    p_up.add_argument("--parquet-dir", type=Path, default=get_parquet_dir())

    p_jh = sub.add_parser("load-jerseys", help="Load match-day shirt numbers (1-23) CSV into DuckDB")
    p_jh.add_argument("--csv", type=Path, required=True)
    p_jh.add_argument("--competition", default="Super Rugby")
    p_jh.add_argument("--year", type=int, default=2026)
    p_jh.add_argument("--db-path", type=Path, default=get_db_path())

    p_soj = sub.add_parser("sync-opta-jerseys", help="Backfill historical Opta position_id rows from Bronze")
    p_soj.add_argument("--db-path", type=Path, default=get_db_path())

    args = parser.parse_args(argv)

    if args.command == "generate-synthetic":
        files = generate_synthetic_dataset(args.out_dir, seed=args.seed)
        print(f"[synthetic] generated {len(files)} Opta JSONP files in {args.out_dir}")
    elif args.command == "ingest":
        summary = ingest_to_bronze(args.raw_dir, args.db_path, args.parquet_dir, simulate_incremental=False)
        print(f"[ingest] {summary}")
    elif args.command == "simulate":
        summary = ingest_to_bronze(args.raw_dir, args.db_path, args.parquet_dir, simulate_incremental=True)
        print(f"[simulate] replayed {summary.seasons_simulated} seasons -> {summary.player_rows:,} raw rows")
    elif args.command == "dbt":
        run_dbt_build(args.db_path)
    elif args.command == "dq":
        dq = run_data_quality_audit(args.db_path, args.parquet_dir)
        print(f"[dq] overall={dq.overall_score:.2f}%")
    elif args.command == "build-all":
        build_all(args.raw_dir, args.db_path, args.parquet_dir, simulate=args.simulate)
    elif args.command == "sync-down":
        storage = get_storage_backend()
        downloaded = storage.sync_raw_to_local(args.dest_dir)
        print(f"[sync-down] synced {len(downloaded)} files to {args.dest_dir}")
    elif args.command == "sync-up":
        storage = get_storage_backend()
        uploaded = storage.upload_parquet_marts(args.parquet_dir)
        print(f"[sync-up] uploaded {uploaded} parquet artifacts")
    elif args.command == "load-jerseys":
        res = load_jersey_history_csv(args.csv, args.db_path, competition=args.competition, year=args.year)
        print(f"[load-jerseys] {res}")
    elif args.command == "sync-opta-jerseys":
        res = load_opta_position_ids_from_bronze(args.db_path)
        print(f"[sync-opta-jerseys] {res}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
