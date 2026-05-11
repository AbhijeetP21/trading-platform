"""Alert CRUD endpoints."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, status

from app.api.deps import SessionDep
from app.core.constants import TICKERS
from app.repositories import alert_repo
from app.schemas.alert import AlertCreate, AlertOut

router = APIRouter(prefix="/api/alerts", tags=["alerts"])


@router.get("", response_model=list[AlertOut])
async def list_alerts(
    session: SessionDep,
    only_active: bool = Query(False),
) -> list[AlertOut]:
    rows = await alert_repo.list_alerts(session, only_active=only_active)
    return [AlertOut.model_validate(r) for r in rows]


@router.post(
    "", response_model=AlertOut, status_code=status.HTTP_201_CREATED
)
async def create_alert(
    payload: AlertCreate, session: SessionDep
) -> AlertOut:
    sym = payload.symbol.upper()
    if sym not in TICKERS:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, f"unknown symbol: {payload.symbol}"
        )
    alert = await alert_repo.create_alert(
        session,
        symbol=sym,
        condition_type=payload.condition_type,
        threshold=payload.threshold,
        window_seconds=payload.window_seconds,
    )
    return AlertOut.model_validate(alert)


@router.delete(
    "/{alert_id}", status_code=status.HTTP_204_NO_CONTENT
)
async def delete_alert(alert_id: int, session: SessionDep) -> None:
    ok = await alert_repo.delete_alert(session, alert_id)
    if not ok:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "alert not found")
