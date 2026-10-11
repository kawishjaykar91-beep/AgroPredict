"""Tests for alert generation via the ingest pathway and listing endpoint."""

from __future__ import annotations


def test_no_alert_inside_band(operator_client) -> None:
    # Default air_temperature_c band is 10.0 to 40.0.
    operator_client.post(
        "/api/readings",
        json={"sensor_id": "e1", "type": "air_temperature_c", "value": 28.0, "unit": "C"},
    )
    response = operator_client.get("/api/alerts")
    assert response.status_code == 200
    assert response.json() == []


def test_critical_alert_far_above_band(operator_client) -> None:
    # Band 10–40 °C, width 30. 60 °C is 20/30 = 67 % past → critical.
    operator_client.post(
        "/api/readings",
        json={"sensor_id": "e1", "type": "air_temperature_c", "value": 60.0, "unit": "C"},
    )
    alerts = operator_client.get("/api/alerts").json()
    assert len(alerts) == 1
    alert = alerts[0]
    assert alert["type"] == "air_temperature_c"
    assert alert["severity"] == "critical"
    assert alert["value"] == 60.0
    assert "above" in alert["message"].lower()


def test_warning_alert_just_outside_band(operator_client) -> None:
    # Band 10–40, width 30.0. 41.0 is 1/30 = 3.3 % past → warning.
    operator_client.post(
        "/api/readings",
        json={"sensor_id": "e1", "type": "air_temperature_c", "value": 41.0, "unit": "C"},
    )
    alerts = operator_client.get("/api/alerts").json()
    assert len(alerts) == 1
    assert alerts[0]["severity"] == "warning"


def test_alert_below_band(operator_client) -> None:
    operator_client.post(
        "/api/readings",
        json={"sensor_id": "e1", "type": "air_temperature_c", "value": -5.0, "unit": "C"},
    )
    alerts = operator_client.get("/api/alerts").json()
    assert len(alerts) == 1
    assert alerts[0]["severity"] == "critical"
    assert "below" in alerts[0]["message"].lower()


def test_alerts_returned_newest_first(operator_client) -> None:
    for value in (50.0, 51.0, 52.0):
        operator_client.post(
            "/api/readings",
            json={
                "sensor_id": "e1",
                "type": "air_temperature_c",
                "value": value,
                "unit": "C",
            },
        )
    alerts = operator_client.get("/api/alerts").json()
    assert len(alerts) == 3
    assert alerts[0]["value"] == 52.0


def test_alerts_limit_parameter(operator_client) -> None:
    for value in (50.0, 51.0, 52.0):
        operator_client.post(
            "/api/readings",
            json={
                "sensor_id": "e1",
                "type": "air_temperature_c",
                "value": value,
                "unit": "C",
            },
        )
    alerts = operator_client.get("/api/alerts?limit=2").json()
    assert len(alerts) == 2


def test_soil_moisture_alert_below_band(operator_client) -> None:
    """Soil moisture critically low should generate alert."""
    # Default band 25–85 %. 5 % is 20/60 = 33 % past → critical.
    operator_client.post(
        "/api/readings",
        json={"sensor_id": "e1", "type": "soil_moisture_pct", "value": 5.0, "unit": "%"},
    )
    alerts = operator_client.get("/api/alerts").json()
    assert len(alerts) == 1
    assert alerts[0]["type"] == "soil_moisture_pct"
    assert alerts[0]["severity"] == "critical"


def test_water_level_alert_low(operator_client) -> None:
    """Low water level should trigger an alert."""
    # Default band 10–90 %. 5 % is 5/80 = 6.25 % past → warning.
    operator_client.post(
        "/api/readings",
        json={"sensor_id": "e1", "type": "water_level_pct", "value": 5.0, "unit": "%"},
    )
    alerts = operator_client.get("/api/alerts").json()
    assert len(alerts) == 1
    assert alerts[0]["type"] == "water_level_pct"
