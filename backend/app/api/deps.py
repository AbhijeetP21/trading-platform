"""Shared FastAPI dependencies.

The Annotated[Type, Depends(...)] pattern lets endpoints declare
`session: SessionDep` in their signature and get full type-checking
without re-importing Depends in every router.
"""
from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import SessionLocal
from app.pubsub.redis_client import get_redis as _get_redis


async def get_db_session() -> AsyncIterator[AsyncSession]:
    async with SessionLocal() as session:
        yield session


async def get_redis_client() -> Redis:
    return await _get_redis()


SessionDep = Annotated[AsyncSession, Depends(get_db_session)]
RedisDep = Annotated[Redis, Depends(get_redis_client)]
