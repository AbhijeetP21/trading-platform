"""WebSocket /ws/alerts — fire-and-forget alert notifications."""
from __future__ import annotations

from fastapi import APIRouter, WebSocket

from app.api.ws.forwarder import forward_channel
from app.pubsub.channels import ALERTS_CHANNEL

router = APIRouter()


@router.websocket("/ws/alerts")
async def ws_alerts(websocket: WebSocket) -> None:
    await forward_channel(websocket, ALERTS_CHANNEL)
