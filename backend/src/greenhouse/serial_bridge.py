"""USB Serial Telemetry Bridge for ESP32 DevKit V1.

Reads newline-delimited JSON messages from the configured serial COM port,
validates values and sensor taxonomy, attributes readings to the authorized
station owner, and persists them via the internal ingestion service.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import UTC, datetime
import json
import logging
import math
from typing import Any, get_args

import serial
import serial.tools.list_ports
from sqlalchemy.orm import Session

from greenhouse.config import Settings
from greenhouse.event_bus import EventBus
from greenhouse.ingestion_service import resolve_station_owner_id, save_and_broadcast_reading
from greenhouse.schemas import ReadingIn, SensorType, SerialStatusOut

log = logging.getLogger(__name__)

MAX_LINE_LENGTH = 1024  # Prevent memory exhaustion from noise/runaway serial data
DEFAULT_RETRY_INTERVAL_SECONDS = 2.0


def utc_now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


class SerialBridge:
    """Manages background USB serial ingestion from the ESP32 node."""

    def __init__(
        self,
        settings: Settings,
        session_factory: Callable[[], Session],
        event_bus: EventBus,
        serial_factory: Callable[..., Any] = serial.Serial,
    ) -> None:
        self.settings = settings
        self.session_factory = session_factory
        self.event_bus = event_bus
        self._serial_factory = serial_factory

        self.port: str = settings.serial_port
        self.baud_rate: int = settings.serial_baud_rate
        self.enabled: bool = settings.serial_enabled

        self.status: str = "disabled" if not self.enabled else "disconnected"
        self.is_connected: bool = False
        self.last_error: str | None = None
        self.last_reading_time: datetime | None = None
        self.readings_count: int = 0
        self.errors_count: int = 0

        self._running: bool = False
        self._worker_task: asyncio.Task[None] | None = None
        self._serial_instance: Any | None = None

    def get_status(self) -> SerialStatusOut:
        """Return a snapshot of current bridge status."""
        return SerialStatusOut(
            enabled=self.enabled,
            port=self.port,
            baud_rate=self.baud_rate,
            connected=self.is_connected,
            status=self.status,  # type: ignore[arg-type]
            error=self.last_error,
            last_reading_time=self.last_reading_time,
            readings_count=self.readings_count,
        )

    async def _update_status(self, new_status: str, error: str | None = None) -> None:
        """Update runtime state and broadcast change to WebSocket subscribers."""
        changed = (self.status != new_status) or (self.last_error != error)
        self.status = new_status
        self.is_connected = (new_status == "connected")
        self.last_error = error

        if changed:
            log.info(
                "Serial bridge status changed: %s (port=%s, error=%s)",
                new_status,
                self.port,
                error or "none",
            )
            status_data = self.get_status().model_dump(mode="json")
            await self.event_bus.publish({"type": "serial_status", "data": status_data})

    async def start(self) -> None:
        """Start background serial ingestion worker."""
        if not self.enabled:
            log.info("Serial bridge is disabled by configuration (serial_enabled=False).")
            self.status = "disabled"
            return

        if self._running:
            log.warning("Serial bridge is already running.")
            return

        self._running = True
        self._worker_task = asyncio.create_task(self._run_loop(), name="esp32-serial-bridge")
        log.info("Serial bridge worker started targeting port=%s @ %d baud.", self.port, self.baud_rate)

    async def stop(self) -> None:
        """Gracefully terminate background serial ingestion worker and release port."""
        self._running = False

        # Close port in thread to unblock any pending readline()
        if self._serial_instance is not None:
            try:
                await asyncio.to_thread(self._close_serial)
            except Exception as exc:
                log.debug("Error while closing serial port during stop: %s", exc)

        if self._worker_task and not self._worker_task.done():
            self._worker_task.cancel()
            try:
                await self._worker_task
            except asyncio.CancelledError:
                pass

        await self._update_status("disabled" if not self.enabled else "disconnected", "Service stopped")
        log.info("Serial bridge worker stopped.")

    def _open_serial(self) -> Any:
        """Synchronously open serial port with timeout."""
        return self._serial_factory(
            port=self.port,
            baudrate=self.baud_rate,
            timeout=1.0,
            write_timeout=1.0,
        )

    def _close_serial(self) -> None:
        """Synchronously close serial port."""
        if self._serial_instance is not None:
            try:
                self._serial_instance.close()
            finally:
                self._serial_instance = None

    def _read_raw_line(self) -> bytes:
        """Synchronously read one newline-delimited line from the serial port."""
        if self._serial_instance is None or not self._serial_instance.is_open:
            return b""
        return self._serial_instance.readline()

    async def _run_loop(self) -> None:
        """Main lifecycle loop handling connect, reconnect, and message processing."""
        while self._running:
            # 1. Attempt connection
            try:
                self._serial_instance = await asyncio.to_thread(self._open_serial)
                await self._update_status("connected", None)
                log.info("Successfully opened USB serial connection on %s (%d baud).", self.port, self.baud_rate)
            except Exception as exc:
                err_str = str(exc)
                is_busy = (
                    isinstance(exc, PermissionError)
                    or "Access is denied" in err_str
                    or "PermissionError" in err_str
                    or "busy" in err_str.lower()
                )
                if is_busy:
                    await self._update_status(
                        "port_busy",
                        f"Port {self.port} is busy. Close Arduino Serial Monitor or any other terminal.",
                    )
                else:
                    await self._update_status(
                        "disconnected",
                        f"Port {self.port} not available: {err_str}",
                    )
                await asyncio.sleep(DEFAULT_RETRY_INTERVAL_SECONDS)
                continue

            # 2. Read messages while connected
            try:
                while self._running and self._serial_instance and self._serial_instance.is_open:
                    raw_bytes = await asyncio.to_thread(self._read_raw_line)

                    if not raw_bytes:
                        # Timeout occurred with no data — loop around to check _running
                        continue

                    if len(raw_bytes) > MAX_LINE_LENGTH:
                        log.warning("Oversized serial frame (%d bytes) discarded.", len(raw_bytes))
                        self.errors_count += 1
                        continue

                    try:
                        text_line = raw_bytes.decode("utf-8", errors="replace").strip()
                    except Exception:
                        continue

                    if not text_line:
                        continue

                    # Process the decoded line
                    await self.process_line(text_line)

            except Exception as exc:
                log.warning("Serial read error on %s: %s", self.port, exc)
                self.last_error = str(exc)
            finally:
                await asyncio.to_thread(self._close_serial)
                if self._running:
                    await self._update_status("reconnecting", "Connection lost; retrying...")
                    await asyncio.sleep(DEFAULT_RETRY_INTERVAL_SECONDS)

    async def process_line(self, line: str) -> None:
        """Validate and ingest a single line from the serial stream."""
        line = line.strip()
        if not line:
            return

        # Filter out diagnostic messages starting with [DIAG], #, or //
        if line.startswith(("[DIAG]", "#", "//")):
            log.debug("Serial diagnostic message: %s", line)
            return

        # Must be valid JSON
        try:
            data = json.loads(line)
        except json.JSONDecodeError as exc:
            log.debug("Malformed JSON on serial (%s): %r", exc, line)
            self.errors_count += 1
            return

        if not isinstance(data, dict):
            log.debug("Serial payload must be a JSON object: %r", line)
            self.errors_count += 1
            return

        
        # Safely ignore ESP32 boot announcements and diagnostic payloads
        if "status" in data and "type" not in data:
            log.debug("Serial status message: %r", data)
            return

        # Validate sensor type
        sensor_type = data.get("type")

        if sensor_type is None:
            log.warning(
                "Serial JSON has no 'type' field. Keys=%s, payload=%r",
                list(data.keys()),
                data,
            )

        valid_types = get_args(SensorType)
        if sensor_type not in valid_types:
            log.warning("Unsupported sensor type on serial: %r", sensor_type)
            self.errors_count += 1
            return

        # Soil moisture sensor isolation: The physical capacitive sensor is faulty/disconnected
        # on the live greenhouse station. Drop live frames to prevent phantom telemetry.
        if sensor_type == "soil_moisture_pct":
            log.warning("Capacitive soil moisture sensor is faulty/isolated; dropping live frame: %r", data)
            return


        # Validate numeric value
        raw_val = data.get("value")
        if raw_val is None or isinstance(raw_val, bool):
            log.warning("Missing or boolean numeric value on serial: %r", raw_val)
            self.errors_count += 1
            return

        try:
            val_float = float(raw_val)
        except (ValueError, TypeError):
            log.warning("Invalid numeric value on serial: %r", raw_val)
            self.errors_count += 1
            return

        if not math.isfinite(val_float):
            log.warning("Non-finite numeric value (NaN/Inf) rejected on serial: %r", val_float)
            self.errors_count += 1
            return

        # Validate unit
        unit = str(data.get("unit", "")).strip()
        if not unit or len(unit) > 16:
            log.warning("Invalid unit on serial: %r", unit)
            self.errors_count += 1
            return

        sensor_id = str(data.get("sensor_id", "esp32-greenhouse-01")).strip()
        if not sensor_id or len(sensor_id) > 64:
            sensor_id = "esp32-greenhouse-01"

        # Safe Station Ownership Resolution
        with self.session_factory() as session:
            owner_id = resolve_station_owner_id(session, self.settings)
            if owner_id is None:
                log.error(
                    "USB serial reading rejected: could not establish authorized station owner "
                    "(configured username=%r, id=%r). Ensure an operator user exists.",
                    self.settings.serial_station_owner_username,
                    self.settings.serial_station_owner_id,
                )
                self.errors_count += 1
                return

            now_aware = datetime.now(UTC)
            reading_in = ReadingIn(
                sensor_id=sensor_id,
                type=sensor_type,
                value=val_float,
                unit=unit,
                timestamp=now_aware.replace(tzinfo=None),
                ingested_at=now_aware,
                sensor_measurement_time=None,
                sensor_measurement_status="unrecorded_mcu_clock",
                source="esp32",
                kind="measured",
                quality="good",
                is_simulated=False,
                owner_id=owner_id,
            )

            try:
                await save_and_broadcast_reading(session, self.event_bus, reading_in, owner_id)
                self.readings_count += 1
                self.last_reading_time = utc_now()
                log.debug(
                    "USB reading saved: %s=%s %s (sensor_id=%s, owner_id=%s)",
                    sensor_type,
                    val_float,
                    unit,
                    sensor_id,
                    owner_id,
                )

                # HW-103 Surface Wetness: derive binary rain_detected from raw ADC (dry ~4095, wet ~3000)
                if sensor_type == "rain_raw":
                    is_wet = 1.0 if val_float <= self.settings.surface_wetness_adc_threshold else 0.0
                    derived_rain = ReadingIn(
                        sensor_id=sensor_id,
                        type="rain_detected",
                        value=is_wet,
                        unit="",
                        timestamp=now_aware.replace(tzinfo=None),
                        ingested_at=now_aware,
                        sensor_measurement_time=None,
                        sensor_measurement_status="unrecorded_mcu_clock",
                        source="esp32",
                        kind="measured",
                        quality="good",
                        is_simulated=False,
                        owner_id=owner_id,
                    )
                    try:
                        await save_and_broadcast_reading(session, self.event_bus, derived_rain, owner_id)
                    except Exception as exc:
                        log.warning("Failed to save derived rain_detected: %s", exc)

                # Water Level Sensor: derive percentage from raw ADC using calibration envelope
                if sensor_type == "water_level_raw":
                    raw_min = self.settings.water_level_adc_min
                    raw_max = self.settings.water_level_adc_max
                    span = max(1.0, raw_max - raw_min)
                    pct = max(0.0, min(100.0, ((val_float - raw_min) / span) * 100.0))
                    derived_water = ReadingIn(
                        sensor_id=sensor_id,
                        type="water_level_pct",
                        value=round(pct, 1),
                        unit="%",
                        timestamp=now_aware.replace(tzinfo=None),
                        ingested_at=now_aware,
                        sensor_measurement_time=None,
                        sensor_measurement_status="unrecorded_mcu_clock",
                        source="esp32",
                        kind="measured",
                        quality="good",
                        is_simulated=False,
                        owner_id=owner_id,
                    )
                    try:
                        await save_and_broadcast_reading(session, self.event_bus, derived_water, owner_id)
                    except Exception as exc:
                        log.warning("Failed to save derived water_level_pct: %s", exc)

            except Exception as exc:
                log.exception("Failed to save USB serial reading: %s", exc)
                self.errors_count += 1
