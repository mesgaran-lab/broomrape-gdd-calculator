"""
Object storage abstraction.

Supports:
  - local:  serve from LOCAL_DOCUMENTS_ROOT (default, zero-config)
  - s3:     AWS S3
  - r2:     Cloudflare R2 (S3-compatible endpoint)

Configure via environment variables:
    STORAGE_BACKEND=s3
    S3_BUCKET=hpid-documents
    S3_REGION=us-east-1
    AWS_ACCESS_KEY_ID=...
    AWS_SECRET_ACCESS_KEY=...

For R2 also set:
    S3_ENDPOINT_URL=https://<account_id>.r2.cloudflarestorage.com
"""

from __future__ import annotations

import logging
import shutil
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Optional

from hpid.config import settings

logger = logging.getLogger(__name__)


class StorageBackend(ABC):
    @abstractmethod
    def upload(self, local_path: Path, key: str, content_type: str = "application/pdf") -> str:
        """Upload file and return public/signed URL."""

    @abstractmethod
    def download(self, key: str, dest: Path) -> None:
        """Download object to local path."""

    @abstractmethod
    def exists(self, key: str) -> bool:
        """Return True if key exists in storage."""

    @abstractmethod
    def delete(self, key: str) -> None:
        """Delete object."""

    @abstractmethod
    def generate_presigned_url(self, key: str, expires_in: int = 3600) -> str:
        """Return a pre-signed (temporary) download URL."""


# ---------------------------------------------------------------------------
# Local filesystem backend
# ---------------------------------------------------------------------------

class LocalStorage(StorageBackend):
    def __init__(self, root: Optional[Path] = None) -> None:
        self.root = root or settings.local_documents_root
        self.root.mkdir(parents=True, exist_ok=True)

    def upload(self, local_path: Path, key: str, content_type: str = "application/pdf") -> str:
        dest = self.root / key
        dest.parent.mkdir(parents=True, exist_ok=True)
        if local_path != dest:
            shutil.copy2(local_path, dest)
        return f"file://{dest}"

    def download(self, key: str, dest: Path) -> None:
        src = self.root / key
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dest)

    def exists(self, key: str) -> bool:
        return (self.root / key).exists()

    def delete(self, key: str) -> None:
        p = self.root / key
        if p.exists():
            p.unlink()

    def generate_presigned_url(self, key: str, expires_in: int = 3600) -> str:
        return f"file://{self.root / key}"


# ---------------------------------------------------------------------------
# S3 / R2 backend
# ---------------------------------------------------------------------------

class S3Storage(StorageBackend):
    def __init__(self) -> None:
        import boto3

        kwargs: dict = {
            "region_name": settings.s3_region,
        }
        if settings.s3_endpoint_url:
            kwargs["endpoint_url"] = settings.s3_endpoint_url
        if settings.aws_access_key_id:
            kwargs["aws_access_key_id"] = settings.aws_access_key_id
        if settings.aws_secret_access_key:
            kwargs["aws_secret_access_key"] = settings.aws_secret_access_key

        self.client = boto3.client("s3", **kwargs)
        self.bucket = settings.s3_bucket
        self._ensure_bucket()

    def _ensure_bucket(self) -> None:
        try:
            self.client.head_bucket(Bucket=self.bucket)
        except Exception:
            try:
                self.client.create_bucket(Bucket=self.bucket)
                logger.info("Created S3 bucket: %s", self.bucket)
            except Exception as exc:
                logger.warning("Could not create bucket %s: %s", self.bucket, exc)

    def upload(self, local_path: Path, key: str, content_type: str = "application/pdf") -> str:
        self.client.upload_file(
            str(local_path),
            self.bucket,
            key,
            ExtraArgs={"ContentType": content_type},
        )
        logger.debug("Uploaded s3://%s/%s", self.bucket, key)
        return f"s3://{self.bucket}/{key}"

    def download(self, key: str, dest: Path) -> None:
        dest.parent.mkdir(parents=True, exist_ok=True)
        self.client.download_file(self.bucket, key, str(dest))

    def exists(self, key: str) -> bool:
        try:
            self.client.head_object(Bucket=self.bucket, Key=key)
            return True
        except Exception:
            return False

    def delete(self, key: str) -> None:
        self.client.delete_object(Bucket=self.bucket, Key=key)

    def generate_presigned_url(self, key: str, expires_in: int = 3600) -> str:
        return self.client.generate_presigned_url(
            "get_object",
            Params={"Bucket": self.bucket, "Key": key},
            ExpiresIn=expires_in,
        )


# ---------------------------------------------------------------------------
# Factory
# ---------------------------------------------------------------------------

def get_storage() -> StorageBackend:
    backend = settings.storage_backend.lower()
    if backend in ("s3", "r2"):
        return S3Storage()
    return LocalStorage()


# Module-level singleton
_storage: Optional[StorageBackend] = None


def storage() -> StorageBackend:
    global _storage
    if _storage is None:
        _storage = get_storage()
    return _storage
