"""WebSocket /ws/orderbook/{symbol} — live order-book snapshots."""
from __future__ import annotations

from fastapi import APIRouter, WebSocket, status

from app.api.ws.forwarder import forward_channel
from app.core.constants import TICKERS
from app.pubsub.channels import orderbook_channel

router = APIRouter()


@router.websocket("/ws/orderbook/{symbol}")
async def ws_orderbook(websocket: WebSocket, symbol: str) -> None:
    sym = symbol.upper()
    if sym not in TICKERS:
        await websocket.close(
            code=status.WS_1008_POLICY_VIOLATION, reason="unknown symbol"
        )
        return
    await forward_channel(websocket, orderbook_channel(sym))
