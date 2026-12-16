"""Gate 1 Telemetry Integrity & Prediction Input Isolation Test Suite.

Verifies:
1. Seven-Timestamp semantics:
   - Ingestion time (ingested_at) is captured as timezone-aware UTC.
   - ESP32 hardware telemetry has sensor_measurement_time = None.
   - ESP32 sensor_measurement_status reports 'unrecorded_mcu_clock'.
   - Non-ESP32 records report 'available' and match timestamp.
   - Compatibility: timestamp and created_at remain naive UTC for database storage.
2. Dynamic ORM and Pydantic serialization:
   - ReadingOut exposes ingested_at, sensor_measurement_time, sensor_measurement_status.
   - JSON serialization renders UTC ISO-8601 strings with trailing 'Z' and None as null.
3. Raw ADC passthrough:
   - rain_raw (0-4095, unit adc) passes through untouched.
   - water_level_raw (0-4095, unit adc) passes through untouched.
4. Soil-moisture isolation:
   - Live ESP32 frames with type='soil_moisture_pct' are dropped/ignored with a warning log.
   - InputBundle._process_sensor never falls back to public simulator data for soil moisture.
   - InputBundle.soil_moisture_pct is None with provenance 'unavailable' and quality 'missing'.
   - Forecast endpoint marks 'Local soil moisture missing' rather than using simulator fallback.
   - Historical simulator rows in database are preserved without deletion.
5. Other environmental inputs continue to work as expected.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
import logging
from pathlib import Path
import sqlite3

import pytest
from sqlalchemy import select

from greenhouse.config import Settings
from greenhouse.db import create_engine_for, init_db, make_session_factory, seed_default_users
from greenhouse.event_bus import EventBus
from greenhouse.models import CropConfig, Reading, User, utc_now
from greenhouse.risk_engine import assess_crop
from greenhouse.routes.agriculture import _build_input_bundle
from greenhouse.schemas import ReadingIn, ReadingOut
from greenhouse.serial_bridge import SerialBridge


@pytest.fixture
def gate1_env(tmp_path):
    """Sets up an isolated database and application environment for Gate 1 tests."""
    db_path = f"{tmp_path}/gate1_test.db"
    settings = Settings(
        database_url=f"sqlite:///{db_path}",
        serial_enabled=True,
        serial_port="COM9",
        serial_baud_rate=115200,
        serial_station_owner_username="operator",
        greenhouse_api_key="gate1-api-key",
        jwt_secret_key="secret-key-for-gate1-testing-environment",
    )
    engine = create_engine_for(settings.database_url)
    init_db(engine)
    seed_default_users(engine, settings)
    session_factory = make_session_factory(engine)
    event_bus = EventBus()
    bridge = SerialBridge(settings, session_factory, event_bus)
    return {
        "settings": settings,
        "engine": engine,
        "session_factory": session_factory,
        "event_bus": event_bus,
        "bridge": bridge,
    }


@pytest.mark.asyncio
async def test_esp32_ingestion_seven_timestamp_provenance(gate1_env) -> None:
    """ESP32 ingestion must record ingested_at, sensor_measurement_time=None, and unrecorded_mcu_clock."""
    bridge: SerialBridge = gate1_env["bridge"]
    session_factory = gate1_env["session_factory"]

    valid_frame = (
        '{"sensor_id":"esp32-greenhouse-01","type":"air_temperature_c","value":24.8,"unit":"C"}'
    )
    await bridge.process_line(valid_frame)

    assert bridge.readings_count == 1
    assert bridge.errors_count == 0

    with session_factory() as session:
        r = session.execute(
            select(Reading).where(Reading.type == "air_temperature_c")
        ).scalar_one()

        # Database storage compatibility: naive UTC
        assert r.timestamp.tzinfo is None
        assert r.created_at.tzinfo is None

        # Seven-Timestamp provenance properties (source-aware)
        assert r.ingested_at.tzinfo is not None  # Timezone-aware UTC
        assert r.sensor_measurement_time is None  # MCU clock is unrecorded
        assert r.sensor_measurement_status == "unrecorded_mcu_clock"


@pytest.mark.asyncio
async def test_non_esp32_provenance_contract(gate1_env) -> None:
    """Non-ESP32 records must report sensor_measurement_status='available' and match timestamp."""
    session_factory = gate1_env["session_factory"]
    now = utc_now()

    with session_factory() as session:
        # Simulator reading
        sim_reading = Reading(
            sensor_id="sim-01",
            type="air_temperature_c",
            value=22.0,
            unit="C",
            timestamp=now,
            source="simulator",
            kind="simulated",
            quality="good",
            is_simulated=True,
            owner_id=None,
        )
        # Manual reading
        manual_reading = Reading(
            sensor_id="manual-01",
            type="water_level_pct",
            value=75.0,
            unit="%",
            timestamp=now,
            source="manual",
            kind="measured",
            quality="good",
            is_simulated=False,
            owner_id=1,
        )
        session.add_all([sim_reading, manual_reading])
        session.commit()

        # Verify simulator provenance
        session.refresh(sim_reading)
        assert sim_reading.sensor_measurement_status == "available"
        assert sim_reading.sensor_measurement_time is not None
        assert sim_reading.sensor_measurement_time.tzinfo is not None

        # Verify manual provenance
        session.refresh(manual_reading)
        assert manual_reading.sensor_measurement_status == "available"
        assert manual_reading.sensor_measurement_time is not None


def test_reading_out_and_json_serialization(gate1_env) -> None:
    """ReadingOut schema must dynamically expose provenance fields in object and JSON form."""
    session_factory = gate1_env["session_factory"]
    now = utc_now()

    with session_factory() as session:
        esp_reading = Reading(
            sensor_id="esp32-greenhouse-01",
            type="air_temperature_c",
            value=25.0,
            unit="C",
            timestamp=now,
            source="esp32",
            kind="measured",
            quality="good",
            is_simulated=False,
            owner_id=1,
        )
        sim_reading = Reading(
            sensor_id="sim-01",
            type="air_temperature_c",
            value=21.5,
            unit="C",
            timestamp=now,
            source="simulator",
            kind="simulated",
            quality="good",
            is_simulated=True,
            owner_id=None,
        )
        session.add_all([esp_reading, sim_reading])
        session.commit()
        session.refresh(esp_reading)
        session.refresh(sim_reading)

        # Validate ESP32 via ReadingOut
        esp_out = ReadingOut.model_validate(esp_reading)
        assert esp_out.sensor_measurement_time is None
        assert esp_out.sensor_measurement_status == "unrecorded_mcu_clock"
        assert esp_out.ingested_at is not None

        esp_json = esp_out.model_dump(mode="json")
        assert esp_json["sensor_measurement_time"] is None
        assert esp_json["sensor_measurement_status"] == "unrecorded_mcu_clock"
        assert esp_json["ingested_at"].endswith("Z")

        # Validate Simulator via ReadingOut
        sim_out = ReadingOut.model_validate(sim_reading)
        assert sim_out.sensor_measurement_time is not None
        assert sim_out.sensor_measurement_status == "available"

        sim_json = sim_out.model_dump(mode="json")
        assert sim_json["sensor_measurement_time"].endswith("Z")
        assert sim_json["sensor_measurement_status"] == "available"


@pytest.mark.asyncio
async def test_raw_adc_telemetry_passthrough(gate1_env) -> None:
    """Raw ADC counts for rain_raw and water_level_raw must pass through without conversion."""
    bridge: SerialBridge = gate1_env["bridge"]
    session_factory = gate1_env["session_factory"]

    # 1. rain_raw
    rain_frame = '{"sensor_id":"esp32-greenhouse-01","type":"rain_raw","value":3450,"unit":"adc"}'
    await bridge.process_line(rain_frame)

    # 2. water_level_raw
    water_frame = '{"sensor_id":"esp32-greenhouse-01","type":"water_level_raw","value":1620,"unit":"adc"}'
    await bridge.process_line(water_frame)

    assert bridge.readings_count == 2
    assert bridge.errors_count == 0

    with session_factory() as session:
        r_rain = session.execute(
            select(Reading).where(Reading.type == "rain_raw")
        ).scalar_one()
        assert r_rain.value == 3450.0
        assert r_rain.unit == "adc"

        r_water = session.execute(
            select(Reading).where(Reading.type == "water_level_raw")
        ).scalar_one()
        assert r_water.value == 1620.0
        assert r_water.unit == "adc"


@pytest.mark.asyncio
async def test_soil_moisture_isolation_drops_live_frame(gate1_env, caplog) -> None:
    """Live ESP32 frames with type='soil_moisture_pct' must be dropped with a warning log."""
    bridge: SerialBridge = gate1_env["bridge"]
    session_factory = gate1_env["session_factory"]

    soil_frame = '{"sensor_id":"esp32-greenhouse-01","type":"soil_moisture_pct","value":52.3,"unit":"%"}'
    with caplog.at_level(logging.WARNING):
        await bridge.process_line(soil_frame)

    # Must NOT increment readings_count
    assert bridge.readings_count == 0

    # Must log isolation warning
    assert any("Capacitive soil moisture sensor is faulty/isolated; dropping live frame" in m for m in caplog.messages)

    # Database must contain 0 rows for soil_moisture_pct
    with session_factory() as session:
        rows = session.execute(
            select(Reading).where(Reading.type == "soil_moisture_pct")
        ).scalars().all()
        assert len(rows) == 0


@pytest.mark.asyncio
async def test_rejection_of_non_finite_values(gate1_env) -> None:
    """Non-finite numeric values (NaN, Infinity, -Infinity) must be rejected."""
    bridge: SerialBridge = gate1_env["bridge"]

    nan_frame = '{"sensor_id":"esp32-greenhouse-01","type":"air_temperature_c","value":NaN,"unit":"C"}'
    inf_frame = '{"sensor_id":"esp32-greenhouse-01","type":"air_temperature_c","value":Infinity,"unit":"C"}'

    await bridge.process_line(nan_frame)
    await bridge.process_line(inf_frame)

    assert bridge.readings_count == 0
    assert bridge.errors_count == 2


def test_input_bundle_soil_moisture_isolation(gate1_env) -> None:
    """InputBundle must return soil_moisture_pct=None and never fall back to simulator data."""
    session_factory = gate1_env["session_factory"]
    now = utc_now()

    with session_factory() as session:
        # Seed historical public reference data (simulated soil moisture, owner_id=None)
        sim_soil = Reading(
            sensor_id="sim-soil-01",
            type="soil_moisture_pct",
            value=48.0,
            unit="%",
            timestamp=now,
            source="simulator",
            kind="simulated",
            quality="good",
            is_simulated=True,
            owner_id=None,
        )
        # Seed valid live temperature reading owned by operator
        live_temp = Reading(
            sensor_id="esp32-greenhouse-01",
            type="air_temperature_c",
            value=26.5,
            unit="C",
            timestamp=now,
            source="esp32",
            kind="measured",
            quality="good",
            is_simulated=False,
            owner_id=1,
        )
        session.add_all([sim_soil, live_temp])
        session.commit()

        # Build input bundle for operator (user_id=1)
        cfg = CropConfig(field_id="field-1", crop_id="rice", latitude=20.5937, longitude=78.9629)
        bundle = _build_input_bundle(session, cfg, user_id=1)

        # Temperature is available from live hardware
        assert bundle.air_temperature_c == 26.5

        # Soil moisture MUST be None despite public simulator data in database
        assert bundle.soil_moisture_pct is None

        # Provenance for soil_moisture_pct must indicate unavailable
        soil_prov = next((p for p in bundle.data_provenance if p.sensor_type == "soil_moisture_pct"), None)
        assert soil_prov is not None
        assert soil_prov.source == "unavailable"
        assert soil_prov.quality == "missing"
        assert soil_prov.timestamp is None

        # Verify downstream risk engine handles missing soil moisture gracefully
        risk_summary = assess_crop("rice", bundle)
        assert "soil moisture" in risk_summary["missing_inputs"]

        # Historical simulator row must remain untouched in the database
        db_sim = session.execute(
            select(Reading).where(Reading.sensor_id == "sim-soil-01")
        ).scalar_one_or_none()
        assert db_sim is not None
        assert db_sim.value == 48.0
        assert db_sim.is_simulated is True


def test_production_sqlite_database_simulator_preservation() -> None:
    """Verifies that the historical 1,010 simulator rows in greenhouse.db remain intact and uncorrupted."""
    db_file = Path(__file__).resolve().parent.parent / "data" / "greenhouse.db"
    if not db_file.exists():
        pytest.skip("Production database file not found at expected path")

    conn = sqlite3.connect(str(db_file))
    cursor = conn.cursor()

    # Total readings
    cursor.execute("SELECT COUNT(*) FROM readings")
    total_count = cursor.fetchone()[0]
    assert total_count >= 17455

    # Simulated readings count must be preserved (at least 1,148 total simulated rows, at least 1,010 historical soil_moisture_pct)
    cursor.execute("SELECT COUNT(*) FROM readings WHERE is_simulated = 1")
    sim_count = cursor.fetchone()[0]
    assert sim_count >= 1148

    cursor.execute("SELECT COUNT(*) FROM readings WHERE is_simulated = 1 AND type = 'soil_moisture_pct'")
    sim_sm_count = cursor.fetchone()[0]
    assert sim_sm_count >= 1010

    # Zero live ESP32 soil_moisture_pct readings must exist
    cursor.execute("SELECT COUNT(*) FROM readings WHERE source = 'esp32' AND type = 'soil_moisture_pct'")
    esp_soil_count = cursor.fetchone()[0]
    assert esp_soil_count == 0

    conn.close()


def test_forecast_soil_moisture_isolation(gate1_env, monkeypatch) -> None:
    """Forecast endpoint must not use simulator soil moisture fallback."""
    from fastapi.testclient import TestClient
    from greenhouse.main import create_app
    import greenhouse.weather as weather

    app = create_app(gate1_env["settings"])
    client = TestClient(app)

    now = datetime.now(UTC)

    # Seed public reference simulated soil moisture (owner_id=None)
    with gate1_env["session_factory"]() as session:
        sim_soil = Reading(
            sensor_id="sim-soil-public",
            type="soil_moisture_pct",
            value=65.0,
            unit="%",
            timestamp=utc_now(),
            source="simulator",
            kind="simulated",
            quality="good",
            is_simulated=True,
            owner_id=None,
        )
        session.add(sim_soil)
        session.commit()

    # Mock weather forecast
    monkeypatch.setattr(weather, "get_forecast", lambda lat, lon, days: [
        {
            "time": (now + timedelta(hours=i)).isoformat().replace("+00:00", ""),
            "temperature_2m": 26.0,
            "relative_humidity_2m": 80.0,
            "precipitation": 0.0,
            "wind_speed_10m": 5.0,
            "cloud_cover": 10.0,
            "weather_code": 0
        } for i in range(2)
    ])

    # Log in as operator
    login_resp = client.post("/api/auth/login", json={"username": "operator", "password": "operator123"})
    assert login_resp.status_code == 200
    token = login_resp.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    resp = client.get("/api/risk/rice/forecast?hours=2", headers=headers)
    assert resp.status_code == 200
    fdata = resp.json()
    assert len(fdata) >= 1
    assumptions = fdata[0]["scenario_assumptions"]
    assert "Local soil moisture missing" in assumptions
    assert not any("Local soil moisture held constant" in a for a in assumptions)


def test_reading_in_provenance_validation() -> None:
    """ReadingIn accepts timezone-aware or naive datetimes and ensures UTC awareness on provenance fields."""
    now_aware = datetime.now(UTC)
    payload = ReadingIn(
        sensor_id="esp32-01",
        type="air_temperature_c",
        value=24.0,
        unit="C",
        timestamp=now_aware,
        ingested_at=now_aware,
        sensor_measurement_time=None,
        sensor_measurement_status="unrecorded_mcu_clock",
    )
    assert payload.timestamp.tzinfo is None  # normalized to naive UTC for db
    assert payload.ingested_at.tzinfo is not None  # timezone-aware UTC preserved
    assert payload.sensor_measurement_time is None
    assert payload.sensor_measurement_status == "unrecorded_mcu_clock"
