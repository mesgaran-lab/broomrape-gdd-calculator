"""Standalone async PDF downloader with dedup, retry, and version tracking."""

from __future__ import annotations

import asyncio
import hashlib
import logging
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse

import httpx
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from hpid.config import settings

logger = logging.getLogger(__name__)

_HEADERS = {
    "User-Agent": settings.crawler_user_agent,
    "Accept": "application/pdf,*/*;q=0.8",
}


class PDFDownloader:
    """
    Download herbicide PDFs with:
    - SHA-256 dedup (skip if unchanged)
    - Exponential-backoff retry
    - Company/product directory layout
    """

    def __init__(self, documents_root: Optional[Path] = None) -> None:
        self.root = documents_root or settings.local_documents_root
        self.root.mkdir(parents=True, exist_ok=True)

    async def download(
        self,
        url: str,
        company: str,
        product: str,
        doc_type: str,
        existing_checksum: Optional[str] = None,
    ) -> dict:
        """
        Download a PDF and return metadata dict with:
            local_path, checksum_sha256, file_size_bytes, changed (bool)
        """
        dest_dir = self.root / company.lower() / _slugify(product) / _dir_for_type(doc_type)
        dest_dir.mkdir(parents=True, exist_ok=True)

        filename = Path(urlparse(url).path).name or "document.pdf"
        if not filename.lower().endswith(".pdf"):
            filename += ".pdf"
        dest = dest_dir / filename

        content = await self._fetch(url)
        checksum = _sha256(content)

        changed = checksum != existing_checksum
        if not changed and dest.exists():
            logger.debug("Unchanged: %s", url)
            return {
                "local_path": str(dest.relative_to(self.root)),
                "checksum_sha256": checksum,
                "file_size_bytes": dest.stat().st_size,
                "changed": False,
            }

        dest.write_bytes(content)
        logger.info("Downloaded (%s): %s → %s", "new" if not existing_checksum else "updated", url, dest)
        return {
            "local_path": str(dest.relative_to(self.root)),
            "checksum_sha256": checksum,
            "file_size_bytes": len(content),
            "changed": True,
        }

    @retry(
        retry=retry_if_exception_type((httpx.HTTPError, httpx.TransportError)),
        wait=wait_exponential(multiplier=1, min=2, max=30),
        stop=stop_after_attempt(4),
        reraise=True,
    )
    async def _fetch(self, url: str) -> bytes:
        async with httpx.AsyncClient(
            headers=_HEADERS,
            follow_redirects=True,
            timeout=settings.crawler_timeout,
            verify=True,
        ) as client:
            response = await client.get(url)
            response.raise_for_status()
            content_type = response.headers.get("content-type", "")
            if "html" in content_type.lower():
                raise ValueError(f"Expected PDF but got HTML from {url}")
            return response.content


async def batch_download(
    items: list[dict],
    concurrency: int = 4,
) -> list[dict]:
    """
    Download multiple PDFs concurrently.
    Each item dict must have: url, company, product, doc_type
    Optionally: existing_checksum
    """
    downloader = PDFDownloader()
    semaphore = asyncio.Semaphore(concurrency)
    results = []

    async def _one(item: dict) -> dict:
        async with semaphore:
            try:
                meta = await downloader.download(
                    url=item["url"],
                    company=item["company"],
                    product=item["product"],
                    doc_type=item.get("doc_type", "federal_label"),
                    existing_checksum=item.get("existing_checksum"),
                )
                meta["url"] = item["url"]
                meta["success"] = True
                return meta
            except Exception as exc:
                logger.error("Failed to download %s: %s", item["url"], exc)
                return {"url": item["url"], "success": False, "error": str(exc)}

    tasks = [_one(item) for item in items]
    results = await asyncio.gather(*tasks)
    return list(results)


# ── Helpers ──────────────────────────────────────────────────────────────────

def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _slugify(text: str) -> str:
    import re
    text = text.lower().strip()
    text = re.sub(r"[^\w\s-]", "", text)
    return re.sub(r"[\s_]+", "-", text)[:80]


def _dir_for_type(doc_type: str) -> str:
    return {
        "federal_label":        "labels",
        "state_label":          "labels",
        "supplemental_label":   "labels",
        "sln_label":            "labels",
        "sds":                  "sds",
        "technical_bulletin":   "technical",
        "product_guide":        "guides",
        "crop_guide":           "guides",
        "tank_mix_guide":       "guides",
        "stewardship":          "stewardship",
        "resistance_management": "stewardship",
    }.get(doc_type, "other")
