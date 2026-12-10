"""Cloud & local storage abstraction for Opta raw feeds and Parquet marts.

Supports:
- Local filesystem (`LocalStorage`)
- Any S3-compatible object store (`S3CompatibleStorage`): Cloudflare R2,
  Supabase S3 Storage, AWS S3, or Google Cloud Storage S3-interop.
"""

from __future__ import annotations

import os
import shutil
from pathlib import Path
from typing import Protocol


class StorageBackend(Protocol):
    """Protocol for raw file and Parquet mart storage backends."""

    def list_raw_files(self) -> list[str]: ...

    def sync_raw_to_local(self, dest_dir: Path) -> list[Path]: ...

    def upload_parquet_marts(self, local_dir: Path) -> int: ...

    def download_parquet_marts(self, dest_dir: Path) -> int: ...


class LocalStorage:
    """Local folder storage backend."""

    def __init__(self, raw_dir: Path, parquet_dir: Path) -> None:
        self.raw_dir = Path(raw_dir)
        self.parquet_dir = Path(parquet_dir)

    def list_raw_files(self) -> list[str]:
        if not self.raw_dir.exists():
            return []
        return sorted(p.name for p in self.raw_dir.glob("opta_20[58]_*.txt"))

    def sync_raw_to_local(self, dest_dir: Path) -> list[Path]:
        dest_dir = Path(dest_dir)
        dest_dir.mkdir(parents=True, exist_ok=True)
        copied: list[Path] = []
        for fname in self.list_raw_files():
            src = self.raw_dir / fname
            dst = dest_dir / fname
            if src.resolve() != dst.resolve():
                shutil.copy2(src, dst)
            copied.append(dst)
        return copied

    def upload_parquet_marts(self, local_dir: Path) -> int:
        local_dir = Path(local_dir)
        if not local_dir.exists():
            return 0
        self.parquet_dir.mkdir(parents=True, exist_ok=True)
        count = 0
        for p in local_dir.rglob("*.parquet"):
            rel = p.relative_to(local_dir)
            dst = self.parquet_dir / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            if p.resolve() != dst.resolve():
                shutil.copy2(p, dst)
            count += 1
        return count

    def download_parquet_marts(self, dest_dir: Path) -> int:
        dest_dir = Path(dest_dir)
        if not self.parquet_dir.exists():
            return 0
        dest_dir.mkdir(parents=True, exist_ok=True)
        count = 0
        for p in self.parquet_dir.rglob("*.parquet"):
            rel = p.relative_to(self.parquet_dir)
            dst = dest_dir / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            if p.resolve() != dst.resolve():
                shutil.copy2(p, dst)
            count += 1
        return count


class S3CompatibleStorage:
    """S3-compatible cloud storage backend (R2 / Supabase / AWS S3 / GCS)."""

    def __init__(
        self,
        bucket: str,
        raw_prefix: str = "opta_raw/",
        marts_prefix: str = "marts_parquet/",
        endpoint_url: str | None = None,
        region_name: str | None = None,
    ) -> None:
        import boto3

        self.bucket = bucket
        self.raw_prefix = raw_prefix.lstrip("/")
        if self.raw_prefix and not self.raw_prefix.endswith("/"):
            self.raw_prefix += "/"
        self.marts_prefix = marts_prefix.lstrip("/")
        if self.marts_prefix and not self.marts_prefix.endswith("/"):
            self.marts_prefix += "/"

        kwargs: dict[str, str] = {}
        if endpoint_url:
            kwargs["endpoint_url"] = endpoint_url
        if region_name:
            kwargs["region_name"] = region_name
        self.client = boto3.client("s3", **kwargs)

    def _list_keys(self, prefix: str) -> list[str]:
        paginator = self.client.get_paginator("list_objects_v2")
        keys: list[str] = []
        for page in paginator.paginate(Bucket=self.bucket, Prefix=prefix):
            for obj in page.get("Contents", []):
                keys.append(obj["Key"])
        return sorted(keys)

    def list_raw_files(self) -> list[str]:
        return [
            Path(k).name
            for k in self._list_keys(self.raw_prefix)
            if Path(k).name.startswith("opta_") and k.endswith(".txt")
        ]

    def sync_raw_to_local(self, dest_dir: Path) -> list[Path]:
        dest_dir = Path(dest_dir)
        dest_dir.mkdir(parents=True, exist_ok=True)
        downloaded: list[Path] = []
        for key in self._list_keys(self.raw_prefix):
            name = Path(key).name
            if not (name.startswith("opta_") and name.endswith(".txt")):
                continue
            dst = dest_dir / name
            self.client.download_file(self.bucket, key, str(dst))
            downloaded.append(dst)
        return downloaded

    def upload_parquet_marts(self, local_dir: Path) -> int:
        local_dir = Path(local_dir)
        if not local_dir.exists():
            return 0
        count = 0
        for p in sorted(local_dir.rglob("*.parquet")):
            rel = p.relative_to(local_dir).as_posix()
            key = f"{self.marts_prefix}{rel}"
            self.client.upload_file(str(p), self.bucket, key)
            count += 1
        return count

    def download_parquet_marts(self, dest_dir: Path) -> int:
        dest_dir = Path(dest_dir)
        dest_dir.mkdir(parents=True, exist_ok=True)
        count = 0
        for key in self._list_keys(self.marts_prefix):
            if not key.endswith(".parquet"):
                continue
            rel = key[len(self.marts_prefix) :]
            dst = dest_dir / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            self.client.download_file(self.bucket, key, str(dst))
            count += 1
        return count


def get_storage_backend(raw_dir: Path | None = None, parquet_dir: Path | None = None) -> StorageBackend:
    """Resolve storage backend from environment variables."""
    from rugby_platform.config import get_parquet_dir, get_raw_dir

    backend = os.getenv("RUGBY_STORAGE_BACKEND", "local").strip().lower()
    if backend == "s3":
        bucket = os.getenv("RUGBY_BUCKET", "").strip()
        if not bucket:
            raise ValueError("RUGBY_BUCKET must be set when RUGBY_STORAGE_BACKEND=s3")
        return S3CompatibleStorage(
            bucket=bucket,
            raw_prefix=os.getenv("RUGBY_S3_PREFIX", "opta_raw/"),
            marts_prefix=os.getenv("RUGBY_S3_MARTS_PREFIX", "marts_parquet/"),
            endpoint_url=os.getenv("RUGBY_S3_ENDPOINT_URL") or None,
            region_name=os.getenv("AWS_DEFAULT_REGION", "auto"),
        )
    return LocalStorage(raw_dir or get_raw_dir(), parquet_dir or get_parquet_dir())
