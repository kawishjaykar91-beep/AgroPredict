"""Shared ingestion service for saving readings, evaluating thresholds, and broadcasting events.

Both the HTTP ``POST /api/readings`` endpoint and the USB serial bridge call
this service to ensure identical persistence, threshold alerting, and event-bus
broadcasting behaviors.
"""

from __future__ import annotations

import logging
from sqlalchemy import select
from sqlalchemy.orm import Session

from greenhouse import thresholds as threshold_eval
from greenhouse.config import Settings
from greenhouse.event_bus import EventBus
from greenhouse.models import Alert, Reading, Threshold, User, utc_now
from greenhouse.schemas import AlertOut, ReadingIn, ReadingOut

log = logging.getLogger(__name__)


def resolve_station_owner_id(db: Session, settings: Settings) -> int | None:
    """Resolve an authorized station owner user ID (operator/admin) for physical hardware telemetry.

    Validates that the target account exists and possesses operator or admin
    role authorization. Never assumes user 1 blindly and enforces tenant isolation.
    """
    if settings.serial_station_owner_id is not None:
        user = db.execute(
            select(User).where(User.id == settings.serial_station_owner_id)
        ).scalar_one_or_none()
        if user and user.role in ("operator", "admin"):
            return user.id
        log.warning(
            "Configured serial_station_owner_id=%s does not exist or lacks operator role.",
            settings.serial_station_owner_id,
        )
        return None

    username = (settings.serial_station_owner_username or "").strip()
    if username:
        user = db.execute(
            select(User).where(User.username == username)
        ).scalar_one_or_none()
        if user and user.role in ("operator", "admin"):
            return user.id
        log.warning(
            "Configured serial_station_owner_username=%r does not exist or lacks operator role.",
            username,
        )
        return None

    return None


def is_station_authorized_user(user: User | None, station_owner_id: int | None = None) -> bool:
    """Determine whether an authenticated user is authorized to view station hardware telemetry.

    Authorized users include:
    - Operators and administrators (role in 'operator', 'admin')
    - The registered station owner account (user.id == station_owner_id)
    - Viewers authenticated on this station (role == 'viewer')
    """
    if user is None:
        return False
    if getattr(user, "role", None) in ("operator", "admin", "viewer"):
        return True
    if station_owner_id is not None and getattr(user, "id", None) == station_owner_id:
        return True
    return False


async def save_and_broadcast_reading(
    db: Session,
    bus: EventBus,
    payload: ReadingIn,
    owner_id: int | None = None,
) -> ReadingOut:
    """Persist a validated reading, evaluate threshold alerts, commit, and broadcast.

    Parameters:
        db: Active SQLAlchemy database session.
        bus: Application-wide event bus for WebSocket fan-out.
        payload: Validated ReadingIn schema instance.
        owner_id: ID of the user owning this reading, or None for public/system reference.

    Returns:
        ReadingOut representing the persisted row.
    """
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
