"""FastAPI dependency injection."""

from __future__ import annotations

from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    from hpid.database.connection import _get_async_session_factory
    factory = _get_async_session_factory()
    async with factory() as session:
        yield session
