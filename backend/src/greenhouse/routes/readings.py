"""Readings ingest, history, and latest-per-type endpoints.

The ingest endpoint now accepts full provenance (source, kind, quality,
is_simulated) and stores it alongside the reading value.  The
``/api/readings/latest`` endpoint returns the freshest reading per sensor
type, with provenance intact so the UI can display source badges.
"""

from __future__ import annotations

from datetime import datetime
from typing import get_args

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import and_, desc, or_, select
from sqlalchemy.orm import Session

from greenhouse import thresholds as threshold_eval
from greenhouse.deps import (
    get_current_user_model,
    get_db,
    get_event_bus,
    rate_limit_ingest,
    require_api_key,
    require_role,
)
from greenhouse.event_bus import EventBus
from greenhouse.models import Alert, Reading, Threshold, User, utc_now
from greenhouse.schemas import AlertOut, ReadingIn, ReadingOut, SensorType

router = APIRouter(prefix="/api/readings", tags=["readings"])


@router.post(
    "",
    response_model=ReadingOut,
    status_code=201,
    dependencies=[Depends(rate_limit_ingest), Depends(require_api_key)],
)
async def ingest(
    payload: ReadingIn,
    request: Request,
    db: Session = Depends(get_db),
    bus: EventBus = Depends(get_event_bus),
) -> ReadingOut:
    """Ingest one sensor reading, evaluate thresholds, broadcast events."""
    owner_id: int | None = getattr(request.state, "owner_id", None)
    reading = Reading(
        sensor_id=payload.sensor_id,
        type=payload.type,
        value=payload.value,
        unit=payload.unit,
        timestamp=payload.timestamp or utc_now(),
        retrieved_at=payload.retrieved_at,
        source=payload.source,
        kind=payload.kind,
        quality=payload.quality,
        is_simulated=payload.is_simulated,
        owner_id=owner_id,
    )
    db.add(reading)
    db.flush()

    threshold = db.get(Threshold, payload.type)
    alert: Alert | None = None
    if threshold is not None:
        result = threshold_eval.evaluate(payload.value, threshold.min_value, threshold.max_value)
        if result is not None:
            msg = result["message"]
            if payload.is_simulated:
                msg = f"[SIMULATED] {msg}"
            is_demo = bool(payload.is_simulated and owner_id is None)
            alert = Alert(
                type=payload.type,
                value=payload.value,
                threshold_min=threshold.min_value,
                threshold_max=threshold.max_value,
                severity=result["severity"],
                message=msg,
                owner_id=owner_id,
                is_demo=is_demo,
            )
            db.add(alert)
            db.flush()

    db.commit()
    db.refresh(reading)
    if alert is not None:
        db.refresh(alert)

    # Broadcast to WebSocket subscribers.
    reading_out = ReadingOut.model_validate(reading)
    await bus.publish({"type": "reading", "data": reading_out.model_dump(mode="json")})
    if alert is not None:
        alert_out = AlertOut.model_validate(alert)
        await bus.publish({"type": "alert", "data": alert_out.model_dump(mode="json")})

    return reading_out


@router.get(
    "",
    response_model=list[ReadingOut],
    dependencies=[Depends(require_role("viewer"))],
)
async def list_readings(
    sensor_type: SensorType | None = Query(default=None, alias="type"),
    from_: datetime | None = Query(default=None, alias="from"),
    to: datetime | None = Query(default=None),
    limit: int = Query(default=200, ge=1, le=10000),
    simulated_only: bool = Query(default=False),
    real_only: bool = Query(default=False),
    current_user: User = Depends(get_current_user_model),
    db: Session = Depends(get_db),
) -> list[ReadingOut]:
    """List readings with user-level data isolation, time-range, and provenance filters."""
    query = select(Reading)

    # Multi-user data isolation: callers see their own device readings + designated public reference/simulator data
    query = query.where(
        or_(
            Reading.owner_id == current_user.id,
            and_(
                Reading.owner_id.is_(None),
                or_(Reading.is_simulated.is_(True), Reading.source.in_(("simulator", "open-meteo", "nasa-power"))),
            ),
        )
    )

    if sensor_type is not None:
        query = query.where(Reading.type == sensor_type)
    if from_ is not None:
        from_naive = from_.replace(tzinfo=None) if from_.tzinfo else from_
        query = query.where(Reading.timestamp >= from_naive)
    if to is not None:
        to_naive = to.replace(tzinfo=None) if to.tzinfo else to
        query = query.where(Reading.timestamp <= to_naive)
    if simulated_only:
        query = query.where(Reading.is_simulated.is_(True))
    if real_only:
        query = query.where(Reading.is_simulated.is_(False))
    query = query.order_by(desc(Reading.timestamp), desc(Reading.id)).limit(limit)
    rows = db.execute(query).scalars().all()
    return [ReadingOut.model_validate(r) for r in rows]


@router.get(
    "/latest",
    response_model=list[ReadingOut],
    dependencies=[Depends(require_role("viewer"))],
)
async def latest_readings(
    current_user: User = Depends(get_current_user_model),
    db: Session = Depends(get_db),
) -> list[ReadingOut]:
    """Return the most recent reading for each sensor type, isolated per user."""
    results: list[ReadingOut] = []
    for sensor_type in get_args(SensorType):
        # Prefer the user's own device reading if present; otherwise fall back to unowned system baseline
        user_reading = db.execute(
            select(Reading)
            .where(Reading.type == sensor_type, Reading.owner_id == current_user.id)
            .order_by(desc(Reading.timestamp), desc(Reading.id))
            .limit(1)
        ).scalar_one_or_none()

        if user_reading is not None:
            results.append(ReadingOut.model_validate(user_reading))
        else:
            system_reading = db.execute(
                select(Reading)
                .where(
                    Reading.type == sensor_type,
                    Reading.owner_id.is_(None),
                    or_(Reading.is_simulated.is_(True), Reading.source.in_(("simulator", "open-meteo", "nasa-power"))),
                )
                .order_by(desc(Reading.timestamp), desc(Reading.id))
                .limit(1)
            ).scalar_one_or_none()
            if system_reading is not None:
                results.append(ReadingOut.model_validate(system_reading))
    return results
