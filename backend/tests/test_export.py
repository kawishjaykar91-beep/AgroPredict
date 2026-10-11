"""Tests for /api/export.csv."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta


def test_export_csv_header_only_when_empty(operator_client) -> None:
    response = operator_client.get("/api/export.csv")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert 'attachment; filename="greenhouse-readings-' in response.headers.get(
        "content-disposition", ""
    )
    lines = [line for line in response.text.splitlines() if line]
    assert len(lines) == 1
    assert lines[0] == "id,sensor_id,type,value,unit,timestamp"


def test_export_csv_requires_auth(client) -> None:
    response = client.get("/api/export.csv")
    assert response.status_code == 401


def test_export_csv_includes_rows(operator_client) -> None:
    operator_client.post(
        "/api/readings",
        json={"sensor_id": "e1", "type": "air_temperature_c", "value": 28.5, "unit": "C"},
    )
    response = operator_client.get("/api/export.csv")
    assert response.status_code == 200
    lines = [line for line in response.text.splitlines() if line]
    assert len(lines) == 2
    header, row = lines
    assert header == "id,sensor_id,type,value,unit,timestamp"
    parts = row.split(",")
    assert parts[1] == "e1"
    assert parts[2] == "air_temperature_c"
    assert parts[3] == "28.5"
    assert parts[4] == "C"


def test_export_csv_type_filter(operator_client) -> None:
    operator_client.post(
        "/api/readings",
        json={"sensor_id": "e1", "type": "air_temperature_c", "value": 28.0, "unit": "C"},
    )
    operator_client.post(
        "/api/readings",
        json={"sensor_id": "e1", "type": "soil_moisture_pct", "value": 55.0, "unit": "%"},
    )
    response = operator_client.get("/api/export.csv?type=soil_moisture_pct")
    body = response.text
    assert "soil_moisture_pct" in body
    assert "air_temperature_c" not in body


def test_export_csv_range_too_large(operator_client) -> None:
    fr = (datetime.now(UTC) - timedelta(days=60)).isoformat()
    to = datetime.now(UTC).isoformat()
    response = operator_client.get("/api/export.csv", params={"from": fr, "to": to})
    assert response.status_code == 400
