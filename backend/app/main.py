"""FastAPI app — entrypoint and lifespan wiring.

The lifespan is the single owner of all background tasks (ingestor,
scheduler, alert evaluator). Each task is created on enter, cancelled
and awaited on exit — this is the only correct way to coordinate
asyncio tasks with FastAPI's startup/shutdown hooks.
"""
from __future__ import annotations

import asyncio
import contextlib
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from loguru import logger

from app.api.rest import tickers as tickers_router
from app.api.ws import ticks as ws_ticks_router
from app.core.config import settings
from app.core.logging import configure_logging
from app.db.session import engine
from app.pubsub.redis_client import close_redis
from app.services.ingestion_service import build_ingestion_client
from app.workers.ingestor import run_ingestor


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    configure_logging()
    logger.info(
        "backend starting | mode={mode} | log_level={lvl}",
        mode=settings.INGESTION_MODE,
        lvl=settings.LOG_LEVEL,
    )

    client = build_ingestion_client()
    ingestor_task = asyncio.create_task(run_ingestor(client), name="ingestor")

    try:
        yield
    finally:
        ingestor_task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await ingestor_task
        await close_redis()
        await engine.dispose()
        logger.info("backend stopped")


app = FastAPI(
    title="Real-Time Trading Analytics Platform",
    version="0.1.0",
    description=(
        "Sub-100ms trading dashboard backend: tick ingestion, OHLCV "
        "history, order book, portfolio P&L, risk metrics, alerts."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.include_router(tickers_router.router)
app.include_router(ws_ticks_router.router)


@app.get("/health", tags=["meta"])
async def health() -> dict[str, str]:
    """Liveness probe — fast, no DB or Redis dependency."""
    return {"status": "ok"}
