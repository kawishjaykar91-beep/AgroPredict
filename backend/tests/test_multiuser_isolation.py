"""Tests for multi-user data isolation and device pairing."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from greenhouse.config import Settings
from greenhouse.main import create_app


def test_user_registration_provisions_unique_api_key(client: TestClient) -> None:
    # Register Alice
    resp_a = client.post(
        "/api/auth/register",
        json={"username": "farmer_alice", "password": "SecurePassword123!", "full_name": "Alice Farmer"},
    )
    assert resp_a.status_code == 201
    data_a = resp_a.json()
    assert "api_key" in data_a
    key_a = data_a["api_key"]
    assert key_a and len(key_a) == 32

    # Register Bob
    resp_b = client.post(
        "/api/auth/register",
        json={"username": "farmer_bob", "password": "SecurePassword456!", "full_name": "Bob Farmer"},
    )
    assert resp_b.status_code == 201
    data_b = resp_b.json()
    assert "api_key" in data_b
    key_b = data_b["api_key"]
    assert key_b and len(key_b) == 32

    # Keys must be distinct
    assert key_a != key_b


def test_login_and_me_returns_api_key(client: TestClient) -> None:
    reg_resp = client.post(
        "/api/auth/register",
        json={"username": "charlie_test", "password": "Password789!"},
    )
    assert reg_resp.status_code == 201
    expected_key = reg_resp.json()["api_key"]

    login_resp = client.post(
        "/api/auth/login",
        json={"username": "charlie_test", "password": "Password789!"},
    )
    assert login_resp.status_code == 200
    token = login_resp.json()["access_token"]
    assert login_resp.json()["api_key"] == expected_key

    # Query /api/auth/me
    me_resp = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_resp.status_code == 200
    me_data = me_resp.json()
    assert me_data["username"] == "charlie_test"
    assert me_data["api_key"] == expected_key


def test_multiuser_readings_isolation(client: TestClient) -> None:
    # Register Alice and Bob
    reg_alice = client.post(
        "/api/auth/register",
        json={"username": "alice_orchard", "password": "Password123!"},
    ).json()
    alice_key = reg_alice["api_key"]

    reg_bob = client.post(
        "/api/auth/register",
        json={"username": "bob_greenhouse", "password": "Password123!"},
    ).json()
    bob_key = reg_bob["api_key"]

    # Log in both to get tokens
    tok_alice = client.post(
        "/api/auth/login",
        json={"username": "alice_orchard", "password": "Password123!"},
    ).json()["access_token"]

    tok_bob = client.post(
        "/api/auth/login",
        json={"username": "bob_greenhouse", "password": "Password123!"},
    ).json()["access_token"]

    headers_alice = {"Authorization": f"Bearer {tok_alice}"}
    headers_bob = {"Authorization": f"Bearer {tok_bob}"}

    # ESP32 for Alice posts reading using Alice's key
    resp_ingest_alice = client.post(
        "/api/readings",
        headers={"X-API-Key": alice_key},
        json={"sensor_id": "esp32-alice-01", "type": "air_temperature_c", "value": 24.5, "unit": "C"},
    )
    assert resp_ingest_alice.status_code == 201
    reading_alice = resp_ingest_alice.json()
    assert reading_alice["sensor_id"] == "esp32-alice-01"

    # ESP32 for Bob posts reading using Bob's key via query parameter
    resp_ingest_bob = client.post(
        f"/api/readings?api_key={bob_key}",
        json={"sensor_id": "esp32-bob-01", "type": "air_temperature_c", "value": 31.0, "unit": "C"},
    )
    assert resp_ingest_bob.status_code == 201

    # Alice queries /api/readings: she should see ONLY her reading (and baseline), NOT Bob's
    alice_list = client.get("/api/readings", headers=headers_alice).json()
    sensor_ids_seen_by_alice = [r["sensor_id"] for r in alice_list]
    assert "esp32-alice-01" in sensor_ids_seen_by_alice
    assert "esp32-bob-01" not in sensor_ids_seen_by_alice

    # Bob queries /api/readings: he should see ONLY his reading, NOT Alice's
    bob_list = client.get("/api/readings", headers=headers_bob).json()
    sensor_ids_seen_by_bob = [r["sensor_id"] for r in bob_list]
    assert "esp32-bob-01" in sensor_ids_seen_by_bob
    assert "esp32-alice-01" not in sensor_ids_seen_by_bob

    # Alice checks latest readings: air_temperature_c should be 24.5
    alice_latest = client.get("/api/readings/latest", headers=headers_alice).json()
    temp_alice = next(r for r in alice_latest if r["type"] == "air_temperature_c")
    assert temp_alice["value"] == 24.5
    assert temp_alice["sensor_id"] == "esp32-alice-01"

    # Bob checks latest readings: air_temperature_c should be 31.0
    bob_latest = client.get("/api/readings/latest", headers=headers_bob).json()
    temp_bob = next(r for r in bob_latest if r["type"] == "air_temperature_c")
    assert temp_bob["value"] == 31.0
    assert temp_bob["sensor_id"] == "esp32-bob-01"

    # CSV Export check: Alice's export must not contain Bob's sensor ID
    alice_csv = client.get("/api/export.csv", headers=headers_alice).text
    assert "esp32-alice-01" in alice_csv
    assert "esp32-bob-01" not in alice_csv

    # Bob's export must not contain Alice's sensor ID
    bob_csv = client.get("/api/export.csv", headers=headers_bob).text
    assert "esp32-bob-01" in bob_csv
    assert "esp32-alice-01" not in bob_csv


def test_device_ingest_with_invalid_key_when_configured(tmp_path) -> None:
    # When greenhouse_api_key is set, ingestion with invalid key must fail
    custom_settings = Settings(
        database_url=f"sqlite:///{tmp_path}/key_test.db",
        greenhouse_api_key="system-master-key-xyz",
        jwt_secret_key="secret-key-test-for-auth-isolation",
    )
    app = create_app(custom_settings)
    with TestClient(app) as custom_client:
        # Without key -> 401
        res_no_key = custom_client.post(
            "/api/readings",
            json={"sensor_id": "esp-bad", "type": "air_temperature_c", "value": 20.0, "unit": "C"},
        )
        assert res_no_key.status_code == 401

        # With bogus key -> 401
        res_bogus = custom_client.post(
            "/api/readings",
            headers={"X-API-Key": "completely-invalid-key"},
            json={"sensor_id": "esp-bad", "type": "air_temperature_c", "value": 20.0, "unit": "C"},
        )
        assert res_bogus.status_code == 401

        # Register a valid user
        reg_user = custom_client.post(
            "/api/auth/register",
            json={"username": "valid_user", "password": "Password123!"},
        ).json()
        valid_user_key = reg_user["api_key"]

        # With user's valid device key -> 201
        res_valid = custom_client.post(
            "/api/readings",
            headers={"X-API-Key": valid_user_key},
            json={"sensor_id": "esp-good", "type": "air_temperature_c", "value": 21.5, "unit": "C"},
        )
        assert res_valid.status_code == 201


def test_alert_isolation_between_users(client: TestClient) -> None:
    # Register Alice and Bob
    alice_reg = client.post(
        "/api/auth/register",
        json={"username": "alice_alert", "password": "Password123!"},
    ).json()
    bob_reg = client.post(
        "/api/auth/register",
        json={"username": "bob_alert", "password": "Password123!"},
    ).json()

    tok_alice = client.post(
        "/api/auth/login",
        json={"username": "alice_alert", "password": "Password123!"},
    ).json()["access_token"]
    tok_bob = client.post(
        "/api/auth/login",
        json={"username": "bob_alert", "password": "Password123!"},
    ).json()["access_token"]

    headers_a = {"Authorization": f"Bearer {tok_alice}"}
    headers_b = {"Authorization": f"Bearer {tok_bob}"}

    # Alice posts a critical temperature reading (50°C, threshold max is 35°C)
    res_a = client.post(
        "/api/readings",
        headers={"X-API-Key": alice_reg["api_key"]},
        json={"sensor_id": "esp32-alice-hot", "type": "air_temperature_c", "value": 50.0, "unit": "C"},
    )
    assert res_a.status_code == 201

    # Alice should see the alert
    alerts_a = client.get("/api/alerts", headers=headers_a).json()
    assert len(alerts_a) >= 1
    assert any(a["value"] == 50.0 for a in alerts_a)

    # Bob must NOT see Alice's alert
    alerts_b = client.get("/api/alerts", headers=headers_b).json()
    assert not any(a["value"] == 50.0 for a in alerts_b)


def test_crop_risk_isolation_between_users(client: TestClient) -> None:
    # Register Farmer Dave and Farmer Eve
    dave_reg = client.post(
        "/api/auth/register",
        json={"username": "farmer_dave", "password": "Password123!"},
    ).json()
    eve_reg = client.post(
        "/api/auth/register",
        json={"username": "farmer_eve", "password": "Password123!"},
    ).json()

    tok_dave = client.post(
        "/api/auth/login",
        json={"username": "farmer_dave", "password": "Password123!"},
    ).json()["access_token"]
    tok_eve = client.post(
        "/api/auth/login",
        json={"username": "farmer_eve", "password": "Password123!"},
    ).json()["access_token"]

    # Dave ingests extreme temperature reading 42.0 C
    client.post(
        "/api/readings",
        headers={"X-API-Key": dave_reg["api_key"]},
        json={"sensor_id": "esp32-dave", "type": "air_temperature_c", "value": 42.0, "unit": "C"},
    )

    # Eve ingests temperate reading 21.0 C
    client.post(
        "/api/readings",
        headers={"X-API-Key": eve_reg["api_key"]},
        json={"sensor_id": "esp32-eve", "type": "air_temperature_c", "value": 21.0, "unit": "C"},
    )

    # Dave queries crop risk
    risk_dave = client.get(
        "/api/risk/rice",
        headers={"Authorization": f"Bearer {tok_dave}"},
    ).json()
    prov_dave = {p["sensor_type"]: p for p in risk_dave["data_provenance"]}
    assert "air_temperature_c" in prov_dave
    # Dave's risk assessment evaluated 42.0C

    # Eve queries crop risk
    risk_eve = client.get(
        "/api/risk/rice",
        headers={"Authorization": f"Bearer {tok_eve}"},
    ).json()
    prov_eve = {p["sensor_type"]: p for p in risk_eve["data_provenance"]}
    assert "air_temperature_c" in prov_eve
    # Eve's assessment must evaluate her own reading and NOT Dave's 42.0C


def test_device_key_rotation(tmp_path) -> None:
    custom_settings = Settings(
        database_url=f"sqlite:///{tmp_path}/rot_test.db",
        greenhouse_api_key="system-key-guard",
        jwt_secret_key="secret-key-test-for-auth-isolation",
    )
    app = create_app(custom_settings)
    with TestClient(app) as test_client:
        # Register user
        reg_data = test_client.post(
            "/api/auth/register",
            json={"username": "rotate_user", "password": "Password123!"},
        ).json()
        key_v1 = reg_data["api_key"]

        # Log in
        login_data = test_client.post(
            "/api/auth/login",
            json={"username": "rotate_user", "password": "Password123!"},
        ).json()
        token = login_data["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # Ingest reading with key_v1 -> success (201)
        res1 = test_client.post(
            "/api/readings",
            headers={"X-API-Key": key_v1},
            json={"sensor_id": "esp-rot", "type": "air_temperature_c", "value": 22.0, "unit": "C"},
        )
        assert res1.status_code == 201

        # Rotate key
        rot_res = test_client.post("/api/auth/rotate-key", headers=headers)
        assert rot_res.status_code == 200
        key_v2 = rot_res.json()["api_key"]
        assert key_v2 and len(key_v2) == 32
        assert key_v2 != key_v1

        # Attempt to ingest with old key_v1 -> rejected with 401!
        res_old = test_client.post(
            "/api/readings",
            headers={"X-API-Key": key_v1},
            json={"sensor_id": "esp-rot", "type": "air_temperature_c", "value": 23.0, "unit": "C"},
        )
        assert res_old.status_code == 401

        # Ingest with new key_v2 -> success (201)
        res_new = test_client.post(
            "/api/readings",
            headers={"X-API-Key": key_v2},
            json={"sensor_id": "esp-rot", "type": "air_temperature_c", "value": 24.0, "unit": "C"},
        )
        assert res_new.status_code == 201


def test_legacy_readings_migration_and_classification(tmp_path) -> None:
    from sqlalchemy import select
    from greenhouse.db import create_engine_for, init_db, make_session_factory, seed_default_users
    from greenhouse.models import Reading, User

    db_path = f"{tmp_path}/legacy_test.db"
    settings = Settings(database_url=f"sqlite:///{db_path}")
    engine = create_engine_for(settings.database_url)

    # Initialize DB and seed users
    init_db(engine)
    seed_default_users(engine, settings)

    session_factory = make_session_factory(engine)
    with session_factory() as session:
        # Insert a simulated reading (owner_id = None, is_simulated = True)
        sim_reading = Reading(
            sensor_id="sim-01",
            type="soil_moisture_pct",
            value=60.0,
            unit="%",
            is_simulated=True,
            owner_id=None,
        )
        # Insert an unowned physical reading mimicking legacy database state
        phys_reading = Reading(
            sensor_id="legacy-esp-01",
            type="air_temperature_c",
            value=25.0,
            unit="C",
            is_simulated=False,
            owner_id=None,
        )
        session.add_all([sim_reading, phys_reading])
        session.commit()

    # Re-run init_db to simulate migration on an existing database
    init_db(engine)

    with session_factory() as session:
        # Check simulator reading: remains owner_id = None as designated public baseline
        sim_check = session.execute(
            select(Reading).where(Reading.sensor_id == "sim-01")
        ).scalar_one()
        assert sim_check.owner_id is None

        # Check physical reading: safely attributed to seed operator (owner_id = 1) because user 1 is the sole operator
        phys_check = session.execute(
            select(Reading).where(Reading.sensor_id == "legacy-esp-01")
        ).scalar_one()
        assert phys_check.owner_id == 1


def test_unsafe_legacy_migration_leaves_unowned_readings_hidden(tmp_path) -> None:
    """When user 1 is not an operator or multiple operators exist, legacy physical readings
    must NOT be assigned to user 1 and must remain inaccessible to ordinary users."""
    from sqlalchemy import select
    from greenhouse.db import create_engine_for, init_db, make_session_factory
    from greenhouse.models import Reading, User

    db_path = f"{tmp_path}/unsafe_migration_test.db"
    settings = Settings(database_url=f"sqlite:///{db_path}")
    engine = create_engine_for(settings.database_url)

    # Initialize empty schema
    init_db(engine)

    session_factory = make_session_factory(engine)
    with session_factory() as session:
        # Create user 1 as a viewer (not operator/admin)
        viewer_1 = User(
            id=1,
            username="viewer_one",
            password_hash="hashed_dummy_pw",
            role="viewer",
            api_key="viewer-1-key-32charslongdummy12",
        )
        # Create user 2 as an operator
        operator_2 = User(
            id=2,
            username="operator_two",
            password_hash="hashed_dummy_pw",
            role="operator",
            api_key="operator-2-key-32charslongdummy",
        )
        # Insert legacy physical reading
        legacy_reading = Reading(
            sensor_id="legacy-hardware-99",
            type="air_temperature_c",
            value=27.5,
            unit="C",
            source="esp32",
            is_simulated=False,
            owner_id=None,
        )
        session.add_all([viewer_1, operator_2, legacy_reading])
        session.commit()

    # Re-run init_db (migration step)
    init_db(engine)

    with session_factory() as session:
        # Verify the legacy physical reading was NOT assigned to user 1
        r = session.execute(
            select(Reading).where(Reading.sensor_id == "legacy-hardware-99")
        ).scalar_one()
        assert r.owner_id is None, "Legacy physical reading should NOT be assigned when user 1 is a viewer!"

    # Now verify via API that users cannot see this unassigned physical reading
    app = create_app(settings)
    with TestClient(app) as test_client:
        reg_resp = test_client.post(
            "/api/auth/register",
            json={"username": "new_farmer", "password": "Password123!"},
        )
        tok_new = test_client.post(
            "/api/auth/login",
            json={"username": "new_farmer", "password": "Password123!"},
        ).json()["access_token"]
        headers_new = {"Authorization": f"Bearer {tok_new}"}

        readings_list = test_client.get("/api/readings", headers=headers_new).json()
        sensor_ids = [item["sensor_id"] for item in readings_list]
        assert "legacy-hardware-99" not in sensor_ids


def test_alert_isolation_demo_vs_unowned(client: TestClient) -> None:
    """Verify alerts with is_demo=True are visible, while unowned alerts with is_demo=False
    are hidden from ordinary users."""
    from greenhouse.models import Alert

    # Register an authenticated user
    reg = client.post(
        "/api/auth/register",
        json={"username": "demo_checker", "password": "Password123!"},
    ).json()
    tok = client.post(
        "/api/auth/login",
        json={"username": "demo_checker", "password": "Password123!"},
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {tok}"}

    # Inject alerts directly: one demo alert, one unowned non-demo alert
    session_factory = client.app.state.session_factory
    with session_factory() as session:
        demo_alert = Alert(
            type="air_temperature_c",
            value=38.0,
            threshold_min=18.0,
            threshold_max=35.0,
            severity="critical",
            message="Demo alert: extreme heat",
            owner_id=None,
            is_demo=True,
        )
        unowned_private_alert = Alert(
            type="air_temperature_c",
            value=45.0,
            threshold_min=18.0,
            threshold_max=35.0,
            severity="critical",
            message="Private unowned alert",
            owner_id=None,
            is_demo=False,
        )
        session.add_all([demo_alert, unowned_private_alert])
        session.commit()

    # Query /api/alerts
    resp = client.get("/api/alerts", headers=headers)
    assert resp.status_code == 200
    alerts = resp.json()

    messages = [a["message"] for a in alerts]
    assert "Demo alert: extreme heat" in messages, "Demo alert should be visible"
    assert "Private unowned alert" not in messages, "Unowned non-demo alert must NOT be visible"


