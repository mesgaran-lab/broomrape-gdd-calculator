"""Tests: object storage backend."""

from __future__ import annotations

from pathlib import Path

import pytest


def test_local_storage_upload_download(tmp_path):
    from hpid.storage.object_storage import LocalStorage

    storage = LocalStorage(root=tmp_path / "store")
    src = tmp_path / "test.pdf"
    src.write_bytes(b"%PDF-1.4 test content")

    url = storage.upload(src, "bayer/liberty-ultra/labels/label.pdf")
    assert "label.pdf" in url

    assert storage.exists("bayer/liberty-ultra/labels/label.pdf")

    dest = tmp_path / "downloaded.pdf"
    storage.download("bayer/liberty-ultra/labels/label.pdf", dest)
    assert dest.read_bytes() == src.read_bytes()


def test_local_storage_delete(tmp_path):
    from hpid.storage.object_storage import LocalStorage

    storage = LocalStorage(root=tmp_path / "store")
    src = tmp_path / "test.pdf"
    src.write_bytes(b"%PDF-1.4 test")

    storage.upload(src, "test/label.pdf")
    assert storage.exists("test/label.pdf")

    storage.delete("test/label.pdf")
    assert not storage.exists("test/label.pdf")


def test_local_storage_presigned_url(tmp_path):
    from hpid.storage.object_storage import LocalStorage

    storage = LocalStorage(root=tmp_path / "store")
    src = tmp_path / "test.pdf"
    src.write_bytes(b"%PDF-1.4")
    storage.upload(src, "test/label.pdf")

    url = storage.generate_presigned_url("test/label.pdf")
    assert url.startswith("file://")
    assert "label.pdf" in url


def test_get_storage_returns_local_by_default(monkeypatch):
    """When STORAGE_BACKEND=local, get_storage() returns LocalStorage."""
    monkeypatch.setattr("hpid.config.settings.storage_backend", "local")
    from hpid.storage.object_storage import get_storage, LocalStorage

    s = get_storage()
    assert isinstance(s, LocalStorage)
