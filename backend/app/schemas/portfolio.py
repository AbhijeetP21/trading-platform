"""Portfolio API schemas."""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class PortfolioCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    description: str | None = None


class PortfolioOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str | None
    created_at: datetime


class PositionCreate(BaseModel):
    symbol: str = Field(..., min_length=1, max_length=10)
    quantity: Decimal = Field(..., gt=Decimal("0"))
    avg_cost: Decimal = Field(..., gt=Decimal("0"))


class PositionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    portfolio_id: int
    symbol: str
    quantity: Decimal
    avg_cost: Decimal


class PositionWithPnL(BaseModel):
    """Position enriched with mark-to-market values.

    Numeric fields are float because they're computed live and
    re-rendered on every tick — the precision-cost tradeoff favours
    float. The DB still stores Decimal.
    """

    symbol: str
    quantity: float
    avg_cost: float
    current_price: float | None
    market_value: float | None
    unrealized_pnl: float | None
    unrealized_pnl_pct: float | None


class PortfolioPnL(BaseModel):
    portfolio_id: int
    name: str
    positions: list[PositionWithPnL]
    total_market_value: float
    total_cost_basis: float
    total_unrealized_pnl: float
    total_unrealized_pnl_pct: float
    by_symbol: dict[str, float]
    by_sector: dict[str, float]
    server_ts: float
