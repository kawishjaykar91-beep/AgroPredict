"""Readings ingest, history, and latest-per-type endpoints.

The ingest endpoint now accepts full provenance (source, kind, quality,
is_simulated) and stores it alongside the reading value.  The
``/api/readings/latest`` endpoint returns the freshest reading per sensor
type, with provenance intact so the UI can display source badges.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import get_args

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import and_, desc, or_, select
from sqlalchemy.orm import Session

from greenhouse import thresholds as threshold_eval
from greenhouse.config import Settings
from greenhouse.deps import (
    get_current_user_model,
    get_db,
    get_event_bus,
    get_settings,
    rate_limit_ingest,
    require_api_key,
    require_role,
)
from greenhouse.event_bus import EventBus
from greenhouse.ingestion_service import is_station_authorized_user, resolve_station_owner_id, save_and_broadcast_reading
from greenhouse.models import Reading, User, WeatherObservation
from greenhouse.schemas import ReadingIn, ReadingOut, SensorType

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
    return await save_and_broadcast_reading(db, bus, payload, owner_id)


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
    settings: Settings = Depends(get_settings),
) -> list[ReadingOut]:
    """List readings with user-level data isolation, time-range, and provenance filters."""
    query = select(Reading)

    station_owner_id = resolve_station_owner_id(db, settings)
    is_station_auth = is_station_authorized_user(current_user, station_owner_id)

    allowed_owners = [current_user.id]
    if station_owner_id is not None and is_station_auth and station_owner_id not in allowed_owners:
        allowed_owners.append(station_owner_id)

    query = query.where(
        or_(
            Reading.owner_id.in_(allowed_owners),
            and_(
                Reading.owner_id.is_(None),
                or_(
                    Reading.is_simulated.is_(True),
                    Reading.source.in_(("simulator", "open-meteo", "nasa-power")),
                ),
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
    settings: Settings = Depends(get_settings),
) -> list[ReadingOut]:
    """Return the most recent reading for each sensor type, isolated per user."""
    results: list[ReadingOut] = []
    station_owner_id = resolve_station_owner_id(db, settings)
    is_station_auth = is_station_authorized_user(current_user, station_owner_id)

    for sensor_type in get_args(SensorType):
        # 1. User's personal device reading (highest priority for multi-tenant isolation)
        reading = db.execute(
            select(Reading)
            .where(Reading.type == sensor_type, Reading.owner_id == current_user.id)
            .order_by(desc(Reading.timestamp), desc(Reading.id))
            .limit(1)
        ).scalar_one_or_none()

        # 2. Station hardware telemetry (for station-authorized operators and viewers)
        if reading is None and is_station_auth and station_owner_id is not None:
            reading = db.execute(
                select(Reading)
                .where(
                    Reading.type == sensor_type,
                    Reading.owner_id == station_owner_id,
                )
                .order_by(desc(Reading.timestamp), desc(Reading.id))
                .limit(1)
            ).scalar_one_or_none()

        # 3. Designated public reference / simulator baseline
        if reading is None:
            reading = db.execute(
                select(Reading)
                .where(
                    Reading.type == sensor_type,
                    Reading.owner_id.is_(None),
                    or_(
                        Reading.is_simulated.is_(True),
                        Reading.source.in_(("simulator", "open-meteo", "nasa-power")),
                    ),
                )
                .order_by(desc(Reading.timestamp), desc(Reading.id))
                .limit(1)
            ).scalar_one_or_none()

        # For rainfall_mm: If reading is missing or stale (>1h old), check WeatherObservation table
        if sensor_type == "rainfall_mm":
            now_utc = datetime.now(UTC)
            is_stale = (
                reading is None
                or (now_utc - reading.timestamp.replace(tzinfo=UTC)).total_seconds() > 3600.0
            )
            if is_stale:
                latest_obs = db.execute(
                    select(WeatherObservation)
                    .where(WeatherObservation.obs_type == "precipitation")
                    .order_by(desc(WeatherObservation.observed_at))
                    .limit(1)
                ).scalar_one_or_none()
                if latest_obs and (reading is None or latest_obs.observed_at > reading.timestamp):
                    age_s = (now_utc - latest_obs.observed_at.replace(tzinfo=UTC)).total_seconds()
                    results.append(
                        ReadingOut(
                            id=latest_obs.id,
                            sensor_id="open-meteo",
                            type="rainfall_mm",
                            value=latest_obs.value,
                            unit="mm",
                            timestamp=latest_obs.observed_at,
                            created_at=latest_obs.retrieved_at,
                            retrieved_at=latest_obs.retrieved_at,
                            ingested_at=latest_obs.retrieved_at.replace(tzinfo=UTC),
                            sensor_measurement_time=latest_obs.observed_at.replace(tzinfo=UTC),
                            sensor_measurement_status="available",
                            source="open-meteo",
                            kind="observed",
                            quality="good" if age_s <= 3600.0 else "stale",
                            is_simulated=False,
                            owner_id=current_user.id if is_station_auth else None,
                        )
                    )
                    continue

        if reading is not None:
            results.append(ReadingOut.model_validate(reading))

    return results
