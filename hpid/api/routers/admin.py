"""Admin endpoints: trigger crawls, run quality checks."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Annotated, Optional

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from hpid.api.dependencies import get_db
from hpid.api.schemas.models import CrawlTriggerRequest, QualityReportOut

router = APIRouter(prefix="/admin", tags=["admin"])


@router.post("/crawl")
async def trigger_crawl(body: CrawlTriggerRequest) -> dict:
    """Enqueue a crawl via Celery."""
    try:
        from hpid.scheduler.tasks import crawl_company, crawl_all_companies

        if body.company:
            task = crawl_company.delay(body.company)
            return {"status": "queued", "task_id": task.id, "company": body.company}
        else:
            task_ids = crawl_all_companies.delay()
            return {"status": "queued", "message": "All companies queued"}
    except Exception as exc:
        return {"status": "error", "detail": str(exc)}


@router.post("/extract")
async def trigger_extraction(document_id: Optional[str] = None) -> dict:
    """Enqueue extraction for a single document or all pending documents."""
    try:
        from hpid.scheduler.tasks import extract_document, process_pending_extractions

        if document_id:
            task = extract_document.delay(document_id)
            return {"status": "queued", "task_id": task.id}
        else:
            result = process_pending_extractions.delay()
            return {"status": "queued", "task_id": result.id}
    except Exception as exc:
        return {"status": "error", "detail": str(exc)}


@router.get("/quality", response_model=QualityReportOut)
async def quality_report(
    db: Annotated[AsyncSession, Depends(get_db)],
) -> QualityReportOut:
    """Run inline quality check (sync, not via Celery)."""
    from sqlalchemy import text

    issues: dict = {}
    for query_name, query in [
        ("products_without_documents", """
            SELECT COUNT(*) FROM herbicides h
            WHERE NOT EXISTS (SELECT 1 FROM documents d WHERE d.product_id = h.product_id)
        """),
        ("products_without_ingredients", """
            SELECT COUNT(*) FROM herbicides h
            WHERE NOT EXISTS (SELECT 1 FROM herbicide_active_ingredients ai WHERE ai.product_id = h.product_id)
        """),
        ("failed_extractions", """
            SELECT COUNT(*) FROM documents WHERE extraction_status = 'failed'
        """),
        ("duplicate_documents", """
            SELECT COUNT(*) FROM (
                SELECT checksum_sha256 FROM documents
                WHERE checksum_sha256 IS NOT NULL
                GROUP BY checksum_sha256 HAVING COUNT(*) > 1
            ) x
        """),
    ]:
        try:
            result = await db.execute(text(query))
            issues[query_name] = result.scalar() or 0
        except Exception:
            issues[query_name] = -1

    return QualityReportOut(**issues, generated_at=datetime.now(timezone.utc))
