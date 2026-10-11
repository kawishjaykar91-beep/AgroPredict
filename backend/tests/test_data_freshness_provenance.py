"""Tests for data freshness, sensor simulation, and weather integration provenance."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
import random
import pytest

from greenhouse.schemas import ReadingIn
from greenhouse.simulator import (
    SENSOR_SPECS,
    SensorSpec,
    SensorState,
    Simulator,
    build_payload,
)


def test_fresh_simulated_soil_moisture_provenance(operator_client) -> None:
    """Fresh simulated soil-moisture readings are shown as current and simulated."""
    spec = next(s for s in SENSOR_SPECS if s.sensor_type == "soil_moisture_pct")
    state = SensorState.from_spec(spec)
    rng = random.Random(42)
    state.step(rng)

    payload = build_payload("esp32-sim-01", state)
    assert payload["type"] == "soil_moisture_pct"
    assert payload["source"] == "simulator"
    assert payload["kind"] == "simulated"
    assert payload["is_simulated"] is True
    assert payload["quality"] == "good"
    assert payload["timestamp"] is not None

    resp = operator_client.post("/api/readings", json=payload)
    assert resp.status_code == 201
    reading = resp.json()
    assert reading["is_simulated"] is True
    assert reading["source"] == "simulator"
    assert reading["quality"] == "good"
    assert reading["timestamp"].endswith("Z")

    # Verify latest returns it
    latest_resp = operator_client.get("/api/readings/latest")
    assert latest_resp.status_code == 200
    latest = next(r for r in latest_resp.json() if r["type"] == "soil_moisture_pct")
    assert latest["is_simulated"] is True
    assert latest["source"] == "simulator"
    assert latest["quality"] == "good"


def test_newer_readings_win_over_older(operator_client) -> None:
    """Newer readings win over older records in latest_readings."""
    t_old = (datetime.now(UTC) - timedelta(minutes=10)).isoformat()
    t_new = (datetime.now(UTC) - timedelta(minutes=1)).isoformat()

    # Ingest old reading
    r1 = operator_client.post("/api/readings", json={
        "sensor_id": "esp32-sim-01",
        "type": "soil_moisture_pct",
        "value": 45.0,
        "unit": "%",
        "timestamp": t_old,
        "source": "simulator",
        "kind": "simulated",
        "is_simulated": True,
    })
    assert r1.status_code == 201

    # Ingest newer reading
    r2 = operator_client.post("/api/readings", json={
        "sensor_id": "esp32-sim-01",
        "type": "soil_moisture_pct",
        "value": 55.0,
        "unit": "%",
        "timestamp": t_new,
        "source": "simulator",
        "kind": "simulated",
        "is_simulated": True,
    })
    assert r2.status_code == 201

    latest_resp = operator_client.get("/api/readings/latest")
    assert latest_resp.status_code == 200
    latest = next(r for r in latest_resp.json() if r["type"] == "soil_moisture_pct")
    assert latest["value"] == 55.0


def test_rainfall_observation_and_fetch_timestamps(operator_client, monkeypatch) -> None:
    """Rainfall uses the correct Open-Meteo observation timestamp, and fetch time is distinguishable."""
    obs_time = (datetime.now(UTC) - timedelta(minutes=5)).isoformat().replace("+00:00", "Z")
    ret_time = datetime.now(UTC).isoformat().replace("+00:00", "Z")

    import greenhouse.weather as weather
    monkeypatch.setattr(weather, "get_current", lambda lat, lon: {
        "provider": "open-meteo",
        "observed_at": obs_time,
        "retrieved_at": ret_time,
        "latitude": lat,
        "longitude": lon,
        "precipitation": 2.5,
        "temperature_2m": 28.0,
        "relative_humidity_2m": 65.0,
    })

    spec = next(s for s in SENSOR_SPECS if s.sensor_type == "rainfall_mm")
    state = SensorState.from_spec(spec)
    rng = random.Random(1)
    val = state.step(rng)
    assert val == 2.5
    assert state.quality == "good"

    payload = build_payload("esp32-sim-01", state)
    assert payload["type"] == "rainfall_mm"
    assert payload["source"] == "open-meteo"
    assert payload["is_simulated"] is False
    assert payload["timestamp"] == obs_time
    assert payload["retrieved_at"] == ret_time

    # Ingest and verify
    resp = operator_client.post("/api/readings", json=payload)
    assert resp.status_code == 201
    reading = resp.json()
    assert reading["source"] == "open-meteo"
    assert reading["is_simulated"] is False
    assert reading["timestamp"].replace("+00:00", "Z") == obs_time
    assert reading["retrieved_at"].replace("+00:00", "Z") == ret_time


def test_old_weather_observation_marked_stale(monkeypatch) -> None:
    """Old weather observations are not falsely marked fresh merely because the endpoint responded."""
    old_obs = (datetime.now(UTC) - timedelta(hours=3)).isoformat().replace("+00:00", "Z")
    ret_now = datetime.now(UTC).isoformat().replace("+00:00", "Z")

    import greenhouse.weather as weather
    monkeypatch.setattr(weather, "get_current", lambda lat, lon: {
        "provider": "open-meteo",
        "observed_at": old_obs,
        "retrieved_at": ret_now,
        "latitude": lat,
        "longitude": lon,
        "precipitation": 0.0,
    })

    spec = next(s for s in SENSOR_SPECS if s.sensor_type == "rainfall_mm")
    state = SensorState.from_spec(spec)
    rng = random.Random(1)
    state.step(rng)

    assert state.quality == "stale"
    payload = build_payload("esp32-sim-01", state)
    assert payload["quality"] == "stale"


def test_missing_precipitation_not_silently_converted_to_zero(monkeypatch) -> None:
    """Missing precipitation is not silently converted into a genuine zero-rainfall observation."""
    import greenhouse.weather as weather
    monkeypatch.setattr(weather, "get_current", lambda lat, lon: {
        "provider": "open-meteo",
        "observed_at": datetime.now(UTC).isoformat(),
        "retrieved_at": datetime.now(UTC).isoformat(),
        "latitude": lat,
        "longitude": lon,
        "precipitation": None,  # Missing!
    })

    spec = next(s for s in SENSOR_SPECS if s.sensor_type == "rainfall_mm")
    state = SensorState.from_spec(spec)
    rng = random.Random(1)
    state.step(rng)

    assert state.quality == "missing"
    payload = build_payload("esp32-sim-01", state)
    assert payload["quality"] == "missing"


def test_api_timeouts_handled_gracefully(monkeypatch) -> None:
    """API timeouts and unavailable weather data are handled gracefully without crashing."""
    import greenhouse.weather as weather
    monkeypatch.setattr(weather, "get_current", lambda lat, lon: None)

    spec = next(s for s in SENSOR_SPECS if s.sensor_type == "rainfall_mm")
    state = SensorState.from_spec(spec)
    rng = random.Random(1)
    # Should not raise exception
    val = state.step(rng)
    assert val == 0.0
    assert state.quality == "missing"

    payload = build_payload("esp32-sim-01", state)
    assert payload["quality"] == "missing"


def test_rain_detected_remains_separate_from_rainfall_mm(operator_client) -> None:
    """rain_detected remains completely separate from rainfall_mm."""
    # Physical rain detected (binary 0/1)
    r_rain = operator_client.post("/api/readings", json={
        "sensor_id": "esp32-devkit-v1",
        "type": "rain_detected",
        "value": 1.0,
        "unit": "binary",
        "source": "esp32",
        "kind": "measured",
        "is_simulated": False,
    })
    assert r_rain.status_code == 201

    # External rainfall in mm
    r_mm = operator_client.post("/api/readings", json={
        "sensor_id": "esp32-sim-01",
        "type": "rainfall_mm",
        "value": 5.2,
        "unit": "mm",
        "source": "open-meteo",
        "kind": "observed",
        "is_simulated": False,
    })
    assert r_mm.status_code == 201

    latest_resp = operator_client.get("/api/readings/latest")
    assert latest_resp.status_code == 200
    by_type = {r["type"]: r for r in latest_resp.json()}

    assert by_type["rain_detected"]["source"] == "esp32"
    assert by_type["rain_detected"]["unit"] == "binary"
    assert by_type["rain_detected"]["value"] == 1.0
    assert by_type["rain_detected"]["is_simulated"] is False

    assert by_type["rainfall_mm"]["source"] == "open-meteo"
    assert by_type["rainfall_mm"]["unit"] == "mm"
    assert by_type["rainfall_mm"]["value"] == 5.2
    assert by_type["rainfall_mm"]["is_simulated"] is False
