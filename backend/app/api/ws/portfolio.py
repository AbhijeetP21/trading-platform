"""WebSocket /ws/portfolio/{id} — live P&L stream.

Subscribes to tick channels for every symbol the portfolio holds and
re-marks the full portfolio on each update. At ~5 positions per
portfolio this is microseconds; for hundreds of positions a delta
recompute would be cheaper.
"""
from __future__ import annotations

import asyncio

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, status
from loguru import logger

from app.api.ws import limiter
from app.db.session import SessionLocal
from app.pubsub.channels import tick_channel
from app.pubsub.redis_client import get_redis
from app.repositories import portfolio_repo
from app.services import portfolio_service

router = APIRouter()


@router.websocket("/ws/portfolio/{portfolio_id}")
async def ws_portfolio(
    websocket: WebSocket, portfolio_id: int
) -> None:
    # Honour the process-wide WS cap shared with forward_channel.
    if not limiter.acquire():
        await websocket.close(
            code=status.WS_1013_TRY_AGAIN_LATER,
            reason="server at WebSocket capacity",
        )
        return

    try:
        await _serve(websocket, portfolio_id)
    finally:
        limiter.release()


async def _serve(websocket: WebSocket, portfolio_id: int) -> None:
    await websocket.accept()

    async with SessionLocal() as session:
        portfolio = await portfolio_repo.get_portfolio(session, portfolio_id)
        if portfolio is None:
            await websocket.close(
                code=status.WS_1008_POLICY_VIOLATION,
                reason="portfolio not found",
            )
            return
        symbols = await portfolio_repo.get_distinct_symbols(session, portfolio_id)

    if not symbols:
        # Empty portfolio: nothing to subscribe to. Send a single empty
        # PnL snapshot then close cleanly so the client can render "no
        # positions" rather than spin forever.
        async with SessionLocal() as session:
            redis = await get_redis()
            pnl = await portfolio_service.mark_to_market(session, redis, portfolio_id)
        if pnl is not None:
            await websocket.send_text(pnl.model_dump_json())
        await websocket.close()
        return

    redis = await get_redis()
    pubsub = redis.pubsub()
    channels = [tick_channel(s) for s in symbols]
    await pubsub.subscribe(*channels)

    try:
        async for msg in pubsub.listen():
            if msg["type"] != "message":
                continue
            # On every relevant tick, recompute full P&L. mark_to_market
            # reads from the Redis quote cache, which the ingestor SET
            # immediately before publishing this tick — so the just-
            # received price is already cached.
            async with SessionLocal() as session:
                pnl = await portfolio_service.mark_to_market(
                    session, redis, portfolio_id
                )
            if pnl is None:
                continue
            try:
                await asyncio.wait_for(
                    websocket.send_text(pnl.model_dump_json()),
                    timeout=1.0,
                )
            except asyncio.TimeoutError:
                logger.warning(
                    "ws_portfolio: dropped slow client | id={i}", i=portfolio_id
                )
                break
    except WebSocketDisconnect:
        pass
    finally:
        await pubsub.unsubscribe(*channels)
        await pubsub.aclose()
