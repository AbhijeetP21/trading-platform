"""Tick — read model for the TimescaleDB hypertable.

The underlying table is created via raw SQL in migration 0001 because
TimescaleDB-specific DDL (`create_hypertable`) cannot be expressed via
SQLAlchemy metadata. SQLAlchemy still requires a primary key to map the
class, so (symbol, ts) is declared at the ORM level — it's used for
identity tracking only and does not add a DB constraint.
"""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import BigInteger, Numeric, Text
from sqlalchemy.dialects.postgresql import TIMESTAMP
from sqlalchemy.orm import Mapped, mapped_column

from app.db.models.base import Base


class Tick(Base):
    __tablename__ = "ticks"

    symbol: Mapped[str] = mapped_column(Text, primary_key=True)
    ts: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), primary_key=True
    )
    open: Mapped[Decimal | None] = mapped_column(Numeric(18, 4))
    high: Mapped[Decimal | None] = mapped_column(Numeric(18, 4))
    low: Mapped[Decimal | None] = mapped_column(Numeric(18, 4))
    close: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    volume: Mapped[int | None] = mapped_column(BigInteger)
    vwap: Mapped[Decimal | None] = mapped_column(Numeric(18, 4))
