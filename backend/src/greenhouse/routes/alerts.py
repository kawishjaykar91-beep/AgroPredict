"""Alerts listing endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import desc, or_, select
from sqlalchemy.orm import Session

from greenhouse.config import Settings
from greenhouse.deps import get_current_user_model, get_db, get_settings
from greenhouse.ingestion_service import is_station_authorized_user, resolve_station_owner_id
from greenhouse.models import Alert, User
from greenhouse.schemas import AlertOut

router = APIRouter(prefix="/api/alerts", tags=["alerts"])


@router.get("", response_model=list[AlertOut])
async def list_alerts(
    limit: int = Query(default=50, ge=1, le=1000),
    current_user: User = Depends(get_current_user_model),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> list[AlertOut]:
    """Return the most recent ``limit`` alerts, filtered by user ownership."""
    station_owner_id = resolve_station_owner_id(db, settings)
    is_station_auth = is_station_authorized_user(current_user, station_owner_id)

    allowed_owners = [current_user.id]
    if station_owner_id is not None and is_station_auth and station_owner_id not in allowed_owners:
        allowed_owners.append(station_owner_id)

    query = (
        select(Alert)
        .where(or_(Alert.owner_id.in_(allowed_owners), Alert.is_demo.is_(True)))
        .order_by(desc(Alert.created_at))
        .limit(limit)
    )
    rows = db.execute(query).scalars().all()
    return [AlertOut.model_validate(r) for r in rows]
