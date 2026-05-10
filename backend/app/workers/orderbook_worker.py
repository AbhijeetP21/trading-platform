"""Order-book worker — translates ticks into book snapshots.

Subscribes to all `tick:*` channels via Redis pattern subscribe, runs
each tick through `orderbook_service.update_from_tick`, and re-publishes
the snapshot on `ob:{symbol}` for WS subscribers.
"""
from __future__ import annotations

import asyncio

from loguru import logger

from app.ingestion.base import Tick
from app.pubsub import channels
from app.pubsub.redis_client import get_redis
from app.services import orderbook_service


async def run_orderbook_worker() -> None:
    redis = await get_redis()
    pubsub = redis.pubsub()
    await pubsub.psubscribe("tick:*")
    logger.info("orderbook worker started")

    try:
        async for msg in pubsub.listen():
            if msg["type"] != "pmessage":
                continue
            try:
                tick = Tick.model_validate_json(msg["data"])
            except Exception as exc:  # noqa: BLE001 — bad payload, skip
                logger.warning("orderbook: bad tick payload | {e}", e=exc)
                continue
            book = orderbook_service.update_from_tick(tick)
            await redis.publish(
                channels.orderbook_channel(tick.symbol),
                book.model_dump_json(),
            )
    except asyncio.CancelledError:
        logger.info("orderbook worker cancelled")
        await pubsub.punsubscribe("tick:*")
        await pubsub.aclose()
        raise
