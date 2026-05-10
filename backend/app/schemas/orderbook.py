"""Order-book API schemas."""
from __future__ import annotations

from pydantic import BaseModel


class OrderBookLevel(BaseModel):
    price: float
    size: int


class OrderBook(BaseModel):
    """Top-N book snapshot for a single symbol.

    `bids` is sorted descending (best bid first), `asks` ascending
    (best ask first). The frontend renders depth bars from these
    arrays directly.
    """

    symbol: str
    bids: list[OrderBookLevel]
    asks: list[OrderBookLevel]
    server_ts: float
