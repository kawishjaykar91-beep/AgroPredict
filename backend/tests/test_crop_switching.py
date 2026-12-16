"""Focused tests for Global Crop Selector switching and agronomic reactivity.

Verifies:
1. Full crop transition cycle: Wheat -> Rice -> Maize -> Sugarcane -> Wheat
2. Viewer role authorization on PUT /api/crops/config
3. Stage update after crop switch
4. Crop-specific disease assessment and irrigation Kc calculations
5. Telemetry isolation: readings continue streaming independently
"""

import pytest
from fastapi.testclient import TestClient


def test_crop_switching_cycle_and_stage_transitions(client: TestClient, viewer_headers: dict[str, str]) -> None:
    """Verify viewer can switch through all 4 crops and update growth stages."""
    transitions = [
        ("rice", "seedling"),
        ("maize", "vegetative"),
        ("sugarcane", "tillering"),
        ("wheat", "jointing"),
    ]

    for crop_id, stage in transitions:
        # 1. Update crop and stage
        put_resp = client.put(
            f"/api/crops/config?field_id=default&crop_id={crop_id}&growth_stage={stage}",
            headers=viewer_headers,
        )
        assert put_resp.status_code == 200, f"Failed switching to {crop_id}: {put_resp.text}"
        data = put_resp.json()
        assert data["crop_id"] == crop_id
        assert data["growth_stage"] == stage

        # 2. Verify GET reflects new crop immediately
        get_resp = client.get("/api/crops/config?field_id=default", headers=viewer_headers)
        assert get_resp.status_code == 200
        cfg = get_resp.json()
        assert cfg["crop_id"] == crop_id
        assert cfg["growth_stage"] == stage

    # 3. Test changing growth stage for current crop (wheat)
    stage_resp = client.put(
        "/api/crops/config?field_id=default&crop_id=wheat&growth_stage=grain-fill",
        headers=viewer_headers,
    )
    assert stage_resp.status_code == 200
    assert stage_resp.json()["growth_stage"] == "grain-fill"

    cfg_after = client.get("/api/crops/config?field_id=default", headers=viewer_headers).json()
    assert cfg_after["crop_id"] == "wheat"
    assert cfg_after["growth_stage"] == "grain-fill"


def test_crop_specific_disease_and_irrigation_intelligence(client: TestClient, viewer_headers: dict[str, str]) -> None:
    """Verify disease risk and irrigation advisory match the active crop."""
    expected_kc = {
        ("rice", "tillering"): 1.15,
        ("wheat", "jointing"): 1.15,
        ("maize", "tasselling"): 1.20,
        ("sugarcane", "grand_growth"): 1.25,
    }

    for (crop_id, stage), expected_kc_val in expected_kc.items():
        # Test risk assessment for crop
        risk_resp = client.get(f"/api/risk/{crop_id}?growth_stage={stage}", headers=viewer_headers)
        assert risk_resp.status_code == 200, f"Risk evaluation failed for {crop_id}: {risk_resp.text}"
        risk_data = risk_resp.json()
        assert risk_data["crop"] == crop_id
        assert len(risk_data["diseases"]) >= 4, f"Expected at least 4 diseases for {crop_id}"

        # Test irrigation advisory for crop and stage
        irrig_resp = client.get(
            f"/api/irrigation/advisory?crop_id={crop_id}&growth_stage={stage}",
            headers=viewer_headers,
        )
        assert irrig_resp.status_code == 200, f"Irrigation advisory failed for {crop_id}: {irrig_resp.text}"
        irrig_data = irrig_resp.json()
        assert irrig_data["crop_id"] == crop_id
        assert irrig_data["growth_stage"] == stage
        assert abs(irrig_data["kc"] - expected_kc_val) < 0.01


def test_telemetry_unaffected_by_crop_transitions(client: TestClient, viewer_headers: dict[str, str]) -> None:
    """Verify latest telemetry readings continue to be returned during crop switches."""
    for crop in ["rice", "wheat"]:
        # Change crop
        client.put(f"/api/crops/config?field_id=default&crop_id={crop}&growth_stage=seedling", headers=viewer_headers)
        # Verify readings endpoint functions independently
        readings_resp = client.get("/api/readings/latest", headers=viewer_headers)
        assert readings_resp.status_code == 200
        readings = readings_resp.json()
        assert isinstance(readings, list)
