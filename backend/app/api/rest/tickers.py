"""REST endpoints for tickers — list + OHLCV history."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import Literal

from fastapi import APIRouter, HTTPException, Query, status

from app.api.deps import RedisDep, SessionDep
from app.core.constants import SECTOR_MAP, TICKERS
from app.pubsub.channels import quote_cache_key
from app.repositories.tick_repo import fetch_ohlcv
from app.schemas.orderbook import OrderBook
from app.schemas.tick import OHLCVBar, TickerInfo, TickResponse
from app.services import orderbook_service

router = APIRouter(prefix="/api/tickers", tags=["tickers"])

Interval = Literal["1m", "5m", "1h", "1d"]

# Map UI intervals to Postgres INTERVAL strings. Restricted to a small
# set so the value can safely pass through the SQL CAST.
_INTERVAL_TO_BUCKET: dict[Interval, str] = {
    "1m": "1 minute",
    "5m": "5 minutes",
    "1h": "1 hour",
    "1d": "1 day",
}

# Default lookback per interval — keeps any single chart request cheap
# while still showing an interesting range.
_INTERVAL_DEFAULT_LOOKBACK: dict[Interval, timedelta] = {
    "1m": timedelta(hours=4),
    "5m": timedelta(days=1),
    "1h": timedelta(days=7),
    "1d": timedelta(days=30),
}


@router.get("", response_model=list[TickerInfo])
async def list_tickers(redis: RedisDep) -> list[TickerInfo]:
    """All tracked tickers with their latest cached quote (TTL 5s)."""
    out: list[TickerInfo] = []
    for sym in TICKERS:
        cached = await redis.get(quote_cache_key(sym))
        latest = TickResponse(**json.loads(cached)) if cached else None
        out.append(
            TickerInfo(
                symbol=sym,
                sector=SECTOR_MAP.get(sym, "Unknown"),
                latest_quote=latest,
            )
        )
    return out


@router.get("/{symbol}/history", response_model=list[OHLCVBar])
async def get_history(
    session: SessionDep,
    symbol: str,
    interval: Interval = Query("1m"),
    from_: datetime | None = Query(None, alias="from"),
    to: datetime | None = Query(None),
) -> list[OHLCVBar]:
    """OHLCV bars resampled from raw ticks via TimescaleDB time_bucket()."""
    sym = symbol.upper()
    if sym not in TICKERS:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"unknown symbol: {symbol}")

    if to is None:
        to = datetime.now(timezone.utc)
    if from_ is None:
        from_ = to - _INTERVAL_DEFAULT_LOOKBACK[interval]
    if from_ >= to:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "`from` must be earlier than `to`"
        )

    return await fetch_ohlcv(
        session, sym, _INTERVAL_TO_BUCKET[interval], from_, to
    )


@router.get("/{symbol}/orderbook", response_model=OrderBook)
async def get_orderbook(symbol: str) -> OrderBook:
    """Latest in-memory order-book snapshot.

    Returns 503 until the orderbook worker has processed at least one
    tick for the symbol — the cache fills within ~250ms of startup.
    """
    sym = symbol.upper()
    if sym not in TICKERS:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"unknown symbol: {symbol}")
    book = orderbook_service.get_book(sym)
    if book is None:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "order book not yet populated; retry shortly",
        )
    return book
