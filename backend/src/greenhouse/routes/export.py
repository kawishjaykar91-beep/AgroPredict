"""CSV export endpoint."""

from __future__ import annotations

import csv
import io
from collections.abc import Iterable
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from greenhouse.config import Settings
from greenhouse.deps import get_current_user_model, get_db, get_settings
from greenhouse.ingestion_service import is_station_authorized_user, resolve_station_owner_id
from greenhouse.models import Reading, User
from greenhouse.schemas import SensorType

router = APIRouter(prefix="/api", tags=["export"])

MAX_RANGE_DAYS = 30
CSV_HEADER = ["id", "sensor_id", "type", "value", "unit", "timestamp"]


def _rows_to_csv(rows: Iterable[Reading]) -> Iterable[str]:
    """Yield CSV lines: header first, then one line per row."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(CSV_HEADER)
    yield buf.getvalue()
    buf.seek(0)
    buf.truncate()
    for row in rows:
        writer.writerow(
            [
                row.id,
                row.sensor_id,
                row.type,
                row.value,
                row.unit,
                row.timestamp.isoformat(),
            ]
        )
        yield buf.getvalue()
        buf.seek(0)
        buf.truncate()


@router.get("/export.csv")
async def export_csv(
    from_: datetime | None = Query(default=None, alias="from"),
    to: datetime | None = Query(default=None),
    sensor_type: SensorType | None = Query(default=None, alias="type"),
    current_user: User = Depends(get_current_user_model),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> StreamingResponse:
    """Stream a CSV of readings within an optional range and type filter."""
    if from_ is not None and to is not None and (to - from_).days > MAX_RANGE_DAYS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Time range exceeds {MAX_RANGE_DAYS} days",
        )

    station_owner_id = resolve_station_owner_id(db, settings)
    is_station_auth = is_station_authorized_user(current_user, station_owner_id)

    allowed_owners = [current_user.id]
    if station_owner_id is not None and is_station_auth and station_owner_id not in allowed_owners:
        allowed_owners.append(station_owner_id)

    query = select(Reading).where(
        or_(
            Reading.owner_id.in_(allowed_owners),
            and_(
                Reading.owner_id.is_(None),
                or_(Reading.is_simulated.is_(True), Reading.source.in_(("simulator", "open-meteo", "nasa-power"))),
            ),
        )
    ).order_by(Reading.timestamp)
    if from_ is not None:
        from_naive = from_.replace(tzinfo=None) if from_.tzinfo else from_
        query = query.where(Reading.timestamp >= from_naive)
    if to is not None:
        to_naive = to.replace(tzinfo=None) if to.tzinfo else to
        query = query.where(Reading.timestamp <= to_naive)
    if sensor_type is not None:
        query = query.where(Reading.type == sensor_type)

    # Materialize before streaming so we do not depend on the session,
    # which is closed when the dependency cleanup runs.
    rows = db.execute(query).scalars().all()

    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    # Sanitize filename: only safe ASCII characters.
    filename = f"greenhouse-readings-{stamp}.csv"

    return StreamingResponse(
        _rows_to_csv(rows),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
