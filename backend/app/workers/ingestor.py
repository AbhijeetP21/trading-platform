"""Ingestor — drives an IngestionClient, persists, caches, publishes.

Order of operations is deliberate: publish-first so subscriber latency
is minimised; DB writes are buffered and amortised.

If we ever needed horizontal scaling, the move is to shard symbols
across N worker tasks each with its own session pool.
"""
from __future__ import annotations

import asyncio
import time

from loguru import logger

from app.db.session import SessionLocal
from app.ingestion.base import IngestionClient, Tick
from app.pubsub import channels
from app.pubsub.redis_client import get_redis
from app.repositories.tick_repo import insert_ticks


# Bigger batches amortise DB round-trips; smaller batches lower jitter.
# 50 / 0.5s strikes a balance at our tick rate (~40 ticks/s aggregate).
_BATCH_SIZE = 50
_BATCH_INTERVAL = 0.5


async def run_ingestor(client: IngestionClient) -> None:
    """Forever-loop. Cancellation-safe — flushes pending buffer on cancel."""
    redis = await get_redis()
    buffer: list[Tick] = []
    last_flush = time.monotonic()
    sample_n = 0

    logger.info("ingestor started | client={cls}", cls=type(client).__name__)

    try:
        async for tick in client.stream():
            payload = tick.model_dump_json()

            # Publish + cache first to minimise subscriber latency. A
            # 1s timeout drops the tick rather than letting redis hangs
            # back-pressure the entire pipeline.
            try:
                await asyncio.wait_for(
                    redis.publish(channels.tick_channel(tick.symbol), payload),
                    timeout=1.0,
                )
                await redis.set(
                    channels.quote_cache_key(tick.symbol),
                    payload,
                    ex=5,
                )
            except asyncio.TimeoutError:
                logger.warning("redis publish timeout | sym={s}", s=tick.symbol)
                continue

            # Buffer for batched DB insert.
            buffer.append(tick)
            now = time.monotonic()
            if len(buffer) >= _BATCH_SIZE or (now - last_flush) >= _BATCH_INTERVAL:
                await _flush(buffer)
                buffer.clear()
                last_flush = now

            # Periodic latency sample. server_ts is when ingestor stamped
            # the tick; latency_ms here is buffer/publish overhead.
            sample_n += 1
            if sample_n % 100 == 0:
                latency_ms = (time.time() - tick.server_ts) * 1000.0
                logger.bind(latency_ms=latency_ms).info(
                    "ingest sample | sym={s} px={p} lat_ms={l:.2f}",
                    s=tick.symbol, p=tick.close, l=latency_ms,
                )
    except asyncio.CancelledError:
        logger.info("ingestor cancelled — flushing pending batch ({n})", n=len(buffer))
        if buffer:
            await _flush(buffer)
        raise


async def _flush(buffer: list[Tick]) -> None:
    if not buffer:
        return
    async with SessionLocal() as session:
        await insert_ticks(session, buffer)
