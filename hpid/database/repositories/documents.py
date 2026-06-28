"""Repository: documents."""

from __future__ import annotations

import uuid
from typing import Optional, Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from hpid.database.models import Document


class DocumentRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_id(self, document_id: uuid.UUID) -> Optional[Document]:
        result = await self.session.execute(
            select(Document).where(Document.document_id == document_id)
        )
        return result.scalar_one_or_none()

    async def get_by_product(self, product_id: uuid.UUID) -> Sequence[Document]:
        result = await self.session.execute(
            select(Document)
            .where(Document.product_id == product_id)
            .order_by(Document.document_type, Document.revision_date.desc())
        )
        return result.scalars().all()

    async def find_by_checksum(self, checksum: str) -> Optional[Document]:
        result = await self.session.execute(
            select(Document).where(Document.checksum_sha256 == checksum)
        )
        return result.scalar_one_or_none()

    async def pending_extraction(self, limit: int = 100) -> Sequence[Document]:
        result = await self.session.execute(
            select(Document)
            .where(Document.extraction_status == "pending")
            .order_by(Document.created_at)
            .limit(limit)
        )
        return result.scalars().all()

    async def upsert_by_url(self, product_id: uuid.UUID, pdf_url: str, data: dict) -> Document:
        """Create or update a document by its source URL."""
        result = await self.session.execute(
            select(Document).where(
                Document.product_id == product_id,
                Document.pdf_url == pdf_url,
            )
        )
        existing = result.scalar_one_or_none()

        if existing:
            for k, v in data.items():
                if hasattr(existing, k) and v is not None:
                    setattr(existing, k, v)
            return existing

        doc = Document(product_id=product_id, pdf_url=pdf_url, **data)
        self.session.add(doc)
        await self.session.flush()
        return doc
