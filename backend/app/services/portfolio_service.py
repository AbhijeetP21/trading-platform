"""Portfolio business logic — mark-to-market, P&L, exposure rollups."""
from __future__ import annotations

import json
import time

from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.constants import SECTOR_MAP
from app.db.models import Position
from app.pubsub.channels import quote_cache_key
from app.repositories import portfolio_repo
from app.schemas.portfolio import PortfolioPnL, PositionWithPnL


async def get_latest_price(redis: Redis, symbol: str) -> float | None:
    """Latest tick `close` from Redis cache (5s TTL set by the ingestor)."""
    raw = await redis.get(quote_cache_key(symbol))
    if not raw:
        return None
    try:
        payload = json.loads(raw)
        return float(payload.get("close"))
    except (ValueError, TypeError):
        return None


def compute_position_pnl(
    pos: Position, price: float | None
) -> PositionWithPnL:
    """Mark a single position. Returns null fields when price is missing."""
    qty = float(pos.quantity)
    avg = float(pos.avg_cost)

    if price is None:
        return PositionWithPnL(
            symbol=pos.symbol,
            quantity=qty,
            avg_cost=avg,
            current_price=None,
            market_value=None,
            unrealized_pnl=None,
            unrealized_pnl_pct=None,
        )

    market_value = price * qty
    cost_basis = avg * qty
    unrealized = (price - avg) * qty
    pct = (unrealized / cost_basis * 100.0) if cost_basis else 0.0

    return PositionWithPnL(
        symbol=pos.symbol,
        quantity=qty,
        avg_cost=avg,
        current_price=price,
        market_value=round(market_value, 4),
        unrealized_pnl=round(unrealized, 4),
        unrealized_pnl_pct=round(pct, 4),
    )


async def mark_to_market(
    session: AsyncSession, redis: Redis, portfolio_id: int
) -> PortfolioPnL | None:
    """Full P&L snapshot for a portfolio. Returns None if not found."""
    portfolio = await portfolio_repo.get_portfolio(session, portfolio_id)
    if portfolio is None:
        return None
    positions = await portfolio_repo.get_positions(session, portfolio_id)

    enriched: list[PositionWithPnL] = []
    by_symbol: dict[str, float] = {}
    by_sector: dict[str, float] = {}
    total_mv = 0.0
    total_cost = 0.0

    for pos in positions:
        price = await get_latest_price(redis, pos.symbol)
        info = compute_position_pnl(pos, price)
        enriched.append(info)

        if info.market_value is None:
            continue
        total_mv += info.market_value
        total_cost += float(pos.avg_cost) * float(pos.quantity)
        by_symbol[pos.symbol] = info.market_value
        sector = SECTOR_MAP.get(pos.symbol, "Unknown")
        by_sector[sector] = by_sector.get(sector, 0.0) + info.market_value

    unreal_total = total_mv - total_cost
    unreal_pct = (unreal_total / total_cost * 100.0) if total_cost else 0.0

    return PortfolioPnL(
        portfolio_id=portfolio.id,
        name=portfolio.name,
        positions=enriched,
        total_market_value=round(total_mv, 4),
        total_cost_basis=round(total_cost, 4),
        total_unrealized_pnl=round(unreal_total, 4),
        total_unrealized_pnl_pct=round(unreal_pct, 4),
        by_symbol=by_symbol,
        by_sector=by_sector,
        server_ts=time.time(),
    )
