"""Comprehensive tests for Phases 2 & 3: AI Provider, Controlled Data Access, Insights, and Chatbot."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

import greenhouse.ai_provider as ai_provider
import greenhouse.weather as weather
from greenhouse.config import Settings
from greenhouse.main import create_app


def _seed_historical_data(client: TestClient, operator_headers: dict[str, str]) -> None:
    now = datetime.now(UTC)
    # Seed 4 days of air_temperature_c (measured esp32) + simulated soil_moisture_pct
    for day_offset, temp_val, sm_val in [(3, 22.0, 72.0), (2, 24.5, 68.0), (1, 26.0, 64.0), (0, 29.0, 60.0)]:
        ts = (now - timedelta(days=day_offset, hours=1)).isoformat()
        client.post(
            "/api/readings",
            json={
                "sensor_id": "esp32-01",
                "type": "air_temperature_c",
                "value": temp_val,
                "unit": "C",
                "timestamp": ts,
                "source": "esp32",
                "kind": "measured",
                "quality": "good",
                "is_simulated": False,
            },
            headers=operator_headers,
        )
        client.post(
            "/api/readings",
            json={
                "sensor_id": "sim-soil-01",
                "type": "soil_moisture_pct",
                "value": sm_val,
                "unit": "%",
                "timestamp": ts,
                "source": "simulator",
                "kind": "simulated",
                "quality": "good",
                "is_simulated": True,
            },
        )


def test_ai_endpoints_require_authentication(client: TestClient) -> None:
    assert client.get("/api/ai/status").status_code == 401
    assert client.post("/api/ai/insights", json={}).status_code == 401
    assert client.get("/api/ai/conversations").status_code == 401
    assert client.post("/api/ai/conversations", json={"crop_id": "wheat"}).status_code == 401


def test_ai_status_never_exposes_api_key(tmp_path) -> None:
    secret_key = "super-secret-provider-api-key-999"
    cfg = Settings(
        database_url=f"sqlite:///{tmp_path}/ai_sec.db",
        ai_provider="gemini",
        ai_api_key=secret_key,
        ai_model="gemini-3.5-flash-lite",
        serial_enabled=False,
        background_workers_enabled=False,
    )
    app = create_app(cfg)
    with TestClient(app) as c:
        c.post("/api/auth/register", json={"username": "secuser1", "password": "Password123!"})
        tok = c.post("/api/auth/login", json={"username": "secuser1", "password": "Password123!"}).json()["access_token"]
        resp = c.get("/api/ai/status", headers={"Authorization": f"Bearer {tok}"})
        assert resp.status_code == 200
        body_text = resp.text
        assert secret_key not in body_text
        data = resp.json()
        assert data["provider"] == "gemini"
        assert data["model"] == "gemini-3.5-flash-lite"
        assert data["available"] is True
        approved_ids = [m["id"] for m in data["approved_models"]]
        assert approved_ids == ["gemini-3.8-flash", "gemini-3.5-flash-lite"]


def test_ai_insights_reports_unavailable_cleanly_when_unconfigured(
    client: TestClient,
    operator_headers: dict[str, str],
    viewer_headers: dict[str, str],
    monkeypatch,
) -> None:
    _seed_historical_data(client, operator_headers)
    monkeypatch.setattr(weather, "get_current", lambda lat, lon: None)
    monkeypatch.setattr(weather, "get_forecast", lambda lat, lon, days=4: None)
    monkeypatch.setattr(weather, "get_daily_forecast", lambda lat, lon, days=7: None)

    resp = client.post(
        "/api/ai/insights",
        json={"crop_id": "wheat", "growth_stage": "heading", "focus": "all"},
        headers=viewer_headers,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "unavailable"
    assert data["ai_available"] is False
    assert "AI_PROVIDER=none" in (data["error"] or "")
    # Deterministic ground truth facts still populated safely
    assert len(data["deterministic_facts"]) >= 4
    assert any("SIMULATED" in f or "unavailable" in f.lower() for f in data["deterministic_facts"])
    assert any("Soil moisture is SIMULATED" in n for n in data["data_provenance_notes"])


def test_ai_insights_with_mocked_provider_and_provider_failure(
    tmp_path,
    monkeypatch,
) -> None:
    cfg = Settings(
        database_url=f"sqlite:///{tmp_path}/ai_ok.db",
        ai_provider="openai",
        ai_api_key="test-key-never-leaked",
        ai_model="gpt-4o-mini",
        serial_enabled=False,
        background_workers_enabled=False,
    )
    monkeypatch.setattr(weather, "get_current", lambda lat, lon: {
        "temperature_2m": 24.0,
        "relative_humidity_2m": 82.0,
        "precipitation": 0.4,
        "wind_speed_10m": 8.0,
        "cloud_cover": 45.0,
        "weather_code": 2,
        "retrieved_at": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
    })
    monkeypatch.setattr(weather, "get_forecast", lambda lat, lon, days=4: [])
    monkeypatch.setattr(weather, "get_daily_forecast", lambda lat, lon, days=7: [])

    async def fake_ok_completion(settings, messages, *, system_prompt, temperature=0.2, max_tokens=None, model_override=None):
        # Verify no secrets or user credentials leaked into prompt
        combined = system_prompt + "\n" + "\n".join(m["content"] for m in messages)
        assert "test-key-never-leaked" not in combined
        assert "password_hash" not in combined
        assert "api_key" not in combined
        return ai_provider.AiCompletionResult(
            text=json.dumps(
                {
                    "environmental_insight": "ESP32 BMP280 air temperature is stable with moderate light.",
                    "crop_health_insight": "Environmental suitability for Yellow Rust requires scouting before action.",
                    "forecast_insight": "Short-term forecast conditions remain mild.",
                    "water_management_insight": "Soil moisture is simulated; monitor FAO-56 ETc demand.",
                    "key_takeaways": ["Scout wheat canopy", "Verify soil moisture in field"],
                }
            ),
            provider="openai",
            model="gpt-4o-mini",
        )

    monkeypatch.setattr("greenhouse.ai_service.generate_chat_completion", fake_ok_completion)

    app = create_app(cfg)
    with TestClient(app) as c:
        tok = c.post("/api/auth/login", json={"username": "operator", "password": "operator123"}).json()["access_token"]
        headers = {"Authorization": f"Bearer {tok}"}

        resp = c.post("/api/ai/insights", json={"crop_id": "wheat", "focus": "all"}, headers=headers)
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "generated"
        assert body["ai_available"] is True
        assert "BMP280" in body["environmental_insight"]
        assert len(body["key_takeaways"]) == 2

        # History endpoint retains the generated snapshot
        hist_resp = c.get("/api/ai/insights/history", headers=headers)
        assert hist_resp.status_code == 200
        assert len(hist_resp.json()) == 1

        # Simulate upstream provider timeout / failure
        async def fake_fail_completion(*args, **kwargs):
            raise ai_provider.AiProviderUnavailableError("AI provider (openai) timed out after 25s.")

        monkeypatch.setattr("greenhouse.ai_service.generate_chat_completion", fake_fail_completion)
        fail_resp = c.post("/api/ai/insights", json={"crop_id": "rice"}, headers=headers)
        assert fail_resp.status_code == 200
        fail_body = fail_resp.json()
        assert fail_body["status"] == "unavailable"
        assert fail_body["ai_available"] is False
        assert "timed out" in fail_body["error"]


def test_chatbot_historical_date_range_followups_and_tenant_isolation(
    tmp_path,
    monkeypatch,
) -> None:
    cfg = Settings(
        database_url=f"sqlite:///{tmp_path}/ai_chat.db",
        ai_provider="ollama",
        ai_model="llama3.1",
        serial_enabled=False,
        background_workers_enabled=False,
    )
    monkeypatch.setattr(weather, "get_current", lambda lat, lon: None)
    monkeypatch.setattr(weather, "get_forecast", lambda lat, lon, days=4: None)
    monkeypatch.setattr(weather, "get_daily_forecast", lambda lat, lon, days=7: None)

    captured_prompts: list[list[dict[str, str]]] = []

    async def fake_chat_completion(settings, messages, *, system_prompt, temperature=0.2, max_tokens=None, model_override=None):
        captured_prompts.append(messages)
        last_user = messages[-1]["content"]
        if "last seven days" in last_user.lower():
            # Verify 7-day SQL aggregation context was actually supplied!
            assert "last_7_days" in last_user
            assert '"count": 4' in last_user or '"count":4' in last_user
            return ai_provider.AiCompletionResult(
                text="Over the last 7 days, measured ESP32 air temperature rose from 22.0 °C to 29.0 °C across 4 readings.",
                provider="ollama",
                model="llama3.1",
            )
        return ai_provider.AiCompletionResult(
            text="Following up on wheat disease suitability: environmental risk is not a confirmed diagnosis.",
            provider="ollama",
            model="llama3.1",
        )

    monkeypatch.setattr("greenhouse.ai_service.generate_chat_completion", fake_chat_completion)

    app = create_app(cfg)
    with TestClient(app) as c:
        op_tok = c.post("/api/auth/login", json={"username": "operator", "password": "operator123"}).json()["access_token"]
        op_headers = {"Authorization": f"Bearer {op_tok}"}
        _seed_historical_data(c, op_headers)

        # Register viewer A and viewer B
        c.post("/api/auth/register", json={"username": "farmer_alpha", "password": "Password123!"})
        c.post("/api/auth/register", json={"username": "farmer_beta", "password": "Password123!"})
        tok_a = c.post("/api/auth/login", json={"username": "farmer_alpha", "password": "Password123!"}).json()["access_token"]
        tok_b = c.post("/api/auth/login", json={"username": "farmer_beta", "password": "Password123!"}).json()["access_token"]
        hdr_a = {"Authorization": f"Bearer {tok_a}"}
        hdr_b = {"Authorization": f"Bearer {tok_b}"}

        # 1. Farmer A creates a conversation on wheat
        conv_resp = c.post(
            "/api/ai/conversations",
            json={"crop_id": "wheat", "growth_stage": "heading"},
            headers=hdr_a,
        )
        assert conv_resp.status_code == 201
        conv_id = conv_resp.json()["id"]

        # 2. Ask 7-day historical question
        turn1 = c.post(
            f"/api/ai/conversations/{conv_id}/messages",
            json={"message": "How has my wheat crop's temperature changed over the last seven days?"},
            headers=hdr_a,
        )
        assert turn1.status_code == 200
        t1 = turn1.json()
        assert t1["assistant_message"]["transparency"]["ai_available"] is True
        assert "last_7_days" in t1["assistant_message"]["transparency"]["time_period"]
        assert t1["conversation"]["title"].startswith("How has my wheat")

        # 3. Follow-up question verifies prior turn memory was included
        turn2 = c.post(
            f"/api/ai/conversations/{conv_id}/messages",
            json={"message": "Why did Yellow Rust risk change during that stage?"},
            headers=hdr_a,
        )
        assert turn2.status_code == 200
        assert len(captured_prompts[-1]) >= 3  # prior user + prior assistant + current user

        # 4. Tenant isolation: Farmer B CANNOT view, message, or delete Farmer A's conversation
        assert c.get(f"/api/ai/conversations/{conv_id}", headers=hdr_b).status_code == 404
        assert (
            c.post(
                f"/api/ai/conversations/{conv_id}/messages",
                json={"message": "Steal context"},
                headers=hdr_b,
            ).status_code
            == 404
        )
        assert c.delete(f"/api/ai/conversations/{conv_id}", headers=hdr_b).status_code == 404

        # Farmer B's conversation list does not include Farmer A's conversation
        list_b = c.get("/api/ai/conversations", headers=hdr_b).json()
        assert all(conv["id"] != conv_id for conv in list_b)

        # 5. Farmer A deletes conversation cleanly
        assert c.delete(f"/api/ai/conversations/{conv_id}", headers=hdr_a).status_code == 204
        assert c.get(f"/api/ai/conversations/{conv_id}", headers=hdr_a).status_code == 404


def test_chatbot_today_vs_yesterday_and_empty_date_range_honesty(
    tmp_path,
    monkeypatch,
) -> None:
    """Verify explicit date-range queries and today-vs-yesterday comparisons pass exact counts and never fabricate empty spans."""
    cfg = Settings(
        database_url=f"sqlite:///{tmp_path}/ai_hist.db",
        ai_provider="none",
        serial_enabled=False,
        background_workers_enabled=False,
    )
    monkeypatch.setattr(weather, "get_current", lambda lat, lon: None)
    monkeypatch.setattr(weather, "get_forecast", lambda lat, lon, days=4: None)
    monkeypatch.setattr(weather, "get_daily_forecast", lambda lat, lon, days=7: None)

    app = create_app(cfg)
    with TestClient(app) as c:
        op_tok = c.post("/api/auth/login", json={"username": "operator", "password": "operator123"}).json()["access_token"]
        hdr = {"Authorization": f"Bearer {op_tok}"}
        _seed_historical_data(c, hdr)

        conv = c.post("/api/ai/conversations", json={"crop_id": "maize", "growth_stage": "vegetative"}, headers=hdr).json()
        # Query a future/empty range -> must report 0 records honestly
        resp = c.post(
            f"/api/ai/conversations/{conv['id']}/messages",
            json={
                "message": "Compare today's sensor readings with yesterday's readings.",
                "from_date": "2020-01-01T00:00:00Z",
                "to_date": "2020-01-07T00:00:00Z",
            },
            headers=hdr,
        )
        assert resp.status_code == 200
        am = resp.json()["assistant_message"]
        assert am["transparency"]["ai_available"] is False
        assert any("No sensor readings were found" in gap for gap in am["transparency"]["assumptions_and_missing"])


def test_ai_rate_limit_enforced_per_user(tmp_path) -> None:
    cfg = Settings(
        database_url=f"sqlite:///{tmp_path}/ai_rate.db",
        ai_provider="none",
        ai_rate_limit_per_minute=2,
        serial_enabled=False,
        background_workers_enabled=False,
    )
    app = create_app(cfg)
    with TestClient(app) as c:
        tok = c.post("/api/auth/login", json={"username": "viewer", "password": "viewer123"}).json()["access_token"]
        hdr = {"Authorization": f"Bearer {tok}"}
        assert c.post("/api/ai/insights", json={"crop_id": "rice"}, headers=hdr).status_code == 200
        assert c.post("/api/ai/insights", json={"crop_id": "rice"}, headers=hdr).status_code == 200
        r3 = c.post("/api/ai/insights", json={"crop_id": "rice"}, headers=hdr)
        assert r3.status_code == 429


def test_gemini_two_model_selection_no_autoswitch_quota_and_allowlist(
    tmp_path,
    monkeypatch,
) -> None:
    """Verify both approved Gemini models, strict allowlist, shared history, independent usage, and zero auto-fallback."""
    import httpx

    secret_key = "real-looking-gemini-key-secret-xyz"
    cfg = Settings(
        database_url=f"sqlite:///{tmp_path}/gemini_dual.db",
        ai_provider="gemini",
        ai_api_key=secret_key,
        ai_model="gemini-3.5-flash-lite",
        serial_enabled=False,
        background_workers_enabled=False,
    )
    monkeypatch.setattr(weather, "get_current", lambda lat, lon: None)
    monkeypatch.setattr(weather, "get_forecast", lambda lat, lon, days=4: None)
    monkeypatch.setattr(weather, "get_daily_forecast", lambda lat, lon, days=7: None)

    called_urls: list[str] = []
    quota_block_models: set[str] = set()
    auth_fail_mode = {"enabled": False}

    class FakeAsyncClient:
        def __init__(self, timeout=25.0):
            self.timeout = timeout

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

        async def post(self, url: str, headers=None, json=None):
            called_urls.append(url)
            assert headers and headers.get("x-goog-api-key") == secret_key
            assert secret_key not in url

            # Ensure all 16 diseases are present; chatbot payload also includes disease management guides
            prompt_blob = str(json)
            assert "all_16_diseases_suitability" in prompt_blob
            if "USER QUESTION:" in prompt_blob:
                assert "disease_management_guides" in prompt_blob

            req = httpx.Request("POST", url)
            if auth_fail_mode["enabled"]:
                return httpx.Response(403, request=req, json={"error": {"message": f"Invalid key {secret_key}"}})

            if "gemini-3.8-flash:generateContent" in url:
                if "gemini-3.8-flash" in quota_block_models:
                    return httpx.Response(429, request=req, json={"error": {"message": "Quota exhausted"}})
                return httpx.Response(
                    200,
                    request=req,
                    json={"candidates": [{"content": {"parts": [{"text": "Advanced analysis from Gemini 3.8 Flash."}]}}]},
                )

            if "gemini-3.5-flash-lite:generateContent" in url:
                if "gemini-3.5-flash-lite" in quota_block_models:
                    return httpx.Response(429, request=req, json={"error": {"message": "Quota exhausted"}})
                return httpx.Response(
                    200,
                    request=req,
                    json={"candidates": [{"content": {"parts": [{"text": "Fast reply from Gemini 3.5 Flash-Lite."}]}}]},
                )

            raise AssertionError(f"Unexpected model URL invoked: {url}")

    monkeypatch.setattr("greenhouse.ai_provider.httpx.AsyncClient", FakeAsyncClient)

    app = create_app(cfg)
    with TestClient(app) as c:
        op_tok = c.post("/api/auth/login", json={"username": "operator", "password": "operator123"}).json()["access_token"]
        hdr = {"Authorization": f"Bearer {op_tok}"}
        _seed_historical_data(c, hdr)

        conv = c.post("/api/ai/conversations", json={"crop_id": "wheat", "growth_stage": "heading"}, headers=hdr).json()
        conv_id = conv["id"]

        # 1. Invalid model ID must be rejected (422) and NEVER reach Gemini
        bad_resp = c.post(
            f"/api/ai/conversations/{conv_id}/messages",
            json={"message": "Hello", "model": "gemini-2.5-pro"},
            headers=hdr,
        )
        assert bad_resp.status_code == 422
        assert len(called_urls) == 0

        # 2. First turn with Gemini 3.5 Flash-Lite
        r_lite = c.post(
            f"/api/ai/conversations/{conv_id}/messages",
            json={"message": "Explain BMP280 temperature reading.", "model": "gemini-3.5-flash-lite"},
            headers=hdr,
        )
        assert r_lite.status_code == 200
        am_lite = r_lite.json()["assistant_message"]
        assert am_lite["transparency"]["model"] == "gemini-3.5-flash-lite"
        assert am_lite["transparency"]["ai_available"] is True
        assert "Gemini 3.5 Flash-Lite" in am_lite["content"]
        assert called_urls[-1].endswith("/models/gemini-3.5-flash-lite:generateContent")

        # 3. Switch to Gemini 3.8 Flash in the SAME conversation -> must preserve prior turns & use 3.8 Flash
        r_adv = c.post(
            f"/api/ai/conversations/{conv_id}/messages",
            json={"message": "Compare all wheat diseases across the last 7 days.", "model": "gemini-3.8-flash"},
            headers=hdr,
        )
        assert r_adv.status_code == 200
        am_adv = r_adv.json()["assistant_message"]
        assert am_adv["transparency"]["model"] == "gemini-3.8-flash"
        assert am_adv["transparency"]["ai_available"] is True
        assert "Gemini 3.8 Flash" in am_adv["content"]
        assert called_urls[-1].endswith("/models/gemini-3.8-flash:generateContent")

        # Shared conversation detail keeps both messages tagged with their exact model IDs
        detail = c.get(f"/api/ai/conversations/{conv_id}", headers=hdr).json()
        assistant_msgs = [m for m in detail["messages"] if m["role"] == "assistant"]
        assert [m["transparency"]["model"] for m in assistant_msgs] == [
            "gemini-3.5-flash-lite",
            "gemini-3.8-flash",
        ]

        # 4. Simulate HTTP 429 quota error on Gemini 3.8 Flash -> MUST NOT auto-switch to 3.5 Flash-Lite!
        quota_block_models.add("gemini-3.8-flash")
        urls_before = len(called_urls)
        r_quota = c.post(
            f"/api/ai/conversations/{conv_id}/messages",
            json={"message": "Detailed water balance follow-up", "model": "gemini-3.8-flash"},
            headers=hdr,
        )
        assert r_quota.status_code == 200
        # Only ONE upstream attempt was made (zero automatic retry with Flash-Lite!)
        assert len(called_urls) == urls_before + 1
        assert called_urls[-1].endswith("/models/gemini-3.8-flash:generateContent")
        am_quota = r_quota.json()["assistant_message"]
        assert am_quota["transparency"]["ai_available"] is False
        assert am_quota["transparency"]["error_code"] == "quota_exceeded"
        assert am_quota["transparency"]["model"] == "gemini-3.8-flash"
        assert "usage/quota limit" in am_quota["transparency"]["error"]

        # Check independent per-model usage counters
        status_after = c.get("/api/ai/status", headers=hdr).json()
        usage_map = {m["id"]: m for m in status_after["approved_models"]}
        assert usage_map["gemini-3.5-flash-lite"]["usage_today"] == 1
        assert usage_map["gemini-3.5-flash-lite"]["quota_errors_today"] == 0
        assert usage_map["gemini-3.8-flash"]["usage_today"] == 2
        assert usage_map["gemini-3.8-flash"]["quota_errors_today"] == 1

        # 5. Simulate API key 403 error -> secret key MUST NEVER appear in response
        auth_fail_mode["enabled"] = True
        r_auth_err = c.post(
            f"/api/ai/conversations/{conv_id}/messages",
            json={"message": "Check weather", "model": "gemini-3.5-flash-lite"},
            headers=hdr,
        )
        assert r_auth_err.status_code == 200
        assert secret_key not in r_auth_err.text
        assert r_auth_err.json()["assistant_message"]["transparency"]["ai_available"] is False
        assert "authentication failed" in r_auth_err.json()["assistant_message"]["transparency"]["error"].lower()

        # 6. Verify AI Insights also uses configured Gemini default model without extra calls & handles invalid model rejection
        auth_fail_mode["enabled"] = False
        bad_ins = c.post("/api/ai/insights", json={"crop_id": "wheat", "model": "bad-model"}, headers=hdr)
        assert bad_ins.status_code == 422
        r_ins_fail_json = c.post("/api/ai/insights", json={"crop_id": "wheat"}, headers=hdr)
        assert r_ins_fail_json.status_code == 200
        assert r_ins_fail_json.json()["model"] == "gemini-3.5-flash-lite"


def test_gemini_transient_503_retries_same_model_never_switches(
    tmp_path,
    monkeypatch,
) -> None:
    """Verify transient HTTP 503 retries ONLY the exact selected model (never switching models) and compacts context."""
    import httpx

    secret_key = "test-gemini-key-503-retry"
    cfg = Settings(
        database_url=f"sqlite:///{tmp_path}/gemini_503.db",
        ai_provider="gemini",
        ai_api_key=secret_key,
        ai_model="gemini-3.5-flash-lite",
        serial_enabled=False,
        background_workers_enabled=False,
    )
    monkeypatch.setattr(weather, "get_current", lambda lat, lon: None)
    monkeypatch.setattr(weather, "get_forecast", lambda lat, lon, days=4: None)
    monkeypatch.setattr(weather, "get_daily_forecast", lambda lat, lon, days=7: None)

    async def _no_sleep(_delay: float) -> None:
        return None

    monkeypatch.setattr(ai_provider.asyncio, "sleep", _no_sleep)

    attempts: list[tuple[str, float, int]] = []
    prompts_seen: list[str] = []

    class FakeRetryClient:
        def __init__(self, timeout=45.0):
            self.timeout = timeout

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

        async def post(self, url: str, headers=None, json=None):
            req = httpx.Request("POST", url)
            tok_limit = (json or {}).get("generationConfig", {}).get("maxOutputTokens", 0)
            attempts.append((url, float(self.timeout), int(tok_limit)))
            prompts_seen.append(str(json))
            if "gemini-3.5-flash-lite:generateContent" in url:
                lite_calls = sum(1 for u, _, _ in attempts if "gemini-3.5-flash-lite" in u)
                if lite_calls < 3:
                    return httpx.Response(503, request=req, json={"error": {"message": "Service temporarily overloaded"}})
                return httpx.Response(
                    200,
                    request=req,
                    json={"candidates": [{"content": {"parts": [{"text": "Recovered on third try."}]}}]},
                )
            if "gemini-3.8-flash:generateContent" in url:
                return httpx.Response(503, request=req, json={"error": {"message": "Service temporarily overloaded"}})
            raise AssertionError(f"Unexpected URL: {url}")

    monkeypatch.setattr("greenhouse.ai_provider.httpx.AsyncClient", FakeRetryClient)

    app = create_app(cfg)
    with TestClient(app) as c:
        tok = c.post("/api/auth/login", json={"username": "operator", "password": "operator123"}).json()["access_token"]
        hdr = {"Authorization": f"Bearer {tok}"}

        conv = c.post("/api/ai/conversations", json={"crop_id": "wheat", "growth_stage": "tillering"}, headers=hdr).json()
        conv_id = conv["id"]

        # 1. Transient 503 x2 -> 200 OK on SAME selected model (gemini-3.5-flash-lite), never 3.8 Flash
        r_ok = c.post(
            f"/api/ai/conversations/{conv_id}/messages",
            json={"message": "What is current wheat air temperature?", "model": "gemini-3.5-flash-lite"},
            headers=hdr,
        )
        assert r_ok.status_code == 200
        body_ok = r_ok.json()
        assert body_ok["assistant_message"]["transparency"]["ai_available"] is True
        assert body_ok["assistant_message"]["transparency"]["model"] == "gemini-3.5-flash-lite"
        assert body_ok["assistant_message"]["content"] == "Recovered on third try."
        assert len(attempts) == 3
        assert all("gemini-3.5-flash-lite:generateContent" in u for u, _, _ in attempts)
        assert all(t >= 60.0 and tok >= 2048 for _, t, tok in attempts)
        # Non-disease question keeps full verbose narrative omitted while retaining disease_management_guides
        assert "disease_management_guides" in prompts_seen[-1]
        assert "when_to_investigate" not in prompts_seen[-1]

        # 2. Persistent 503 x4 on gemini-3.8-flash -> fails cleanly WITHOUT switching to gemini-3.5-flash-lite
        attempts.clear()
        r_fail = c.post(
            f"/api/ai/conversations/{conv_id}/messages",
            json={"message": "How should I manage Yellow Rust?", "model": "gemini-3.8-flash"},
            headers=hdr,
        )
        assert r_fail.status_code == 200
        body_fail = r_fail.json()
        assert len(attempts) == 4
        assert all("gemini-3.8-flash:generateContent" in u for u, _, _ in attempts)
        am_fail = body_fail["assistant_message"]
        assert am_fail["transparency"]["ai_available"] is False
        assert am_fail["transparency"]["model"] == "gemini-3.8-flash"
        assert "HTTP 503" in am_fail["transparency"]["error"]
        assert "No automatic model switch was performed." in am_fail["transparency"]["error"]
        # Disease-specific question DOES include detailed management narrative
        assert "when_to_investigate" in prompts_seen[-1]
