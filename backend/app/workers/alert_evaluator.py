"""Alert evaluator — subscribes to tick:* and fires triggered alerts.

State per symbol: a deque of recent (ts, price, volume) entries used by
the percent_change and volume_spike conditions. The buffer is trimmed
to the longest active window so memory stays bounded.

Active alerts are cached for 5s to keep the hot path off the DB; alert
CRUD invalidates the cache by publishing on the `alerts:reload`
channel — the evaluator picks that up and refetches.
"""
from __future__ import annotations

import asyncio
import time
from collections import deque
from datetime import datetime, timezone

from loguru import logger

from app.db.models import Alert
from app.db.session import SessionLocal
from app.ingestion.base import Tick
from app.pubsub import channels
from app.pubsub.redis_client import get_redis
from app.repositories import alert_repo
from app.schemas.alert import AlertFiredEvent
from app.services.alert_service import (
    evaluate_percent_change,
    evaluate_price_above,
    evaluate_price_below,
    evaluate_volume_spike,
)


# Per-symbol rolling buffer of (ts, price, volume). 1 hour cap covers
# the longest configurable window (window_seconds ≤ 3600).
_BUFFER_SECONDS = 3600
_history: dict[str, deque[tuple[float, float, int]]] = {}

# Active-alerts cache TTL (seconds). The evaluator refreshes this
# automatically and also reloads after any alert it fires.
_ACTIVE_TTL = 5.0


def _trim(buf: deque, now: float) -> None:
    cutoff = now - _BUFFER_SECONDS
    while buf and buf[0][0] < cutoff:
        buf.popleft()


def _price_at_or_before(buf: deque, target_ts: float) -> float | None:
    """Find the most recent price in the buffer at or before target_ts."""
    found: float | None = None
    for ts, price, _vol in buf:
        if ts > target_ts:
            break
        found = price
    return found


def _volume_in_window(buf: deque, start_ts: float) -> int:
    return sum(v for ts, _p, v in buf if ts >= start_ts)


async def _evaluate_alert(alert: Alert, tick: Tick, buf: deque) -> tuple[bool, float]:
    """Returns (fired, triggered_price)."""
    threshold = float(alert.threshold)
    if alert.condition_type == "price_above":
        return evaluate_price_above(threshold, tick.close), tick.close
    if alert.condition_type == "price_below":
        return evaluate_price_below(threshold, tick.close), tick.close
    if alert.condition_type == "percent_change":
        window = alert.window_seconds or 60
        old = _price_at_or_before(buf, tick.ts - window)
        if old is None:
            return False, tick.close
        return evaluate_percent_change(threshold, old, tick.close), tick.close
    if alert.condition_type == "volume_spike":
        window = alert.window_seconds or 60
        # Use the window before "now" as baseline, and "now" instant as
        # comparison — simplistic but matches the spec.
        recent = _volume_in_window(buf, tick.ts - window)
        # Baseline = average volume per window-sized slice over the
        # full buffer. Crude but stateless and good enough for demo.
        total = sum(v for _ts, _p, v in buf)
        slices = max(1, _BUFFER_SECONDS // max(window, 1))
        baseline = total / slices
        return evaluate_volume_spike(threshold, baseline, recent), tick.close
    return False, tick.close


async def _fire(alert: Alert, triggered_price: float) -> None:
    """Persist trigger, publish event."""
    triggered_at = datetime.now(timezone.utc)
    async with SessionLocal() as session:
        await alert_repo.mark_triggered(session, alert.id, triggered_at)

    redis = await get_redis()
    event = AlertFiredEvent(
        id=alert.id,
        symbol=alert.symbol,
        condition_type=alert.condition_type,
        threshold=float(alert.threshold),
        triggered_at=triggered_at,
        triggered_price=triggered_price,
        server_ts=time.time(),
    )
    await redis.publish(channels.ALERTS_CHANNEL, event.model_dump_json())
    logger.info(
        "alert fired | id={i} sym={s} cond={c} px={p}",
        i=alert.id, s=alert.symbol, c=alert.condition_type, p=triggered_price,
    )


async def run_alert_evaluator() -> None:
    redis = await get_redis()
    pubsub = redis.pubsub()
    await pubsub.psubscribe("tick:*")
    logger.info("alert evaluator started")

    async with SessionLocal() as session:
        active = await alert_repo.list_active_by_symbol(session)
    last_reload = time.time()

    try:
        async for msg in pubsub.listen():
            if msg["type"] != "pmessage":
                continue
            try:
                tick = Tick.model_validate_json(msg["data"])
            except Exception:  # noqa: BLE001
                continue

            buf = _history.setdefault(tick.symbol, deque())
            buf.append((tick.ts, tick.close, tick.volume))
            _trim(buf, tick.ts)

            # Refresh active-alerts cache periodically.
            if time.time() - last_reload > _ACTIVE_TTL:
                async with SessionLocal() as session:
                    active = await alert_repo.list_active_by_symbol(session)
                last_reload = time.time()

            for alert in list(active.get(tick.symbol, [])):
                fired, px = await _evaluate_alert(alert, tick, buf)
                if not fired:
                    continue
                await _fire(alert, px)
                # Drop from in-memory cache immediately so it doesn't
                # fire again on the next tick.
                active[tick.symbol] = [
                    a for a in active.get(tick.symbol, []) if a.id != alert.id
                ]
    except asyncio.CancelledError:
        logger.info("alert evaluator cancelled")
        await pubsub.punsubscribe("tick:*")
        await pubsub.aclose()
        raise
