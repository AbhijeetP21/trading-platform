"""WebSocket /ws/ticks/{symbol} — live tick forwarding from Redis pub/sub.

The handler is a pump: subscribe to the per-symbol channel and forward
each message verbatim. The payload (`tick.model_dump_json()` from the
ingestor) already contains `server_ts`, so the client can compute and
display end-to-end latency.

Backpressure: a 1s timeout on send_text drops slow clients rather than
buffering unbounded — leaking subscribers and ballooning memory is the
single biggest WS production pain.
"""
from __future__ import annotations

import asyncio

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, status
from loguru import logger

from app.core.constants import TICKERS
from app.pubsub.channels import tick_channel
from app.pubsub.redis_client import get_redis

router = APIRouter()


@router.websocket("/ws/ticks/{symbol}")
async def ws_ticks(websocket: WebSocket, symbol: str) -> None:
    sym = symbol.upper()
    if sym not in TICKERS:
        await websocket.close(
            code=status.WS_1008_POLICY_VIOLATION, reason="unknown symbol"
        )
        return

    await websocket.accept()
    redis = await get_redis()
    pubsub = redis.pubsub()
    await pubsub.subscribe(tick_channel(sym))

    try:
        async for message in pubsub.listen():
            if message["type"] != "message":
                continue
            try:
                await asyncio.wait_for(
                    websocket.send_text(message["data"]), timeout=1.0
                )
            except asyncio.TimeoutError:
                logger.warning("ws_ticks: dropped slow client | sym={s}", s=sym)
                break
    except WebSocketDisconnect:
        pass
    finally:
        # Always release the redis subscriber; otherwise pubsub objects
        # accumulate and eventually exhaust the pool.
        await pubsub.unsubscribe(tick_channel(sym))
        await pubsub.aclose()
