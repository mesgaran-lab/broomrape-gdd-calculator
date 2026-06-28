"""GET /products endpoints."""

from __future__ import annotations

import uuid
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from hpid.api.dependencies import get_db
from hpid.api.schemas.models import HerbicideDetail, HerbicideSummary, PaginatedResponse
from hpid.database.repositories.products import ProductRepository

router = APIRouter(prefix="/products", tags=["products"])


@router.get("", response_model=PaginatedResponse)
async def list_products(
    db: Annotated[AsyncSession, Depends(get_db)],
    company_id: Optional[uuid.UUID] = Query(default=None),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
) -> PaginatedResponse:
    repo = ProductRepository(db)
    items = await repo.list_all(company_id=company_id, offset=offset, limit=limit)
    return PaginatedResponse(
        total=len(items),
        offset=offset,
        limit=limit,
        items=[HerbicideSummary.model_validate(p) for p in items],
    )


@router.get("/search", response_model=PaginatedResponse)
async def search_products(
    db: Annotated[AsyncSession, Depends(get_db)],
    q: str = Query(..., min_length=2, description="Search term"),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
) -> PaginatedResponse:
    repo = ProductRepository(db)
    items = await repo.search(q, offset=offset, limit=limit)
    return PaginatedResponse(
        total=len(items),
        offset=offset,
        limit=limit,
        items=[HerbicideSummary.model_validate(p) for p in items],
    )


@router.get("/company/{short_name}", response_model=PaginatedResponse)
async def products_by_company(
    short_name: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
) -> PaginatedResponse:
    from sqlalchemy import select
    from hpid.database.models import Company

    company_result = await db.execute(
        select(Company).where(Company.short_name == short_name)
    )
    company = company_result.scalar_one_or_none()
    if not company:
        raise HTTPException(status_code=404, detail="Company not found")

    repo = ProductRepository(db)
    items = await repo.list_all(company_id=company.company_id, offset=offset, limit=limit)
    return PaginatedResponse(
        total=len(items),
        offset=offset,
        limit=limit,
        items=[HerbicideSummary.model_validate(p) for p in items],
    )


@router.get("/hrac/{group}", response_model=list[HerbicideSummary])
async def products_by_hrac(
    group: str,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[HerbicideSummary]:
    repo = ProductRepository(db)
    items = await repo.find_by_hrac(group)
    return [HerbicideSummary.model_validate(p) for p in items]


@router.get("/crop/{crop_name}", response_model=list[HerbicideSummary])
async def products_by_crop(
    crop_name: str,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[HerbicideSummary]:
    repo = ProductRepository(db)
    items = await repo.find_by_crop(crop_name)
    return [HerbicideSummary.model_validate(p) for p in items]


@router.get("/weed/{weed_name}", response_model=list[HerbicideSummary])
async def products_by_weed(
    weed_name: str,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[HerbicideSummary]:
    repo = ProductRepository(db)
    items = await repo.find_by_weed(weed_name)
    return [HerbicideSummary.model_validate(p) for p in items]


@router.get("/ingredient/{ingredient_name}", response_model=list[HerbicideSummary])
async def products_by_ingredient(
    ingredient_name: str,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[HerbicideSummary]:
    repo = ProductRepository(db)
    items = await repo.find_by_ingredient(ingredient_name)
    return [HerbicideSummary.model_validate(p) for p in items]


@router.get("/{product_id}", response_model=HerbicideDetail)
async def get_product(
    product_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> HerbicideDetail:
    repo = ProductRepository(db)
    product = await repo.get_by_id(product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    return HerbicideDetail.model_validate(product)
