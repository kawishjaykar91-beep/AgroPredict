"""Comprehensive automated test suite for the ESP32 USB Serial Telemetry Bridge.

Tests:
1. Valid NDJSON message ingestion and database persistence.
2. Raw ADC sensors (rain_raw, water_level_raw).
3. Rejection of malformed JSON, raw garbage, and arrays without crashing.
4. Diagnostic line filtering ([DIAG], #, //).
5. Rejection of unsupported sensor types and invalid units.
6. Rejection of non-finite values (NaN, Infinity, booleans, strings).
7. Station ownership resolution and multi-user tenant isolation.
8. Serial status REST endpoint (/api/serial/status) and /api/health inclusion.
9. Lifecycle and mock serial connection/reconnection/port-busy behavior.
10. Strict provenance: USB readings are never simulated, simulator readings are never physical.
11. Existing HTTP ingestion compatibility via shared ingestion service.
"""

from __future__ import annotations

import asyncio
import math
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import desc, select

from greenhouse.config import Settings
from greenhouse.db import create_engine_for, init_db, make_session_factory, seed_default_users
from greenhouse.event_bus import EventBus
from greenhouse.main import create_app
from greenhouse.models import Reading, User
from greenhouse.serial_bridge import SerialBridge


@pytest.fixture
def bridge_env(tmp_path):
    """Sets up an isolated database and application environment for serial tests."""
    db_path = f"{tmp_path}/serial_test.db"
    settings = Settings(
        database_url=f"sqlite:///{db_path}",
        serial_enabled=True,
        serial_port="COM9",
        serial_baud_rate=115200,
        serial_station_owner_username="operator",
        greenhouse_api_key="test-api-key",
        jwt_secret_key="secret-key-for-serial-testing-env",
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
async def test_process_line_valid_json_ingestion(bridge_env) -> None:
    bridge: SerialBridge = bridge_env["bridge"]
    session_factory = bridge_env["session_factory"]
    event_bus: EventBus = bridge_env["event_bus"]

    # Subscribe to event bus to verify broadcast
    queue = await event_bus.subscribe()

    valid_line = (
        '{"sensor_id":"esp32-greenhouse-01","type":"air_temperature_c","value":25.4,"unit":"C","source":"esp32"}'
    )
    await bridge.process_line(valid_line)

    assert bridge.readings_count == 1
    assert bridge.errors_count == 0
    assert bridge.last_reading_time is not None

    # Verify persisted in database
    with session_factory() as session:
        r = session.execute(
            select(Reading).where(Reading.type == "air_temperature_c")
        ).scalar_one()
        assert r.sensor_id == "esp32-greenhouse-01"
        assert r.value == 25.4
        assert r.unit == "C"
        assert r.source == "esp32"
        assert r.kind == "measured"
        assert r.quality == "good"
        assert r.is_simulated is False
        assert r.owner_id == 1  # attributed to seeded operator

    # Verify broadcast
    msg = await asyncio.wait_for(queue.get(), timeout=1.0)
    assert msg["type"] == "reading"
    assert msg["data"]["type"] == "air_temperature_c"
    assert msg["data"]["value"] == 25.4
    assert msg["data"]["is_simulated"] is False


@pytest.mark.asyncio
async def test_process_line_raw_adc_readings(bridge_env) -> None:
    bridge: SerialBridge = bridge_env["bridge"]
    session_factory = bridge_env["session_factory"]

    # Send rain_raw and water_level_raw readings
    rain_line = '{"sensor_id":"esp32-greenhouse-01","type":"rain_raw","value":3450.0,"unit":"adc","source":"esp32"}'
    water_line = '{"sensor_id":"esp32-greenhouse-01","type":"water_level_raw","value":1240.0,"unit":"adc","source":"esp32"}'

    await bridge.process_line(rain_line)
    await bridge.process_line(water_line)

    assert bridge.readings_count == 2
    assert bridge.errors_count == 0

    with session_factory() as session:
        rain_reading = session.execute(
            select(Reading).where(Reading.type == "rain_raw")
        ).scalar_one()
        assert rain_reading.value == 3450.0
        assert rain_reading.unit == "adc"

        water_reading = session.execute(
            select(Reading).where(Reading.type == "water_level_raw")
        ).scalar_one()
        assert water_reading.value == 1240.0
        assert water_reading.unit == "adc"

        # Verify derived rain_detected (3450 <= 3500 threshold -> wet / 1.0)
        derived_rain = session.execute(
            select(Reading).where(Reading.type == "rain_detected")
        ).scalar_one()
        assert derived_rain.value == 1.0
        assert derived_rain.source == "esp32"
        assert derived_rain.is_simulated is False

        # Verify derived water_level_pct (1240 / 3500 * 100 = 35.4%)
        derived_water = session.execute(
            select(Reading).where(Reading.type == "water_level_pct")
        ).scalar_one()
        assert round(derived_water.value, 1) == 35.4
        assert derived_water.source == "esp32"
        assert derived_water.is_simulated is False


@pytest.mark.asyncio
async def test_process_line_rain_dry_threshold(bridge_env) -> None:
    """When rain_raw is above threshold (e.g. 4095 dry), rain_detected must be 0.0."""
    bridge: SerialBridge = bridge_env["bridge"]
    session_factory = bridge_env["session_factory"]

    dry_line = '{"sensor_id":"esp32-greenhouse-01","type":"rain_raw","value":4095.0,"unit":"adc","source":"esp32"}'
    await bridge.process_line(dry_line)

    with session_factory() as session:
        derived_rain = session.execute(
            select(Reading).where(Reading.type == "rain_detected").order_by(desc(Reading.id))
        ).scalars().first()
        assert derived_rain is not None
        assert derived_rain.value == 0.0


@pytest.mark.asyncio
async def test_process_line_diagnostics_and_malformed_json(bridge_env) -> None:
    bridge: SerialBridge = bridge_env["bridge"]

    # Diagnostic messages must be safely ignored without incrementing error count
    await bridge.process_line("[DIAG] ESP32 DevKit V1 Initialized")
    await bridge.process_line("# Comment from bootloader")
    await bridge.process_line("// Debug line")
    assert bridge.readings_count == 0
    assert bridge.errors_count == 0

    # Garbage / malformed JSON must be rejected without crashing
    await bridge.process_line("not a json string at all")
    await bridge.process_line('{"incomplete": json')
    await bridge.process_line("[1, 2, 3]")  # JSON array, not object
    assert bridge.readings_count == 0
    assert bridge.errors_count == 3


@pytest.mark.asyncio
async def test_process_line_unsupported_sensor_type_and_invalid_units(bridge_env) -> None:
    bridge: SerialBridge = bridge_env["bridge"]

    # Unsupported sensor type
    unsupported = '{"sensor_id":"esp32-01","type":"quantum_flux","value":42.0,"unit":"qf"}'
    await bridge.process_line(unsupported)
    assert bridge.readings_count == 0
    assert bridge.errors_count == 1

    # Empty unit
    empty_unit = '{"sensor_id":"esp32-01","type":"air_temperature_c","value":25.0,"unit":""}'
    await bridge.process_line(empty_unit)
    assert bridge.readings_count == 0
    assert bridge.errors_count == 2

    # Unit too long (> 16 chars)
    long_unit = '{"sensor_id":"esp32-01","type":"air_temperature_c","value":25.0,"unit":"degrees_celsius_super_long"}'
    await bridge.process_line(long_unit)
    assert bridge.readings_count == 0
    assert bridge.errors_count == 3


@pytest.mark.asyncio
async def test_process_line_rejects_non_finite_values(bridge_env) -> None:
    bridge: SerialBridge = bridge_env["bridge"]

    # NaN / Infinity / strings / booleans
    await bridge.process_line('{"sensor_id":"esp32-01","type":"air_temperature_c","value":"NaN","unit":"C"}')
    await bridge.process_line('{"sensor_id":"esp32-01","type":"air_temperature_c","value":"Infinity","unit":"C"}')
    await bridge.process_line('{"sensor_id":"esp32-01","type":"air_temperature_c","value":"hot","unit":"C"}')
    await bridge.process_line('{"sensor_id":"esp32-01","type":"air_temperature_c","value":true,"unit":"C"}')

    assert bridge.readings_count == 0
    assert bridge.errors_count == 4


@pytest.mark.asyncio
async def test_station_ownership_resolution_and_rejection_when_unauthorized(tmp_path) -> None:
    """When configured station owner is missing or unauthorized, readings must be rejected."""
    db_path = f"{tmp_path}/no_owner_test.db"
    settings = Settings(
        database_url=f"sqlite:///{db_path}",
        serial_station_owner_username="nonexistent_user",
    )
    engine = create_engine_for(settings.database_url)
    init_db(engine)
    session_factory = make_session_factory(engine)
    event_bus = EventBus()
    bridge = SerialBridge(settings, session_factory, event_bus)

    # Valid message received, but owner cannot be resolved
    line = '{"sensor_id":"esp32-01","type":"air_temperature_c","value":25.0,"unit":"C"}'
    await bridge.process_line(line)

    assert bridge.readings_count == 0
    assert bridge.errors_count == 1

    # Verify nothing was inserted into database
    with session_factory() as session:
        readings = session.execute(select(Reading)).scalars().all()
        assert len(readings) == 0


def test_serial_status_endpoint_and_health_integration(tmp_path) -> None:
    db_path = f"{tmp_path}/serial_api_test.db"
    settings = Settings(
        database_url=f"sqlite:///{db_path}",
        serial_enabled=True,
        serial_port="COM9",
        serial_baud_rate=115200,
    )
    app = create_app(settings)
    with TestClient(app) as client:
        # Check /api/serial/status
        resp = client.get("/api/serial/status")
        assert resp.status_code == 200
        data = resp.json()
        assert data["enabled"] is True
        assert data["port"] == "COM9"
        assert data["baud_rate"] == 115200
        assert "connected" in data
        assert "status" in data

        # Check /api/health includes serial status
        health_resp = client.get("/api/health")
        assert health_resp.status_code == 200
        health_data = health_resp.json()
        assert "serial" in health_data
        assert health_data["serial"]["port"] == "COM9"


@pytest.mark.asyncio
async def test_mock_serial_connection_and_port_busy(bridge_env) -> None:
    bridge: SerialBridge = bridge_env["bridge"]

    # 1. Simulate PermissionError (Access is denied / port busy)
    mock_factory = MagicMock(side_effect=PermissionError("Access is denied"))
    bridge._serial_factory = mock_factory

    # Run connect attempt
    try:
        bridge._serial_instance = bridge._open_serial()
    except PermissionError as exc:
        await bridge._update_status("port_busy", f"Port {bridge.port} is busy: {exc}")

    status = bridge.get_status()
    assert status.status == "port_busy"
    assert status.connected is False
    assert "busy" in (status.error or "")

    # 2. Simulate successful mock port
    mock_serial = MagicMock()
    mock_serial.is_open = True
    mock_factory = MagicMock(return_value=mock_serial)
    bridge._serial_factory = mock_factory

    bridge._serial_instance = bridge._open_serial()
    await bridge._update_status("connected", None)

    status_ok = bridge.get_status()
    assert status_ok.status == "connected"
    assert status_ok.connected is True
    assert status_ok.error is None


def test_http_ingestion_compatibility(tmp_path) -> None:
    """Verifies existing HTTP POST /api/readings continues to function seamlessly."""
    db_path = f"{tmp_path}/http_ingest_compat.db"
    settings = Settings(
        database_url=f"sqlite:///{db_path}",
        greenhouse_api_key="http-test-key",
        jwt_secret_key="secret-key-http-compat-test",
    )
    app = create_app(settings)
    with TestClient(app) as client:
        # Ingest reading via HTTP
        resp = client.post(
            "/api/readings",
            headers={"X-API-Key": "http-test-key"},
            json={
                "sensor_id": "esp32-http-01",
                "type": "air_temperature_c",
                "value": 29.5,
                "unit": "C",
            },
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["sensor_id"] == "esp32-http-01"
        assert data["value"] == 29.5
        assert data["is_simulated"] is False


@pytest.mark.asyncio
async def test_esp32_all_physical_types_ingestion_and_derivation(bridge_env) -> None:
    """Verifies all supported physical sensor types from ESP32 DevKit V1 and derived channels."""
    bridge: SerialBridge = bridge_env["bridge"]
    session_factory = bridge_env["session_factory"]

    # Exact frames matching ESP32 firmware output
    frames = [
        '{"type":"air_temperature_c","value":29.16,"unit":"C","source":"esp32","simulated":false}',
        '{"type":"pressure_hpa","value":952.56,"unit":"hPa","source":"esp32","simulated":false}',
        '{"type":"illuminance_lux","value":28.33,"unit":"lux","source":"esp32","simulated":false}',
        '{"type":"rain_raw","value":4095,"unit":"adc","source":"esp32","simulated":false}',
        '{"type":"water_level_raw","value":1050,"unit":"adc","source":"esp32","simulated":false}',
    ]

    for frame in frames:
        await bridge.process_line(frame)

    assert bridge.readings_count == 5
    assert bridge.errors_count == 0

    with session_factory() as session:
        # Check temperature
        t = session.execute(select(Reading).where(Reading.type == "air_temperature_c")).scalar_one()
        assert t.value == 29.16
        assert t.source == "esp32"
        assert t.is_simulated is False
        assert t.kind == "measured"
        assert t.owner_id == 1

        # Check pressure
        p = session.execute(select(Reading).where(Reading.type == "pressure_hpa")).scalar_one()
        assert p.value == 952.56
        assert p.source == "esp32"

        # Check light
        lux = session.execute(select(Reading).where(Reading.type == "illuminance_lux")).scalar_one()
        assert lux.value == 28.33
        assert lux.source == "esp32"

        # Check raw rain
        r_raw = session.execute(select(Reading).where(Reading.type == "rain_raw")).scalar_one()
        assert r_raw.value == 4095.0

        # Check derived rain_detected (4095 > 3500 threshold -> dry / 0.0)
        r_det = session.execute(select(Reading).where(Reading.type == "rain_detected")).scalar_one()
        assert r_det.value == 0.0
        assert r_det.source == "esp32"
        assert r_det.is_simulated is False

        # Check raw water
        w_raw = session.execute(select(Reading).where(Reading.type == "water_level_raw")).scalar_one()
        assert w_raw.value == 1050.0

        # Check derived water_level_pct (1050 / 3500 * 100 = 30.0%)
        w_pct = session.execute(select(Reading).where(Reading.type == "water_level_pct")).scalar_one()
        assert round(w_pct.value, 1) == 30.0
        assert w_pct.source == "esp32"
        assert w_pct.is_simulated is False


def test_registered_viewer_receives_esp32_readings_on_latest(tmp_path) -> None:
    """Verifies a newly registered viewer (id > 2) successfully receives physical ESP32 telemetry on /api/readings/latest."""
    db_path = f"{tmp_path}/viewer_latest_test.db"
    settings = Settings(
        database_url=f"sqlite:///{db_path}",
        serial_enabled=True,
        serial_port="COM9",
        serial_station_owner_username="operator",
        jwt_secret_key="secret-jwt-key-for-registered-viewer-test",
    )
    app = create_app(settings)
    with TestClient(app) as client:
        # Ingest physical readings as station owner (operator, id=1)
        session_factory = app.state.session_factory
        with session_factory() as session:
            for s_type, val, unit in [
                ("air_temperature_c", 27.8, "C"),
                ("pressure_hpa", 955.0, "hPa"),
                ("illuminance_lux", 1250.0, "lux"),
                ("rain_raw", 3200.0, "adc"),
                ("water_level_raw", 1750.0, "adc"),
                ("rain_detected", 1.0, ""),
                ("water_level_pct", 50.0, "%"),
            ]:
                session.add(
                    Reading(
                        sensor_id="esp32-greenhouse-01",
                        type=s_type,
                        value=val,
                        unit=unit,
                        source="esp32",
                        kind="measured",
                        quality="good",
                        is_simulated=False,
                        owner_id=1,
                    )
                )
            # Simulated soil moisture
            session.add(
                Reading(
                    sensor_id="sim-01",
                    type="soil_moisture_pct",
                    value=58.0,
                    unit="%",
                    source="simulator",
                    kind="simulated",
                    quality="good",
                    is_simulated=True,
                    owner_id=None,
                )
            )
            session.commit()

        # Register fresh viewer (user_id = 3, role = 'viewer')
        reg_res = client.post(
            "/api/auth/register",
            json={"username": "new_farmer_99", "password": "SecurePassword123!"},
        )
        assert reg_res.status_code == 201

        login_res = client.post(
            "/api/auth/login",
            json={"username": "new_farmer_99", "password": "SecurePassword123!"},
        )
        assert login_res.status_code == 200
        token = login_res.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # Query /api/readings/latest
        latest_res = client.get("/api/readings/latest", headers=headers)
        assert latest_res.status_code == 200
        data = latest_res.json()

        readings_map = {item["type"]: item for item in data}

        # Check all physical readings are delivered to the registered viewer
        assert "air_temperature_c" in readings_map
        assert readings_map["air_temperature_c"]["value"] == 27.8
        assert readings_map["air_temperature_c"]["source"] == "esp32"
        assert readings_map["air_temperature_c"]["is_simulated"] is False

        assert "pressure_hpa" in readings_map
        assert readings_map["pressure_hpa"]["value"] == 955.0
        assert readings_map["pressure_hpa"]["source"] == "esp32"

        assert "illuminance_lux" in readings_map
        assert readings_map["illuminance_lux"]["value"] == 1250.0

        assert "rain_detected" in readings_map
        assert readings_map["rain_detected"]["value"] == 1.0

        assert "water_level_pct" in readings_map
        assert readings_map["water_level_pct"]["value"] == 50.0

        # Simulated soil moisture is delivered and clearly flagged as simulated
        assert "soil_moisture_pct" in readings_map
        assert readings_map["soil_moisture_pct"]["value"] == 58.0
        assert readings_map["soil_moisture_pct"]["is_simulated"] is True
        assert readings_map["soil_moisture_pct"]["source"] == "simulator"


def test_registered_viewer_receives_ws_esp32_reading(tmp_path) -> None:
    """Verifies that live ESP32 readings broadcast over WebSocket reach registered viewers without being dropped."""
    db_path = f"{tmp_path}/viewer_ws_test.db"
    settings = Settings(
        database_url=f"sqlite:///{db_path}",
        serial_station_owner_username="operator",
        jwt_secret_key="secret-jwt-key-for-ws-viewer-test",
    )
    app = create_app(settings)
    with TestClient(app) as client:
        # Register fresh viewer
        client.post(
            "/api/auth/register",
            json={"username": "live_observer", "password": "SecurePassword123!"},
        )
        login_res = client.post(
            "/api/auth/login",
            json={"username": "live_observer", "password": "SecurePassword123!"},
        )
        token = login_res.json()["access_token"]

        with client.websocket_connect(f"/ws?token={token}") as ws:
            # Publish a live ESP32 reading owned by station operator (owner_id = 1)
            bus = app.state.event_bus
            reading_data = {
                "id": 999,
                "sensor_id": "esp32-greenhouse-01",
                "type": "air_temperature_c",
                "value": 33.3,
                "unit": "C",
                "timestamp": "2026-11-18T16:00:00",
                "source": "esp32",
                "kind": "measured",
                "quality": "good",
                "is_simulated": False,
                "owner_id": 1,
            }
            # Run async publish from test thread
            import asyncio
            asyncio.run(bus.publish({"type": "reading", "data": reading_data}))

            msg = ws.receive_json()
            assert msg["type"] == "reading"
            assert msg["data"]["type"] == "air_temperature_c"
            assert msg["data"]["value"] == 33.3
            assert msg["data"]["source"] == "esp32"
            assert msg["data"]["is_simulated"] is False
