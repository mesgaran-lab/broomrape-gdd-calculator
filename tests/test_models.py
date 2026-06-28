"""Tests: SQLAlchemy ORM models."""

from __future__ import annotations

import uuid

import pytest
import pytest_asyncio
from sqlalchemy import select

from hpid.database.models import (
    ActiveIngredient,
    Company,
    Crop,
    Document,
    Herbicide,
    HerbicideActiveIngredient,
    HerbicideCrop,
    HerbicideWeed,
    UseRate,
    Weed,
)


@pytest.mark.asyncio
async def test_company_created(db_session, test_company):
    result = await db_session.execute(
        select(Company).where(Company.company_id == test_company.company_id)
    )
    company = result.scalar_one_or_none()
    assert company is not None
    assert company.company_name == "Test Corp"
    assert company.country == "US"


@pytest.mark.asyncio
async def test_herbicide_created(db_session, test_herbicide, test_company):
    result = await db_session.execute(
        select(Herbicide).where(Herbicide.product_id == test_herbicide.product_id)
    )
    product = result.scalar_one_or_none()
    assert product is not None
    assert product.company_id == test_company.company_id
    assert product.formulation_type == "SL"
    assert product.signal_word == "CAUTION"


@pytest.mark.asyncio
async def test_document_created(db_session, test_document, test_herbicide):
    result = await db_session.execute(
        select(Document).where(Document.product_id == test_herbicide.product_id)
    )
    docs = result.scalars().all()
    assert len(docs) >= 1
    assert docs[0].document_type == "federal_label"
    assert docs[0].extraction_status == "pending"


@pytest.mark.asyncio
async def test_herbicide_active_ingredient_link(db_session, test_herbicide):
    ai = ActiveIngredient(
        ingredient_name="glyphosate-test",
        cas_number="1071-83-6",
        hrac_group="G",
        wssa_group=9,
    )
    db_session.add(ai)
    await db_session.flush()

    link = HerbicideActiveIngredient(
        product_id=test_herbicide.product_id,
        ingredient_id=ai.ingredient_id,
        concentration=41.5,
        units="%",
    )
    db_session.add(link)
    await db_session.commit()

    result = await db_session.execute(
        select(HerbicideActiveIngredient).where(
            HerbicideActiveIngredient.product_id == test_herbicide.product_id
        )
    )
    links = result.scalars().all()
    assert len(links) == 1
    assert float(links[0].concentration) == pytest.approx(41.5)


@pytest.mark.asyncio
async def test_herbicide_crop_link(db_session, test_herbicide):
    crop = Crop(crop_name="test-corn", scientific_name="Zea mays")
    db_session.add(crop)
    await db_session.flush()

    link = HerbicideCrop(product_id=test_herbicide.product_id, crop_id=crop.crop_id)
    db_session.add(link)
    await db_session.commit()

    result = await db_session.execute(
        select(HerbicideCrop).where(
            HerbicideCrop.product_id == test_herbicide.product_id
        )
    )
    links = result.scalars().all()
    assert len(links) >= 1


@pytest.mark.asyncio
async def test_herbicide_weed_link(db_session, test_herbicide):
    weed = Weed(common_name="test-palmer-amaranth", scientific_name="Amaranthus palmeri")
    db_session.add(weed)
    await db_session.flush()

    link = HerbicideWeed(
        product_id=test_herbicide.product_id,
        weed_id=weed.weed_id,
        control_type="control",
    )
    db_session.add(link)
    await db_session.commit()

    result = await db_session.execute(
        select(HerbicideWeed).where(
            HerbicideWeed.product_id == test_herbicide.product_id
        )
    )
    links = result.scalars().all()
    assert len(links) >= 1


@pytest.mark.asyncio
async def test_use_rate_created(db_session, test_herbicide):
    crop = Crop(crop_name="test-soybean-rate", scientific_name="Glycine max")
    db_session.add(crop)
    await db_session.flush()

    rate = UseRate(
        product_id=test_herbicide.product_id,
        crop_id=crop.crop_id,
        minimum_rate=16,
        maximum_rate=32,
        units="fl oz/acre",
        application_timing="postemergence",
    )
    db_session.add(rate)
    await db_session.commit()

    result = await db_session.execute(
        select(UseRate).where(UseRate.product_id == test_herbicide.product_id)
    )
    rates = result.scalars().all()
    assert len(rates) >= 1
    assert float(rates[0].maximum_rate) == 32.0
    assert rates[0].application_timing == "postemergence"
