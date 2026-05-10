"""WebSocket /ws/ticks/{symbol} — live tick forwarding from Redis."""
from __future__ import annotations

from fastapi import APIRouter, WebSocket, status

from app.api.ws.forwarder import forward_channel
from app.core.constants import TICKERS
from app.pubsub.channels import tick_channel

router = APIRouter()


@router.websocket("/ws/ticks/{symbol}")
async def ws_ticks(websocket: WebSocket, symbol: str) -> None:
    sym = symbol.upper()
    if sym not in TICKERS:
        await websocket.close(
            code=status.WS_1008_POLICY_VIOLATION, reason="unknown symbol"
        )
        return
    await forward_channel(websocket, tick_channel(sym))
