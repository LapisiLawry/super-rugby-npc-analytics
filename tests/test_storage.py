"""Tests for LocalStorage and mocked S3CompatibleStorage."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

from rugby_platform.pipeline.storage import LocalStorage, S3CompatibleStorage


def test_local_storage_sync_and_parquet_roundtrip(tmp_path: Path) -> None:
    raw_src = tmp_path / "raw_src"
    raw_src.mkdir()
    (raw_src / "opta_205_2026.txt").write_text("ru4_205_2026({})", encoding="utf-8")
    (raw_src / "ignore.txt").write_text("ignored", encoding="utf-8")

    pq_remote = tmp_path / "pq_remote"
    storage = LocalStorage(raw_src, pq_remote)
    assert storage.list_raw_files() == ["opta_205_2026.txt"]

    raw_dst = tmp_path / "raw_dst"
    copied = storage.sync_raw_to_local(raw_dst)
    assert len(copied) == 1
    assert (raw_dst / "opta_205_2026.txt").exists()

    pq_local = tmp_path / "pq_local" / "gold"
    pq_local.mkdir(parents=True)
    (pq_local / "mart.parquet").write_bytes(b"PAR1")
    assert storage.upload_parquet_marts(tmp_path / "pq_local") == 1
    assert (pq_remote / "gold" / "mart.parquet").exists()

    pq_dl = tmp_path / "pq_dl"
    assert storage.download_parquet_marts(pq_dl) == 1
    assert (pq_dl / "gold" / "mart.parquet").exists()


def test_s3_compatible_storage_filtering(monkeypatch, tmp_path: Path) -> None:
    mock_client = MagicMock()
    paginator = MagicMock()
    paginator.paginate.return_value = [
        {"Contents": [{"Key": "opta_raw/opta_205_2026.txt"}, {"Key": "opta_raw/notes.md"}]}
    ]
    mock_client.get_paginator.return_value = paginator
    monkeypatch.setattr("boto3.client", lambda *a, **kw: mock_client)

    s3 = S3CompatibleStorage(bucket="test-bucket", endpoint_url="https://r2.example.com")
    assert s3.list_raw_files() == ["opta_205_2026.txt"]
    downloaded = s3.sync_raw_to_local(tmp_path)
    assert len(downloaded) == 1
    mock_client.download_file.assert_called_once()
