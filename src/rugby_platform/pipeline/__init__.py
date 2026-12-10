"""Data engineering pipeline modules (storage, Opta parsing, Bronze ingestion, DQ, synthetic)."""

from rugby_platform.pipeline.dq import DQReport, run_data_quality_audit
from rugby_platform.pipeline.ingest import IngestSummary, duckdb_conn, ingest_to_bronze
from rugby_platform.pipeline.opta_parser import pick_opta_files, read_opta_payload
from rugby_platform.pipeline.storage import LocalStorage, S3CompatibleStorage, get_storage_backend
from rugby_platform.pipeline.synthetic import generate_synthetic_dataset

__all__ = [
    "DQReport",
    "IngestSummary",
    "LocalStorage",
    "S3CompatibleStorage",
    "duckdb_conn",
    "generate_synthetic_dataset",
    "get_storage_backend",
    "ingest_to_bronze",
    "pick_opta_files",
    "read_opta_payload",
    "run_data_quality_audit",
]
