"""Shared pytest fixtures — uses in-memory SQLite, no PostgreSQL required."""

from __future__ import annotations

import asyncio
import os

import pytest
import pytest_asyncio

# Point settings at SQLite BEFORE any hpid modules import the engine
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
os.environ.setdefault("DATABASE_URL_SYNC", "sqlite:///:memory:")

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from hpid.database.models import Base

TEST_DB_URL = "sqlite+aiosqlite:///:memory:"


@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture(scope="session")
async def engine():
    eng = create_async_engine(TEST_DB_URL, echo=False)
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield eng
    await eng.dispose()


@pytest_asyncio.fixture
async def db_session(engine) -> AsyncGenerator[AsyncSession, None]:
    from typing import AsyncGenerator
    Session = async_sessionmaker(engine, expire_on_commit=False)
    async with Session() as session:
        yield session
        await session.rollback()


@pytest_asyncio.fixture
async def test_company(db_session: AsyncSession):
    from hpid.database.models import Company

    company = Company(
        company_name="Test Corp",
        short_name="testcorp",
        website="https://example.com",
        country="US",
    )
    db_session.add(company)
    await db_session.commit()
    await db_session.refresh(company)
    return company


@pytest_asyncio.fixture
async def test_herbicide(db_session: AsyncSession, test_company):
    from hpid.database.models import Herbicide

    product = Herbicide(
        company_id=test_company.company_id,
        product_name="TestHerbicide 4L",
        epa_registration_number="264-9999",
        formulation_type="SL",
        signal_word="CAUTION",
        use_classification="general_use",
    )
    db_session.add(product)
    await db_session.commit()
    await db_session.refresh(product)
    return product


@pytest_asyncio.fixture
async def test_document(db_session: AsyncSession, test_herbicide):
    from hpid.database.models import Document

    doc = Document(
        product_id=test_herbicide.product_id,
        document_type="federal_label",
        document_title="TestHerbicide Federal Label",
        pdf_url="https://example.com/label.pdf",
        checksum_sha256="abc123",
        extraction_status="pending",
    )
    db_session.add(doc)
    await db_session.commit()
    await db_session.refresh(doc)
    return doc


@pytest_asyncio.fixture
async def api_client(engine):
    """HTTP test client that replaces the DB dependency with SQLite."""
    from typing import AsyncGenerator, AsyncIterator

    from httpx import ASGITransport, AsyncClient
    from hpid.api.main import app
    from hpid.api.dependencies import get_db

    Session = async_sessionmaker(engine, expire_on_commit=False)

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        async with Session() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client
    app.dependency_overrides.clear()
