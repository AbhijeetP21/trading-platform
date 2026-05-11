"""Alpaca Markets ingestion client.

Subscribes to the IEX feed (free tier) for the 10 configured tickers,
normalizes incoming bars + quotes into the internal Tick schema, and
yields them through the IngestionClient.stream() contract.

The free tier provides IEX-only:
  * 1-minute bars        → OHLC + volume + vwap per bar
  * NBBO quotes          → bid/ask
We combine: each bar emits a Tick, enriched with the most-recent
quote's bid/ask. Cadence is therefore once per symbol per minute —
much slower than the simulator, but real market data.

Selected only when INGESTION_MODE=alpaca and both ALPACA_KEY_ID and
ALPACA_SECRET_KEY are set. Otherwise `services.ingestion_service`
falls back to the simulator with a logged warning.
"""
from __future__ import annotations

import asyncio
import contextlib
import time
from collections.abc import AsyncIterator

from loguru import logger

from app.core.config import settings
from app.core.constants import TICKERS
from app.ingestion.base import IngestionClient, Tick


class AlpacaClient(IngestionClient):
    def __init__(self) -> None:
        # Import lazily so the rest of the codebase (and the simulator
        # path) can import this module without alpaca-py installed.
        from alpaca.data.live import StockDataStream

        # Most-recent (bid, ask) per symbol — refreshed by _on_quote.
        self._quotes: dict[str, tuple[float, float]] = {}
        # Bounded queue keeps memory predictable if the consumer ever
        # falls behind; we drop ticks rather than block the WS callback.
        self._queue: asyncio.Queue[Tick] = asyncio.Queue(maxsize=1000)

        self._stream = StockDataStream(
            api_key=settings.ALPACA_KEY_ID,
            secret_key=settings.ALPACA_SECRET_KEY,
            feed=settings.ALPACA_FEED,
        )
        # subscribe_* register async callbacks for the lifetime of the
        # stream; no return value to keep.
        self._stream.subscribe_quotes(self._on_quote, *TICKERS)
        self._stream.subscribe_bars(self._on_bar, *TICKERS)

    async def _on_quote(self, quote) -> None:  # type: ignore[no-untyped-def]
        try:
            self._quotes[quote.symbol] = (
                float(quote.bid_price),
                float(quote.ask_price),
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning("alpaca: bad quote payload | {e!r}", e=exc)

    async def _on_bar(self, bar) -> None:  # type: ignore[no-untyped-def]
        try:
            close = float(bar.close)
            bid, ask = self._quotes.get(bar.symbol, (close, close))
            vwap = float(getattr(bar, "vwap", None) or close)
            tick = Tick(
                symbol=bar.symbol,
                ts=time.time(),
                open=float(bar.open),
                high=float(bar.high),
                low=float(bar.low),
                close=close,
                volume=int(bar.volume),
                vwap=vwap,
                bid=bid,
                ask=ask,
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning("alpaca: bad bar payload | {e!r}", e=exc)
            return

        try:
            self._queue.put_nowait(tick)
        except asyncio.QueueFull:
            logger.warning(
                "alpaca: queue full, dropping tick | sym={s}", s=bar.symbol
            )

    async def stream(self) -> AsyncIterator[Tick]:
        # `_run_forever` is alpaca-py's async entry; using it from a
        # task keeps the WebSocket loop running in the background while
        # we yield from the queue.
        stream_task = asyncio.create_task(
            self._stream._run_forever(), name="alpaca_ws"
        )
        logger.info(
            "alpaca client connected | feed={f} symbols={n}",
            f=settings.ALPACA_FEED, n=len(TICKERS),
        )
        try:
            while True:
                yield await self._queue.get()
        finally:
            stream_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await stream_task
            with contextlib.suppress(Exception):
                await self._stream.close()
