"""Risk API schemas."""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class RiskMetrics(BaseModel):
    """Computed risk metrics for a portfolio at a point in time.

    Fields are nullable: when there's insufficient history we return
    `null` rather than a misleading zero. Frontend renders null as "—".
    """

    portfolio_id: int
    var_95: float | None
    var_99: float | None
    sharpe: float | None
    max_drawdown: float | None
    beta: float | None
    calculated_at: datetime
    lookback_days: int


class RiskSnapshotOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    portfolio_id: int
    var_95: float | None
    var_99: float | None
    sharpe: float | None
    max_drawdown: float | None
    beta: float | None
    calculated_at: datetime
