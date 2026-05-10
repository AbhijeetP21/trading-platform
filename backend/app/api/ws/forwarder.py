"""Generic Redis-channel → WebSocket forwarder.

The pump pattern is identical for every per-symbol stream (ticks,
order book, etc.) — extracted here so each WS endpoint stays a
one-liner.

Backpressure: a 1s send timeout drops slow clients rather than
buffering unbounded.
"""
from __future__ import annotations

import asyncio

from fastapi import WebSocket, WebSocketDisconnect
from loguru import logger

from app.pubsub.redis_client import get_redis


async def forward_channel(websocket: WebSocket, channel: str) -> None:
    await websocket.accept()
    redis = await get_redis()
    pubsub = redis.pubsub()
    await pubsub.subscribe(channel)
    try:
        async for msg in pubsub.listen():
            if msg["type"] != "message":
                continue
            try:
                await asyncio.wait_for(
                    websocket.send_text(msg["data"]), timeout=1.0
                )
            except asyncio.TimeoutError:
                logger.warning(
                    "ws: dropped slow client | channel={c}", c=channel
                )
                break
    except WebSocketDisconnect:
        pass
    finally:
        # Always release subscriber state — leaking pubsubs eventually
        # exhausts the redis pool.
        await pubsub.unsubscribe(channel)
        await pubsub.aclose()
