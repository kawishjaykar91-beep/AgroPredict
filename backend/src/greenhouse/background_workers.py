"""Background Workers for Automatic Weather Sync and Sensor Simulation.

Manages periodic background tasks running inside the FastAPI application lifespan:
1. WeatherSyncWorker:
   - Periodically fetches current weather conditions from Open-Meteo.
   - Persists records into `weather_observations`.
   - Persists and broadcasts a fresh `rainfall_mm` reading with source="open-meteo",
     kind="observed", is_simulated=False, and actual observation timestamp.
2. SoilSimulationWorker:
   - When physical soil moisture is missing/faulty, periodically generates a bounded,
     realistic random-walk reading tagged is_simulated=True, source="simulator",
     kind="simulated", with fresh UTC timestamps.
   - Clearly separated from physical hardware readings.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
import logging
import random
from typing import Any

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from greenhouse.config import Settings
from greenhouse.event_bus import EventBus
from greenhouse.ingestion_service import save_and_broadcast_reading
from greenhouse.models import CropConfig, Reading, WeatherObservation, utc_now
from greenhouse.schemas import ReadingIn
from greenhouse import weather

log = logging.getLogger(__name__)


class BackgroundWorkers:
    """Orchestrates background tasks during the application lifespan."""

    def __init__(
        self,
        settings: Settings,
        session_factory: Any,
        event_bus: EventBus,
    ) -> None:
        self.settings = settings
        self.session_factory = session_factory
        self.event_bus = event_bus

        self._running: bool = False
        self._weather_task: asyncio.Task[None] | None = None
        self._soil_task: asyncio.Task[None] | None = None

        self._current_sim_soil: float = 58.2
        self._rng = random.Random(42)

    async def start(self) -> None:
        """Start background workers."""
        if self._running or not self.settings.background_workers_enabled:
            return
        self._running = True
        self._weather_task = asyncio.create_task(self._weather_loop(), name="weather_sync_worker")
        if self.settings.simulate_faulty_sensors:
            self._soil_task = asyncio.create_task(self._soil_simulation_loop(), name="soil_simulation_worker")
        log.info("Background workers started (weather_sync=True, soil_sim=%s)", self.settings.simulate_faulty_sensors)

    async def stop(self) -> None:
        """Stop background workers cleanly."""
        self._running = False
        for task in (self._weather_task, self._soil_task):
            if task and not task.done():
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass
        log.info("Background workers stopped.")

    async def _weather_loop(self) -> None:
        """Periodic loop to fetch and persist Open-Meteo weather and rainfall_mm."""
        interval = max(60, self.settings.weather_refresh_interval_seconds)
        while self._running:
            try:
                await self.sync_weather_once()
            except Exception as exc:
                log.warning("Background weather sync encountered error: %s", exc)

            try:
                await asyncio.sleep(interval)
            except asyncio.CancelledError:
                break

    async def sync_weather_once(self) -> None:
        """Fetch current Open-Meteo weather and update weather_observations and rainfall_mm."""
        lat = 20.5937
        lon = 78.9629

        with self.session_factory() as session:
            cfg = session.execute(select(CropConfig).limit(1)).scalar_one_or_none()
            if cfg and cfg.latitude and cfg.longitude:
                lat = cfg.latitude
                lon = cfg.longitude

        # Fetch in thread pool to avoid blocking asyncio event loop
        wx = await asyncio.to_thread(weather.get_current, lat, lon, bypass_cache=True)
        if not wx:
            log.debug("Weather sync: Open-Meteo unavailable.")
            return

        retrieved_raw = wx.get("retrieved_at")
        observed_raw = wx.get("observed_at")
        now_utc = datetime.now(UTC)

        retrieved_dt = datetime.fromisoformat(retrieved_raw.replace("Z", "+00:00")) if retrieved_raw else now_utc
        observed_dt = datetime.fromisoformat(observed_raw.replace("Z", "+00:00")) if observed_raw else retrieved_dt

        with self.session_factory() as session:
            # 1. Persist WeatherObservations
            for obs_type in ["temperature_2m", "relative_humidity_2m", "precipitation", "wind_speed_10m", "cloud_cover", "weather_code"]:
                val = wx.get(obs_type)
                if val is not None:
                    unit = "C" if obs_type == "temperature_2m" else "%" if "humidity" in obs_type or "cloud" in obs_type else "mm" if "precip" in obs_type else "km/h" if "wind" in obs_type else ""
                    obs = WeatherObservation(
                        provider="open-meteo",
                        obs_type=obs_type,
                        value=float(val),
                        unit=unit,
                        observed_at=observed_dt.replace(tzinfo=None),
                        retrieved_at=retrieved_dt.replace(tzinfo=None),
                        kind="observed",
                        latitude=lat,
                        longitude=lon,
                    )
                    session.add(obs)

            # 2. Persist & broadcast rainfall_mm Reading
            precip_val = float(wx.get("precipitation") or 0.0)
            age_s = (now_utc - observed_dt).total_seconds()
            quality = "good" if age_s <= 3600.0 else "stale"

            reading_in = ReadingIn(
                sensor_id="open-meteo",
                type="rainfall_mm",
                value=precip_val,
                unit="mm",
                timestamp=observed_dt.replace(tzinfo=None),
                retrieved_at=retrieved_dt.replace(tzinfo=None),
                source="open-meteo",
                kind="observed",
                quality=quality,
                is_simulated=False,
                owner_id=None,
            )
            try:
                await save_and_broadcast_reading(session, self.event_bus, reading_in, owner_id=None)
                log.info("Synced Open-Meteo weather: precipitation=%.1f mm (observed_at=%s)", precip_val, observed_dt.isoformat())
            except Exception as e:
                log.warning("Failed to save rainfall_mm reading: %s", e)

    async def _soil_simulation_loop(self) -> None:
        """Periodic loop to simulate soil moisture when physical probe is faulty."""
        # Initial short delay so server can finish startup
        await asyncio.sleep(1.0)
        while self._running:
            try:
                await self.simulate_soil_once()
            except Exception as exc:
                log.warning("Soil simulation loop error: %s", exc)

            try:
                await asyncio.sleep(15.0)  # 15-second simulation step
            except asyncio.CancelledError:
                break

    async def simulate_soil_once(self) -> None:
        """Generate one periodic simulated soil moisture reading with fresh timestamp."""
        now = datetime.now(UTC)
        cutoff = now.replace(tzinfo=None) - timedelta(minutes=2)

        with self.session_factory() as session:
            # Check if physical sensor has reported recently
            has_physical = session.execute(
                select(Reading)
                .where(
                    Reading.type == "soil_moisture_pct",
                    Reading.is_simulated.is_(False),
                    Reading.timestamp >= cutoff,
                )
            ).first()

            if has_physical:
                # Real sensor is working; suspend simulation
                return

            # Advance bounded random walk
            step = self._rng.uniform(-0.25, 0.25)
            self._current_sim_soil = round(max(45.0, min(75.0, self._current_sim_soil + step)), 1)

            reading_in = ReadingIn(
                sensor_id="sim-soil-01",
                type="soil_moisture_pct",
                value=self._current_sim_soil,
                unit="%",
                timestamp=now.replace(tzinfo=None),
                ingested_at=now,
                sensor_measurement_time=now,
                sensor_measurement_status="available",
                source="simulator",
                kind="simulated",
                quality="good",
                is_simulated=True,
                owner_id=None,
            )

            await save_and_broadcast_reading(session, self.event_bus, reading_in, owner_id=None)
            log.debug("Simulated soil moisture emitted: %.1f%%", self._current_sim_soil)
