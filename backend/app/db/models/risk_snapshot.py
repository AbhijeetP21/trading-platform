from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import ForeignKey, Numeric
from sqlalchemy.dialects.postgresql import TIMESTAMP
from sqlalchemy.orm import Mapped, mapped_column

from app.db.models.base import Base


class RiskSnapshot(Base):
    __tablename__ = "risk_snapshots"

    id: Mapped[int] = mapped_column(primary_key=True)
    portfolio_id: Mapped[int] = mapped_column(
        ForeignKey("portfolios.id", ondelete="CASCADE"), nullable=False
    )
    var_95: Mapped[Decimal | None] = mapped_column(Numeric(18, 4))
    var_99: Mapped[Decimal | None] = mapped_column(Numeric(18, 4))
    sharpe: Mapped[Decimal | None] = mapped_column(Numeric(18, 6))
    max_drawdown: Mapped[Decimal | None] = mapped_column(Numeric(18, 6))
    beta: Mapped[Decimal | None] = mapped_column(Numeric(18, 6))
    calculated_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False
    )
