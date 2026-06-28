"""Celery tasks: crawl, extract, normalise, quality-check."""

from __future__ import annotations

import asyncio
import logging
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from celery import shared_task

from hpid.scheduler.celery_app import celery_app

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Crawl tasks
# ---------------------------------------------------------------------------

@celery_app.task(bind=True, max_retries=2, default_retry_delay=300)
def crawl_company(self, company_short_name: str) -> dict:
    """Run the Scrapy spider for a single company."""
    logger.info("Crawling: %s", company_short_name)
    try:
        result = subprocess.run(
            ["scrapy", "crawl", company_short_name, "-s", "LOG_LEVEL=INFO"],
            capture_output=True,
            text=True,
            timeout=3600,
        )
        if result.returncode != 0:
            raise RuntimeError(f"Scrapy exit {result.returncode}: {result.stderr[-500:]}")
        return {"company": company_short_name, "status": "ok", "stdout": result.stdout[-1000:]}
    except Exception as exc:
        logger.error("Crawl failed for %s: %s", company_short_name, exc)
        raise self.retry(exc=exc)


@celery_app.task
def crawl_all_companies() -> list[str]:
    """Fan-out: queue a crawl task for every active company."""
    companies = [
        "bayer", "syngenta", "corteva", "basf", "fmc",
        "valent", "upl", "nufarm", "albaugh", "adama",
        "summitagro", "atticus", "gowan", "helena", "drexel",
        "winfield", "tenkoz", "sipcam", "amvac", "loveland",
    ]
    task_ids = []
    for company in companies:
        result = crawl_company.delay(company)
        task_ids.append(result.id)
        logger.info("Queued crawl for %s → task %s", company, result.id)
    return task_ids


# ---------------------------------------------------------------------------
# Extraction tasks
# ---------------------------------------------------------------------------

@celery_app.task(bind=True, max_retries=2, default_retry_delay=120)
def extract_document(self, document_id: str) -> dict:
    """Run AI extraction on a single pending document."""
    return asyncio.get_event_loop().run_until_complete(
        _async_extract_document(document_id)
    )


async def _async_extract_document(document_id: str) -> dict:
    from hpid.database.connection import get_async_session
    from hpid.database.models import Document, ExtractionJob
    from hpid.parser.ai_extractor import AIExtractor
    from hpid.parser.pdf_extractor import extract_text
    from hpid.config import settings

    async with get_async_session() as session:
        from sqlalchemy import select

        doc_result = await session.execute(
            select(Document).where(Document.document_id == document_id)
        )
        doc = doc_result.scalar_one_or_none()
        if not doc:
            return {"status": "not_found", "document_id": document_id}

        doc.extraction_status = "processing"
        await session.commit()

        job = ExtractionJob(document_id=doc.document_id, status="processing")
        session.add(job)
        await session.commit()

        try:
            pdf_path = settings.local_documents_root / (doc.local_storage_path or "")
            extractor = AIExtractor()
            loop = asyncio.get_event_loop()
            result = await loop.run_in_executor(None, extractor.extract_from_pdf, pdf_path)

            # Persist structured data
            await _persist_extraction_result(session, doc, result)

            doc.extraction_status = "completed"
            doc.extracted_at = datetime.now(timezone.utc)
            job.status = "completed"
            job.finished_at = datetime.now(timezone.utc)
            job.raw_json = result
            await session.commit()

            return {"status": "completed", "document_id": document_id}

        except Exception as exc:
            doc.extraction_status = "failed"
            doc.extraction_error = str(exc)[:500]
            job.status = "failed"
            job.error_message = str(exc)[:500]
            job.finished_at = datetime.now(timezone.utc)
            await session.commit()
            logger.error("Extraction failed for %s: %s", document_id, exc)
            return {"status": "failed", "document_id": document_id, "error": str(exc)}


async def _persist_extraction_result(session, doc, result: dict) -> None:
    """Write extracted entities to the database."""
    from sqlalchemy import select
    from hpid.database.models import (
        ActiveIngredient, Crop, Weed,
        HerbicideActiveIngredient, HerbicideCrop, HerbicideWeed,
        HerbicideModeOfAction, UseRate, Restriction,
    )

    product_id = doc.product_id

    # Active ingredients
    for ai_data in result.get("active_ingredients", []):
        name = ai_data.get("name", "").strip()
        if not name:
            continue
        ai_result = await session.execute(
            select(ActiveIngredient).where(
                ActiveIngredient.ingredient_name.ilike(name)
            )
        )
        ai = ai_result.scalar_one_or_none()
        if not ai:
            ai = ActiveIngredient(
                ingredient_name=name,
                cas_number=ai_data.get("cas_number"),
                hrac_group=ai_data.get("hrac_group"),
                wssa_group=ai_data.get("wssa_group"),
                mode_of_action=ai_data.get("mode_of_action"),
            )
            session.add(ai)
            await session.flush()

        existing_link = await session.execute(
            select(HerbicideActiveIngredient).where(
                HerbicideActiveIngredient.product_id == product_id,
                HerbicideActiveIngredient.ingredient_id == ai.ingredient_id,
            )
        )
        if not existing_link.scalar_one_or_none():
            session.add(HerbicideActiveIngredient(
                product_id=product_id,
                ingredient_id=ai.ingredient_id,
                concentration=ai_data.get("concentration"),
                units=ai_data.get("units", "%"),
            ))

        if ai_data.get("hrac_group"):
            existing_moa = await session.execute(
                select(HerbicideModeOfAction).where(
                    HerbicideModeOfAction.product_id == product_id,
                    HerbicideModeOfAction.hrac_group == ai_data["hrac_group"],
                )
            )
            if not existing_moa.scalar_one_or_none():
                session.add(HerbicideModeOfAction(
                    product_id=product_id,
                    hrac_group=ai_data["hrac_group"],
                    wssa_group=ai_data.get("wssa_group"),
                    mode_of_action=ai_data.get("mode_of_action"),
                ))

    # Crops
    for crop_data in result.get("crops", []):
        name = crop_data.get("common_name", "").strip()
        if not name:
            continue
        crop_result = await session.execute(
            select(Crop).where(Crop.crop_name.ilike(name))
        )
        crop = crop_result.scalar_one_or_none()
        if not crop:
            crop = Crop(crop_name=name, scientific_name=crop_data.get("scientific_name"))
            session.add(crop)
            await session.flush()
        existing_link = await session.execute(
            select(HerbicideCrop).where(
                HerbicideCrop.product_id == product_id,
                HerbicideCrop.crop_id == crop.crop_id,
            )
        )
        if not existing_link.scalar_one_or_none():
            session.add(HerbicideCrop(product_id=product_id, crop_id=crop.crop_id))

    # Weeds
    for weed_data in result.get("weeds", []):
        name = weed_data.get("common_name", "").strip()
        if not name:
            continue
        weed_result = await session.execute(
            select(Weed).where(Weed.common_name.ilike(name))
        )
        weed = weed_result.scalar_one_or_none()
        if not weed:
            weed = Weed(
                common_name=name,
                scientific_name=weed_data.get("scientific_name"),
                accepted_name=weed_data.get("scientific_name"),
            )
            session.add(weed)
            await session.flush()
        existing_link = await session.execute(
            select(HerbicideWeed).where(
                HerbicideWeed.product_id == product_id,
                HerbicideWeed.weed_id == weed.weed_id,
            )
        )
        if not existing_link.scalar_one_or_none():
            session.add(HerbicideWeed(
                product_id=product_id,
                weed_id=weed.weed_id,
                control_type=weed_data.get("control_type", "control"),
            ))

    # Use rates
    for rate_data in result.get("use_rates", []):
        crop_id = None
        if rate_data.get("crop"):
            cr = await session.execute(
                select(Crop).where(Crop.crop_name.ilike(rate_data["crop"]))
            )
            crop_obj = cr.scalar_one_or_none()
            crop_id = crop_obj.crop_id if crop_obj else None

        weed_id = None
        if rate_data.get("weed"):
            wr = await session.execute(
                select(Weed).where(Weed.common_name.ilike(rate_data["weed"]))
            )
            weed_obj = wr.scalar_one_or_none()
            weed_id = weed_obj.weed_id if weed_obj else None

        session.add(UseRate(
            product_id=product_id,
            crop_id=crop_id,
            weed_id=weed_id,
            minimum_rate=rate_data.get("minimum_rate"),
            maximum_rate=rate_data.get("maximum_rate"),
            units=rate_data.get("units", "fl oz/acre"),
            application_timing=rate_data.get("application_timing"),
            carrier_volume_min=rate_data.get("carrier_volume_min"),
            carrier_volume_max=rate_data.get("carrier_volume_max"),
            adjuvant_notes=rate_data.get("adjuvant_notes"),
        ))

    # Restrictions
    for r_data in result.get("restrictions", []):
        crop_id = None
        if r_data.get("crop"):
            cr = await session.execute(
                select(Crop).where(Crop.crop_name.ilike(r_data["crop"]))
            )
            crop_obj = cr.scalar_one_or_none()
            crop_id = crop_obj.crop_id if crop_obj else None

        session.add(Restriction(
            product_id=product_id,
            restriction_type=r_data.get("type", "other"),
            crop_id=crop_id,
            restriction_text=r_data.get("text", ""),
            value_numeric=r_data.get("value_numeric"),
            value_units=r_data.get("value_units"),
        ))


@celery_app.task
def process_pending_extractions(batch_size: int = 50) -> dict:
    """Queue extraction jobs for all pending documents."""
    return asyncio.get_event_loop().run_until_complete(
        _queue_pending(batch_size)
    )


async def _queue_pending(batch_size: int) -> dict:
    from hpid.database.connection import get_async_session
    from hpid.database.repositories.documents import DocumentRepository

    async with get_async_session() as session:
        repo = DocumentRepository(session)
        pending = await repo.pending_extraction(limit=batch_size)
        task_ids = []
        for doc in pending:
            task = extract_document.delay(str(doc.document_id))
            task_ids.append(task.id)
        return {"queued": len(task_ids), "task_ids": task_ids}


# ---------------------------------------------------------------------------
# Quality checks
# ---------------------------------------------------------------------------

@celery_app.task
def run_quality_check() -> dict:
    """Detect data quality issues and log a report."""
    return asyncio.get_event_loop().run_until_complete(_async_quality_check())


async def _async_quality_check() -> dict:
    from hpid.database.connection import get_async_session
    from sqlalchemy import select, func, text
    from hpid.database.models import Herbicide, Document

    issues = {}
    async with get_async_session() as session:
        # Products with no documents
        result = await session.execute(text("""
            SELECT COUNT(*) FROM herbicides h
            WHERE NOT EXISTS (
                SELECT 1 FROM documents d WHERE d.product_id = h.product_id
            )
        """))
        issues["products_without_documents"] = result.scalar()

        # Products with no active ingredients
        result = await session.execute(text("""
            SELECT COUNT(*) FROM herbicides h
            WHERE NOT EXISTS (
                SELECT 1 FROM herbicide_active_ingredients ai
                WHERE ai.product_id = h.product_id
            )
        """))
        issues["products_without_ingredients"] = result.scalar()

        # Documents with failed extraction
        result = await session.execute(text("""
            SELECT COUNT(*) FROM documents WHERE extraction_status = 'failed'
        """))
        issues["failed_extractions"] = result.scalar()

        # Duplicate documents (same checksum, different records)
        result = await session.execute(text("""
            SELECT COUNT(*) FROM (
                SELECT checksum_sha256, COUNT(*) as cnt
                FROM documents
                WHERE checksum_sha256 IS NOT NULL
                GROUP BY checksum_sha256
                HAVING COUNT(*) > 1
            ) dups
        """))
        issues["duplicate_documents"] = result.scalar()

    logger.info("Quality check: %s", issues)
    return issues


# ---------------------------------------------------------------------------
# Taxonomy sync
# ---------------------------------------------------------------------------

@celery_app.task
def sync_taxonomy() -> dict:
    """Sync weed/crop scientific names against USDA PLANTS / GBIF."""
    return asyncio.get_event_loop().run_until_complete(_async_sync_taxonomy())


async def _async_sync_taxonomy() -> dict:
    from hpid.normalizer.taxonomy import TaxonomyNormalizer

    normalizer = TaxonomyNormalizer()
    return await normalizer.sync_all()
