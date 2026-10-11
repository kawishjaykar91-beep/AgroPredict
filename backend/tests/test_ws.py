"""WebSocket integration tests."""

from __future__ import annotations

import concurrent.futures
import pytest

DEFAULT_TIMEOUT_SEC = 3.0


def receive_json_with_timeout(ws, timeout: float = DEFAULT_TIMEOUT_SEC) -> dict:
    """Receive JSON message with a bounded timeout to prevent tests from hanging indefinitely."""
    executor = concurrent.futures.ThreadPoolExecutor(max_workers=1)
    future = executor.submit(ws.receive_json)
    try:
        return future.result(timeout=timeout)
    except concurrent.futures.TimeoutError as exc:
        raise TimeoutError(f"WebSocket receive_json timed out after {timeout} seconds") from exc
    finally:
        executor.shutdown(wait=False, cancel_futures=True)


def test_websocket_receives_reading_event(client, viewer_token, viewer_headers) -> None:
    with client.websocket_connect(f"/ws?token={viewer_token}") as ws:
        # 1. Designated public simulator reading (is_simulated=True) is received by all users
        client.post(
            "/api/readings",
            json={
                "sensor_id": "e1",
                "type": "soil_moisture_pct",
                "value": 55.0,
                "unit": "%",
                "is_simulated": True,
            },
        )
        message = receive_json_with_timeout(ws, timeout=DEFAULT_TIMEOUT_SEC)
        assert message["type"] == "reading"
        assert message["data"]["type"] == "soil_moisture_pct"
        assert message["data"]["value"] == 55.0

        # 2. User-owned reading posted with viewer credentials is also received
        client.post(
            "/api/readings",
            headers=viewer_headers,
            json={
                "sensor_id": "esp32-viewer",
                "type": "pressure_hpa",
                "value": 1013.2,
                "unit": "hPa",
            },
        )
        msg2 = receive_json_with_timeout(ws, timeout=DEFAULT_TIMEOUT_SEC)
        assert msg2["type"] == "reading"
        assert msg2["data"]["sensor_id"] == "esp32-viewer"
        assert msg2["data"]["value"] == 1013.2


def test_websocket_receives_alert_on_threshold_breach(client, viewer_token, viewer_headers) -> None:
    with client.websocket_connect(f"/ws?token={viewer_token}") as ws:
        client.post(
            "/api/readings",
            headers=viewer_headers,
            json={
                "sensor_id": "e1",
                "type": "air_temperature_c",
                "value": 60.0,
                "unit": "C",
            },
        )
        # Expect one reading event and one alert event in some order.
        first = receive_json_with_timeout(ws, timeout=DEFAULT_TIMEOUT_SEC)
        second = receive_json_with_timeout(ws, timeout=DEFAULT_TIMEOUT_SEC)
        types = {first["type"], second["type"]}
        assert types == {"reading", "alert"}


def test_websocket_receives_actuator_event(client, operator_headers, viewer_token) -> None:
    with client.websocket_connect(f"/ws?token={viewer_token}") as ws:
        client.post("/api/actuators/fan/state", json={"state": "on"}, headers=operator_headers)
        message = receive_json_with_timeout(ws, timeout=DEFAULT_TIMEOUT_SEC)
        assert message["type"] == "actuator"
        assert message["data"]["id"] == "fan"
        assert message["data"]["state"] == "on"


def test_websocket_rejects_missing_token(client) -> None:
    from starlette.websockets import WebSocketDisconnect

    try:
        with client.websocket_connect("/ws"):
            raise AssertionError("expected the handshake to be rejected")
    except WebSocketDisconnect as exc:
        assert exc.code == 1008


def test_websocket_rejects_invalid_token(client) -> None:
    from starlette.websockets import WebSocketDisconnect

    try:
        with client.websocket_connect("/ws?token=not-a-real-token"):
            raise AssertionError("expected the handshake to be rejected")
    except WebSocketDisconnect as exc:
        assert exc.code == 1008


def test_websocket_drops_other_user_alerts_and_readings(client) -> None:
    # Register User A and User B
    reg_a = client.post(
        "/api/auth/register",
        json={"username": "ws_user_a", "password": "Password123!"},
    ).json()
    reg_b = client.post(
        "/api/auth/register",
        json={"username": "ws_user_b", "password": "Password123!"},
    ).json()

    tok_a = client.post(
        "/api/auth/login",
        json={"username": "ws_user_a", "password": "Password123!"},
    ).json()["access_token"]

    # Connect User A to WebSocket
    with client.websocket_connect(f"/ws?token={tok_a}") as ws_a:
        # User B posts an alert-triggering reading with User B's key
        client.post(
            "/api/readings",
            headers={"X-API-Key": reg_b["api_key"]},
            json={
                "sensor_id": "esp32-user-b",
                "type": "air_temperature_c",
                "value": 55.0,
                "unit": "C",
            },
        )

        # Now User A posts a normal reading with User A's key
        client.post(
            "/api/readings",
            headers={"X-API-Key": reg_a["api_key"]},
            json={
                "sensor_id": "esp32-user-a",
                "type": "air_temperature_c",
                "value": 22.0,
                "unit": "C",
            },
        )

        # User A's next received message must be User A's reading, NOT User B's reading or alert!
        msg = receive_json_with_timeout(ws_a, timeout=DEFAULT_TIMEOUT_SEC)
        assert msg["type"] == "reading"
        assert msg["data"]["sensor_id"] == "esp32-user-a"
        assert msg["data"]["value"] == 22.0


def test_websocket_drops_unowned_physical_readings(client, viewer_token) -> None:
    """Unowned physical readings (owner_id=None, is_simulated=False) must never be broadcast."""
    with client.websocket_connect(f"/ws?token={viewer_token}") as ws:
        # Post an unauthenticated, unowned physical reading
        client.post(
            "/api/readings",
            json={
                "sensor_id": "esp32-unowned-legacy",
                "type": "air_temperature_c",
                "value": 19.5,
                "unit": "C",
                "is_simulated": False,
            },
        )

        # Expect timeout because unowned physical reading is filtered out and never delivered
        with pytest.raises(TimeoutError, match="timed out"):
            receive_json_with_timeout(ws, timeout=1.0)
