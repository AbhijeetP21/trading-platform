"""Loguru configuration.

Use `logger.bind(latency_ms=…)` to add structured fields to a single
record; latency events are routed through this same logger so they can
be filtered downstream by `extra.latency_ms is not None`.
"""
from __future__ import annotations

import sys

from loguru import logger

from app.core.config import settings


def configure_logging() -> None:
    """Idempotent — safe to call from tests, lifespan, and seed scripts."""
    logger.remove()
    logger.add(
        sys.stderr,
        level=settings.LOG_LEVEL,
        format=(
            "<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green> | "
            "<level>{level: <8}</level> | "
            "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> | "
            "{extra} | "
            "<level>{message}</level>"
        ),
        colorize=True,
        backtrace=True,
        # diagnose=True can leak local variable values into logs.
        diagnose=False,
    )
