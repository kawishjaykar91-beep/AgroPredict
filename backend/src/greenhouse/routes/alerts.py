"""Alerts listing endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import desc, or_, select
from sqlalchemy.orm import Session

from greenhouse.deps import get_current_user_model, get_db
from greenhouse.models import Alert, User
from greenhouse.schemas import AlertOut

router = APIRouter(prefix="/api/alerts", tags=["alerts"])


@router.get("", response_model=list[AlertOut])
async def list_alerts(
    limit: int = Query(default=50, ge=1, le=1000),
    current_user: User = Depends(get_current_user_model),
    db: Session = Depends(get_db),
) -> list[AlertOut]:
    """Return the most recent ``limit`` alerts, filtered by user ownership."""
    query = (
        select(Alert)
        .where(or_(Alert.owner_id == current_user.id, Alert.is_demo.is_(True)))
        .order_by(desc(Alert.created_at))
        .limit(limit)
    )
    rows = db.execute(query).scalars().all()
    return [AlertOut.model_validate(r) for r in rows]
