"""Tests for BackgroundWorkers (automatic weather sync and soil moisture simulation)."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

import pytest
from sqlalchemy import select

from greenhouse.background_workers import BackgroundWorkers
from greenhouse.config import Settings
from greenhouse.db import create_engine_for, init_db, make_session_factory, seed_default_users
from greenhouse.event_bus import EventBus
from greenhouse.models import Reading, WeatherObservation


@pytest.fixture
def worker_env(tmp_path):
    """Isolated environment for testing background workers."""
    db_path = f"{tmp_path}/workers_test.db"
    settings = Settings(
        database_url=f"sqlite:///{db_path}",
        background_workers_enabled=True,
        simulate_faulty_sensors=True,
        serial_station_owner_username="operator",
    )
    engine = create_engine_for(settings.database_url)
    init_db(engine)
    seed_default_users(engine, settings)
    session_factory = make_session_factory(engine)
    event_bus = EventBus()
    workers = BackgroundWorkers(settings, session_factory, event_bus)
    return {
        "settings": settings,
        "session_factory": session_factory,
        "event_bus": event_bus,
        "workers": workers,
    }


@pytest.mark.asyncio
async def test_soil_simulation_emits_fresh_simulated_reading(worker_env) -> None:
    workers: BackgroundWorkers = worker_env["workers"]
    session_factory = worker_env["session_factory"]

    # Execute one simulation step
    await workers.simulate_soil_once()

    with session_factory() as session:
        soil = session.execute(
            select(Reading).where(Reading.type == "soil_moisture_pct")
        ).scalar_one()

        assert soil.is_simulated is True
        assert soil.source == "simulator"
        assert soil.kind == "simulated"
        assert soil.quality == "good"
        assert 45.0 <= soil.value <= 75.0
        # Timestamp must be current (within last 5 seconds)
        age = (datetime.now(UTC).replace(tzinfo=None) - soil.timestamp).total_seconds()
        assert age < 5.0


@pytest.mark.asyncio
async def test_soil_simulation_suspends_when_physical_sensor_present(worker_env) -> None:
    workers: BackgroundWorkers = worker_env["workers"]
    session_factory = worker_env["session_factory"]
    now = datetime.now(UTC).replace(tzinfo=None)

    # Insert a real physical reading
    with session_factory() as session:
        physical = Reading(
            sensor_id="esp32-greenhouse-01",
            type="soil_moisture_pct",
            value=61.5,
            unit="%",
            timestamp=now,
            source="esp32",
            kind="measured",
            quality="good",
            is_simulated=False,
            owner_id=1,
        )
        session.add(physical)
        session.commit()

    # Simulation should detect the physical reading and not emit simulated data
    await workers.simulate_soil_once()

    with session_factory() as session:
        readings = session.execute(
            select(Reading).where(Reading.type == "soil_moisture_pct")
        ).scalars().all()
        assert len(readings) == 1
        assert readings[0].is_simulated is False


@pytest.mark.asyncio
async def test_weather_sync_emits_rainfall_mm_and_observations(worker_env) -> None:
    workers: BackgroundWorkers = worker_env["workers"]
    session_factory = worker_env["session_factory"]

    fake_weather = {
        "temperature_2m": 24.5,
        "relative_humidity_2m": 65.0,
        "precipitation": 1.5,
        "wind_speed_10m": 8.0,
        "cloud_cover": 40.0,
        "weather_code": 3,
        "observed_at": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
        "retrieved_at": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
    }

    with patch("greenhouse.weather.get_current", return_value=fake_weather):
        await workers.sync_weather_once()

    with session_factory() as session:
        # Check rainfall_mm reading
        rainfall = session.execute(
            select(Reading).where(Reading.type == "rainfall_mm")
        ).scalar_one()

        assert rainfall.value == 1.5
        assert rainfall.unit == "mm"
        assert rainfall.source == "open-meteo"
        assert rainfall.kind == "observed"
        assert rainfall.is_simulated is False
        assert rainfall.quality == "good"

        # Check weather_observations persisted
        obs = session.execute(
            select(WeatherObservation).where(WeatherObservation.obs_type == "precipitation")
        ).scalar_one()
        assert obs.value == 1.5
        assert obs.provider == "open-meteo"
