"""Ingestion client factory — picks Alpaca or Simulator based on config.

Lives in services/ rather than ingestion/ to keep a clean boundary:
ingestion/ contains technology-specific clients, services/ owns the
"which one to use" decision.
"""
from __future__ import annotations

from loguru import logger

from app.core.config import settings
from app.ingestion.base import IngestionClient
from app.ingestion.simulator import MarketSimulator


def build_ingestion_client() -> IngestionClient:
    if settings.INGESTION_MODE == "alpaca":
        if not settings.ALPACA_KEY_ID or not settings.ALPACA_SECRET_KEY:
            logger.warning(
                "INGESTION_MODE=alpaca but ALPACA_KEY_ID/SECRET are empty "
                "— falling back to MarketSimulator"
            )
            return MarketSimulator()
        # Lazy import + lazy construction. The AlpacaClient module
        # imports alpaca-py inside __init__, so either step can raise
        # ImportError if the package isn't installed (host-side runs
        # without the full requirements set, etc.). Both paths
        # downgrade to the simulator rather than crash the lifespan.
        try:
            from app.ingestion.alpaca_client import AlpacaClient
            return AlpacaClient()
        except ImportError as exc:
            logger.warning(
                "alpaca client unavailable ({e}) — falling back to "
                "MarketSimulator", e=exc,
            )
            return MarketSimulator()
    return MarketSimulator()
