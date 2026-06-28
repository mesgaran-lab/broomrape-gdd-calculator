"""GET /documents endpoints."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from hpid.api.dependencies import get_db
from hpid.api.schemas.models import DocumentOut
from hpid.database.repositories.documents import DocumentRepository

router = APIRouter(prefix="/documents", tags=["documents"])


@router.get("/{product_id}", response_model=list[DocumentOut])
async def get_product_documents(
    product_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[DocumentOut]:
    repo = DocumentRepository(db)
    docs = await repo.get_by_product(product_id)
    return [DocumentOut.model_validate(d) for d in docs]


@router.get("/doc/{document_id}", response_model=DocumentOut)
async def get_document(
    document_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> DocumentOut:
    repo = DocumentRepository(db)
    doc = await repo.get_by_id(document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    return DocumentOut.model_validate(doc)


@router.get("/doc/{document_id}/download-url")
async def get_download_url(
    document_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict:
    """Return a pre-signed download URL for the document PDF."""
    from hpid.storage.object_storage import storage

    repo = DocumentRepository(db)
    doc = await repo.get_by_id(document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    if doc.s3_key:
        url = storage().generate_presigned_url(doc.s3_key)
    elif doc.pdf_url:
        url = doc.pdf_url
    else:
        raise HTTPException(status_code=404, detail="No download URL available")

    return {"url": url, "document_id": str(document_id)}
