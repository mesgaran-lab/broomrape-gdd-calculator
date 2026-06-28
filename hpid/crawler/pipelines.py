"""Scrapy item pipelines."""

from __future__ import annotations

import hashlib
import logging
from pathlib import Path
from urllib.parse import urlparse

from scrapy.pipelines.files import FilesPipeline

from hpid.config import settings
from hpid.crawler.items import DocumentItem, HerbicideItem

logger = logging.getLogger(__name__)


class DocumentPipeline(FilesPipeline):
    """Download PDFs into company/product-scoped directories."""

    def file_path(self, request, response=None, info=None, *, item=None):
        company   = item.get("company_short_name", "unknown").lower().replace(" ", "_")
        product   = _slugify(item.get("product_name", "unknown"))
        doc_type  = _doc_type_to_dir(item.get("document_type", "other"))
        filename  = Path(urlparse(request.url).path).name or "document.pdf"
        return f"{company}/{product}/{doc_type}/{filename}"

    def item_completed(self, results, item, info):
        for ok, data in results:
            if ok:
                item["files"] = [data]
                local_path = data.get("path", "")
                item["local_storage_path"] = local_path
                logger.debug("Downloaded %s → %s", item.get("pdf_url"), local_path)
            else:
                logger.error("Failed to download %s: %s", item.get("pdf_url"), data)
        return item


class DatabasePipeline:
    """Persist items to PostgreSQL via synchronous SQLAlchemy."""

    def open_spider(self, spider):
        try:
            from hpid.database.connection import SyncSessionLocal
            from hpid.database.models import Company, Herbicide, Document
            self._session_factory = SyncSessionLocal
            self._Company = Company
            self._Herbicide = Herbicide
            self._Document = Document
            self._enabled = True
        except Exception as exc:
            logger.warning("DatabasePipeline disabled (no DB connection): %s", exc)
            self._enabled = False

    def process_item(self, item, spider):
        if not self._enabled:
            return item

        if isinstance(item, DocumentItem):
            self._persist_document(item)
        elif isinstance(item, HerbicideItem):
            self._persist_herbicide(item)
        return item

    def _get_or_create_company(self, session, short_name: str):
        company = (
            session.query(self._Company)
            .filter_by(short_name=short_name)
            .first()
        )
        return company

    def _persist_herbicide(self, item: HerbicideItem) -> None:
        with self._session_factory() as session:
            company = self._get_or_create_company(session, item.get("company_short_name", ""))
            if not company:
                return
            existing = (
                session.query(self._Herbicide)
                .filter_by(
                    company_id=company.company_id,
                    product_name=item["product_name"],
                )
                .first()
            )
            if not existing:
                product = self._Herbicide(
                    company_id=company.company_id,
                    product_name=item["product_name"],
                    epa_registration_number=item.get("epa_reg_number"),
                    formulation_type=item.get("formulation_type"),
                    product_url=item.get("product_url"),
                )
                session.add(product)
                session.commit()
                logger.info("New product: %s", item["product_name"])

    def _persist_document(self, item: DocumentItem) -> None:
        with self._session_factory() as session:
            company = self._get_or_create_company(session, item.get("company_short_name", ""))
            if not company:
                return
            product = (
                session.query(self._Herbicide)
                .filter_by(
                    company_id=company.company_id,
                    product_name=item.get("product_name", ""),
                )
                .first()
            )
            if not product:
                return

            pdf_url = item.get("pdf_url", "")
            existing = (
                session.query(self._Document)
                .filter_by(product_id=product.product_id, pdf_url=pdf_url)
                .first()
            )
            checksum = _sha256_file(
                settings.local_documents_root / item.get("local_storage_path", "")
            )
            if existing:
                if existing.checksum_sha256 != checksum:
                    existing.is_superseded = False
                    existing.checksum_sha256 = checksum
                    existing.extraction_status = "pending"
                    session.commit()
                    logger.info("Updated document: %s", pdf_url)
            else:
                doc = self._Document(
                    product_id=product.product_id,
                    document_type=item.get("document_type", "federal_label"),
                    document_title=item.get("document_title"),
                    pdf_url=pdf_url,
                    local_storage_path=item.get("local_storage_path"),
                    state_code=item.get("state_code"),
                    checksum_sha256=checksum,
                    extraction_status="pending",
                )
                session.add(doc)
                session.commit()
                logger.info("New document: %s", pdf_url)


# ── Helpers ──────────────────────────────────────────────────────────────────

def _slugify(text: str) -> str:
    import re
    text = text.lower().strip()
    text = re.sub(r"[^\w\s-]", "", text)
    return re.sub(r"[\s_]+", "-", text)[:80]


def _doc_type_to_dir(doc_type: str) -> str:
    mapping = {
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
    }
    return mapping.get(doc_type, "other")


def _sha256_file(path: Path) -> str | None:
    try:
        h = hashlib.sha256()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(65536), b""):
                h.update(chunk)
        return h.hexdigest()
    except (OSError, FileNotFoundError):
        return None
