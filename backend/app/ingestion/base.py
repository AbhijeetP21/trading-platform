"""Ingestion contract — the Tick schema and the IngestionClient ABC.

Tick uses `float` for prices on the wire because: (1) the ingestor's
hot path runs at 4+ ticks/s × 10 symbols and Decimal serialization is
~10× slower; (2) market prices fit comfortably inside float64
precision; (3) the storage layer converts to Decimal before insert
so DB-side arithmetic stays exact.
"""
from __future__ import annotations

import time
from abc import ABC, abstractmethod
from collections.abc import AsyncIterator

from pydantic import BaseModel, Field


class Tick(BaseModel):
    symbol: str
    ts: float = Field(..., description="Event time, epoch seconds")
    open: float
    high: float
    low: float
    close: float
    volume: int
    vwap: float
    bid: float
    ask: float
    # Stamped by the ingestor; the frontend computes (now - server_ts)
    # to display end-to-end latency.
    server_ts: float = Field(default_factory=time.time)


class IngestionClient(ABC):
    """Abstract live-tick source. Implementations: AlpacaClient, MarketSimulator."""

    @abstractmethod
    def stream(self) -> AsyncIterator[Tick]:
        """Yield ticks indefinitely. Implementations should swallow
        transient transport errors and retry; only unrecoverable failures
        should propagate."""
