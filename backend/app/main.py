"""FastAPI app — entrypoint and lifespan wiring.

Subsequent commits attach REST routers, WebSocket routers, the ingestor
task, the APScheduler instance, and the alert evaluator inside this
same lifespan so cleanup is centralised.
"""
from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from loguru import logger

from app.core.config import settings
from app.core.logging import configure_logging
from app.db.session import engine


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    configure_logging()
    logger.info(
        "backend starting | mode={mode} | log_level={lvl}",
        mode=settings.INGESTION_MODE,
        lvl=settings.LOG_LEVEL,
    )
    try:
        yield
    finally:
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


@app.get("/health", tags=["meta"])
async def health() -> dict[str, str]:
    """Liveness probe — fast, no DB or Redis dependency."""
    return {"status": "ok"}
