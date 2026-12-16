"""Serial bridge status endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Request

from greenhouse.schemas import SerialStatusOut

router = APIRouter(prefix="/api/serial", tags=["serial"])


@router.get("/status", response_model=SerialStatusOut)
async def get_serial_status(request: Request) -> SerialStatusOut:
    """Return the current connection status of the USB serial bridge."""
    bridge = getattr(request.app.state, "serial_bridge", None)
    if bridge is not None:
        return bridge.get_status()

    # Fallback if bridge is not initialized
    settings = request.app.state.settings
    return SerialStatusOut(
        enabled=settings.serial_enabled,
        port=settings.serial_port,
        baud_rate=settings.serial_baud_rate,
        connected=False,
        status="disabled" if not settings.serial_enabled else "disconnected",
        error="Serial bridge not initialized",
        last_reading_time=None,
        readings_count=0,
    )
