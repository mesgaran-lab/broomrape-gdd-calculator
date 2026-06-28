"""GET /companies endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from hpid.api.dependencies import get_db
from hpid.api.schemas.models import CompanyOut
from hpid.database.models import Company

router = APIRouter(prefix="/companies", tags=["companies"])


@router.get("", response_model=list[CompanyOut])
async def list_companies(
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[Company]:
    result = await db.execute(
        select(Company).where(Company.is_active.is_(True)).order_by(Company.company_name)
    )
    return result.scalars().all()


@router.get("/{company_id}", response_model=CompanyOut)
async def get_company(
    company_id: str,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Company:
    from fastapi import HTTPException
    result = await db.execute(select(Company).where(Company.short_name == company_id))
    company = result.scalar_one_or_none()
    if not company:
        raise HTTPException(status_code=404, detail="Company not found")
    return company
