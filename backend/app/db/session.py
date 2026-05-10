"""Async SQLAlchemy engine + session factory.

Sessions are short-lived (one per request) via the FastAPI dependency
in `api/deps.py`. `expire_on_commit=False` is required for async — the
default expires attributes after commit, which then triggers lazy SQL
loads on attribute access, which fails outside of an active session.
"""
from __future__ import annotations

from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import settings


engine = create_async_engine(
    settings.DATABASE_URL,
    pool_size=10,
    max_overflow=20,
    # Cheap; one fast SELECT 1 before each checkout. Protects against
    # connections killed by the DB or an intermediate proxy.
    pool_pre_ping=True,
    echo=False,
)

SessionLocal = async_sessionmaker(
    bind=engine,
    expire_on_commit=False,
    autoflush=False,
)


async def get_session() -> AsyncIterator[AsyncSession]:
    """FastAPI dependency: a session per request, closed automatically."""
    async with SessionLocal() as session:
        yield session
