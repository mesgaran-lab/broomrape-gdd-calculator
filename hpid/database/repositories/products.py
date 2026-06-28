"""Repository: herbicide products."""

from __future__ import annotations

import uuid
from typing import Optional, Sequence

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from hpid.database.models import (
    ActiveIngredient,
    Crop,
    Herbicide,
    HerbicideActiveIngredient,
    HerbicideCrop,
    HerbicideModeOfAction,
    HerbicideWeed,
    Weed,
)


class ProductRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_id(self, product_id: uuid.UUID) -> Optional[Herbicide]:
        result = await self.session.execute(
            select(Herbicide)
            .options(
                selectinload(Herbicide.company),
                selectinload(Herbicide.documents),
                selectinload(Herbicide.use_rates),
                selectinload(Herbicide.restrictions),
            )
            .where(Herbicide.product_id == product_id)
        )
        return result.scalar_one_or_none()

    async def list_all(
        self,
        company_id: Optional[uuid.UUID] = None,
        offset: int = 0,
        limit: int = 50,
    ) -> Sequence[Herbicide]:
        stmt = select(Herbicide).options(selectinload(Herbicide.company))
        if company_id:
            stmt = stmt.where(Herbicide.company_id == company_id)
        stmt = stmt.order_by(Herbicide.product_name).offset(offset).limit(limit)
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def search(self, query: str, offset: int = 0, limit: int = 50) -> Sequence[Herbicide]:
        stmt = (
            select(Herbicide)
            .options(selectinload(Herbicide.company))
            .where(Herbicide.product_name.ilike(f"%{query}%"))
            .order_by(Herbicide.product_name)
            .offset(offset)
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def find_by_hrac(self, hrac_group: str) -> Sequence[Herbicide]:
        stmt = (
            select(Herbicide)
            .join(HerbicideModeOfAction, Herbicide.product_id == HerbicideModeOfAction.product_id)
            .options(selectinload(Herbicide.company))
            .where(HerbicideModeOfAction.hrac_group == hrac_group.upper())
            .order_by(Herbicide.product_name)
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def find_by_crop(self, crop_name: str) -> Sequence[Herbicide]:
        stmt = (
            select(Herbicide)
            .join(HerbicideCrop, Herbicide.product_id == HerbicideCrop.product_id)
            .join(Crop, HerbicideCrop.crop_id == Crop.crop_id)
            .options(selectinload(Herbicide.company))
            .where(func.lower(Crop.crop_name).contains(crop_name.lower()))
            .order_by(Herbicide.product_name)
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def find_by_weed(self, weed_name: str) -> Sequence[Herbicide]:
        stmt = (
            select(Herbicide)
            .join(HerbicideWeed, Herbicide.product_id == HerbicideWeed.product_id)
            .join(Weed, HerbicideWeed.weed_id == Weed.weed_id)
            .options(selectinload(Herbicide.company))
            .where(
                func.lower(Weed.common_name).contains(weed_name.lower())
                | func.lower(Weed.scientific_name).contains(weed_name.lower())
            )
            .order_by(Herbicide.product_name)
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def find_by_ingredient(self, ingredient_name: str) -> Sequence[Herbicide]:
        stmt = (
            select(Herbicide)
            .join(HerbicideActiveIngredient, Herbicide.product_id == HerbicideActiveIngredient.product_id)
            .join(ActiveIngredient, HerbicideActiveIngredient.ingredient_id == ActiveIngredient.ingredient_id)
            .options(selectinload(Herbicide.company))
            .where(func.lower(ActiveIngredient.ingredient_name).contains(ingredient_name.lower()))
            .order_by(Herbicide.product_name)
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def upsert(self, data: dict) -> Herbicide:
        """Create or update a herbicide product by EPA registration number."""
        epa = data.get("epa_registration_number")
        existing = None
        if epa:
            result = await self.session.execute(
                select(Herbicide).where(Herbicide.epa_registration_number == epa)
            )
            existing = result.scalar_one_or_none()

        if existing:
            for k, v in data.items():
                if hasattr(existing, k) and v is not None:
                    setattr(existing, k, v)
            return existing

        product = Herbicide(**data)
        self.session.add(product)
        await self.session.flush()
        return product
