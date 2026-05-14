"""Generic Redis-channel → WebSocket forwarder.

The pump pattern is identical for every per-symbol stream (ticks,
order book, etc.) — extracted here so each WS endpoint stays a
one-liner.

Backpressure: a 1s send timeout drops slow clients rather than
buffering unbounded.
Capacity:    a process-wide cap (see ``limiter``) rejects new
             connections once 200 are in flight.
"""
from __future__ import annotations

import asyncio

from fastapi import WebSocket, WebSocketDisconnect, status
from loguru import logger

from app.api.ws import limiter
from app.pubsub.redis_client import get_redis


async def forward_channel(websocket: WebSocket, channel: str) -> None:
    if not limiter.acquire():
        # 1013 = "Try Again Later" — semantically right for capacity.
        await websocket.close(
            code=status.WS_1013_TRY_AGAIN_LATER,
            reason="server at WebSocket capacity",
        )
        logger.warning(
            "ws: rejected at capacity | channel={c} active={n}",
            c=channel, n=limiter.active_count(),
        )
        return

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
        # exhausts the redis pool. Same for the connection slot.
        await pubsub.unsubscribe(channel)
        await pubsub.aclose()
        limiter.release()
