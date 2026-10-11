"""Tests for POST /api/auth/login and JWT-based authentication."""

from __future__ import annotations


def test_login_with_correct_credentials_succeeds(client, operator_credentials) -> None:
    username, password = operator_credentials
    response = client.post("/api/auth/login", json={"username": username, "password": password})
    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["role"] == "operator"
    assert body["username"] == username
    assert body["access_token"]


def test_login_with_wrong_password_rejected(client, operator_credentials) -> None:
    username, _ = operator_credentials
    response = client.post("/api/auth/login", json={"username": username, "password": "nope"})
    assert response.status_code == 401


def test_login_with_unknown_username_rejected(client) -> None:
    response = client.post(
        "/api/auth/login", json={"username": "no-such-user", "password": "whatever"}
    )
    assert response.status_code == 401


def test_login_response_does_not_leak_password_hash(client, viewer_credentials) -> None:
    username, password = viewer_credentials
    response = client.post("/api/auth/login", json={"username": username, "password": password})
    assert "password" not in response.text
    assert "password_hash" not in response.text


def test_protected_endpoint_without_token_rejected(client) -> None:
    response = client.get("/api/readings")
    assert response.status_code == 401


def test_protected_endpoint_with_malformed_header_rejected(client) -> None:
    response = client.get("/api/readings", headers={"Authorization": "not-bearer-format"})
    assert response.status_code == 401


def test_protected_endpoint_with_garbage_token_rejected(client) -> None:
    response = client.get("/api/readings", headers={"Authorization": "Bearer not-a-real-jwt"})
    assert response.status_code == 401


def test_protected_endpoint_with_valid_token_accepted(client, viewer_headers) -> None:
    response = client.get("/api/readings", headers=viewer_headers)
    assert response.status_code == 200


def test_login_is_rate_limited(tmp_path) -> None:
    """A burst of login attempts at a low rate cap must produce at least one 429."""
    from fastapi.testclient import TestClient

    from greenhouse.config import Settings
    from greenhouse.main import create_app

    settings = Settings(
        database_url=f"sqlite:///{tmp_path}/rl_login.db",
        login_rate_limit_per_second=2,
        cors_allowed_origins="http://localhost",
        log_level="WARNING",
        log_format="text",
    )
    app = create_app(settings)
    with TestClient(app) as test_client:
        statuses = [
            test_client.post(
                "/api/auth/login", json={"username": "nope", "password": "nope"}
            ).status_code
            for _ in range(20)
        ]

    assert 429 in statuses, f"expected at least one 429, got {set(statuses)}"


# ---------------------------------------------------------------------------
# Registration Tests
# ---------------------------------------------------------------------------


def test_registration_with_valid_data_succeeds(client) -> None:
    payload = {
        "username": "new_agronomist",
        "password": "secure-password-123",
        "full_name": "Dr. Sarah Miller",
        "email": "sarah.miller@crop-ai.org",
    }
    response = client.post("/api/auth/register", json=payload)
    assert response.status_code == 201
    body = response.json()
    assert body["username"] == "new_agronomist"
    assert body["full_name"] == "Dr. Sarah Miller"
    assert body["email"] == "sarah.miller@crop-ai.org"
    assert body["role"] == "viewer"
    assert "password" not in body
    assert "password_hash" not in body
    assert "id" in body
    assert "created_at" in body


def test_registration_duplicate_username_rejected(client) -> None:
    payload = {
        "username": "duplicate_user",
        "password": "secure-password-123",
    }
    res1 = client.post("/api/auth/register", json=payload)
    assert res1.status_code == 201

    res2 = client.post("/api/auth/register", json=payload)
    assert res2.status_code == 409
    assert "username" in res2.json()["detail"].lower()


def test_registration_duplicate_email_rejected(client) -> None:
    payload1 = {
        "username": "user_one",
        "password": "secure-password-123",
        "email": "shared@crop-ai.org",
    }
    res1 = client.post("/api/auth/register", json=payload1)
    assert res1.status_code == 201

    payload2 = {
        "username": "user_two",
        "password": "secure-password-123",
        "email": "shared@crop-ai.org",
    }
    res2 = client.post("/api/auth/register", json=payload2)
    assert res2.status_code == 409
    assert "email" in res2.json()["detail"].lower()


def test_registration_enforces_least_privilege_role(client) -> None:
    """Public registration must unconditionally ignore client attempts to request operator role."""
    payload = {
        "username": "sneaky_operator",
        "password": "secure-password-123",
        "role": "operator",
    }
    response = client.post("/api/auth/register", json=payload)
    assert response.status_code == 201
    body = response.json()
    assert body["role"] == "viewer"

    # Verify through login that assigned role in token and DB is viewer
    login_res = client.post(
        "/api/auth/login",
        json={"username": "sneaky_operator", "password": "secure-password-123"},
    )
    assert login_res.status_code == 200
    assert login_res.json()["role"] == "viewer"


def test_registration_validation_short_password_rejected(client) -> None:
    payload = {
        "username": "valid_user",
        "password": "short",
    }
    response = client.post("/api/auth/register", json=payload)
    assert response.status_code == 422


def test_registration_validation_invalid_username_rejected(client) -> None:
    # Username with spaces or special characters
    payload = {
        "username": "invalid user!",
        "password": "secure-password-123",
    }
    response = client.post("/api/auth/register", json=payload)
    assert response.status_code == 422


def test_registration_validation_invalid_email_rejected(client) -> None:
    payload = {
        "username": "valid_user_email",
        "password": "secure-password-123",
        "email": "not-a-valid-email",
    }
    response = client.post("/api/auth/register", json=payload)
    assert response.status_code == 422


def test_newly_registered_user_can_login_and_access_viewer_endpoints(client) -> None:
    reg_payload = {
        "username": "new_viewer",
        "password": "password1234",
        "full_name": "Field Technician",
    }
    reg_res = client.post("/api/auth/register", json=reg_payload)
    assert reg_res.status_code == 201

    # Login
    login_res = client.post(
        "/api/auth/login",
        json={"username": "new_viewer", "password": "password1234"},
    )
    assert login_res.status_code == 200
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Can read protected endpoints
    readings_res = client.get("/api/readings", headers=headers)
    assert readings_res.status_code == 200

    # Cannot execute operator-only action (e.g. actuator state change)
    actuator_res = client.post(
        "/api/actuators/fan/state",
        json={"state": "on"},
        headers=headers,
    )
    assert actuator_res.status_code == 403
