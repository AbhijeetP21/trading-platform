"""Alert API schemas."""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


AlertCondition = Literal[
    "price_above", "price_below", "percent_change", "volume_spike"
]


class AlertCreate(BaseModel):
    symbol: str = Field(..., min_length=1, max_length=10)
    condition_type: AlertCondition
    threshold: Decimal = Field(..., gt=Decimal("0"))
    window_seconds: int | None = Field(None, ge=1, le=3600)

    @model_validator(mode="after")
    def _require_window_when_needed(self) -> "AlertCreate":
        # percent_change / volume_spike need a lookback window;
        # price thresholds don't. Validate at construction time.
        if self.condition_type in ("percent_change", "volume_spike"):
            if self.window_seconds is None:
                raise ValueError(
                    f"{self.condition_type} requires window_seconds"
                )
        return self


class AlertOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    symbol: str
    condition_type: str
    threshold: Decimal
    window_seconds: int | None
    is_active: bool
    triggered_at: datetime | None
    created_at: datetime


class AlertFiredEvent(BaseModel):
    """Payload published to alerts:fired and forwarded to WS clients."""

    id: int
    symbol: str
    condition_type: str
    threshold: float
    triggered_at: datetime
    triggered_price: float
    server_ts: float
