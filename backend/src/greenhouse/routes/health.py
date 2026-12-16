"""Liveness/health endpoint."""

from __future__ import annotations

import time

from fastapi import APIRouter, Request

from greenhouse import __version__
from greenhouse.schemas import HealthOut

router = APIRouter(tags=["health"])


@router.get("/api/health", response_model=HealthOut)
@router.get("/healthz", response_model=HealthOut)
@router.get("/health", response_model=HealthOut)
async def health(request: Request) -> HealthOut:
    """Return service status, version, and uptime in seconds."""
    start_time: float = request.app.state.start_time
    bridge = getattr(request.app.state, "serial_bridge", None)
    serial_status = bridge.get_status() if bridge is not None else None
    return HealthOut(
        status="ok",
        version=__version__,
        uptime_seconds=max(0.0, time.time() - start_time),
        serial=serial_status,
    )
