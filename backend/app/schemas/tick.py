"""Pydantic v2 response schemas for tick / OHLCV endpoints."""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class TickResponse(BaseModel):
    """Latest tick exposed via REST or WebSocket."""

    model_config = ConfigDict(extra="ignore")

    symbol: str
    ts: float
    open: float
    high: float
    low: float
    close: float
    volume: int
    vwap: float
    bid: float
    ask: float
    server_ts: float


class OHLCVBar(BaseModel):
    """One resampled bar from time_bucket()."""

    ts: float
    open: float
    high: float
    low: float
    close: float
    volume: int
    vwap: float


class TickerInfo(BaseModel):
    """Watchlist entry — symbol metadata + latest cached quote."""

    symbol: str
    sector: str
    latest_quote: TickResponse | None = None
