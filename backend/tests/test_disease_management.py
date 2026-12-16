"""Verification tests for Phase 1 Disease Management & Solution Recommendations."""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi.testclient import TestClient

from greenhouse.disease_management import (
    CHEMICAL_LABEL_DISCLAIMER,
    DISEASE_MANAGEMENT_DB,
    UNCERTAINTY_DISCLOSURE,
    get_disease_management,
)
from greenhouse.risk_engine import CROP_PROFILES, InputBundle, assess_crop


def test_all_16_monitored_diseases_have_management_guides() -> None:
    """Every disease in CROP_PROFILES (4 crops x 4 diseases) must map cleanly to a management entry."""
    total = 0
    for crop_id, profile in CROP_PROFILES.items():
        diseases = profile["diseases_monitored"]
        assert len(diseases) == 4
        for disease_name in diseases:
            total += 1
            mgmt = get_disease_management(disease_name)
            assert mgmt is not None, f"Missing management profile for {disease_name}"
            assert mgmt["crop"] == crop_id
            assert mgmt["disease"] == disease_name
            assert mgmt["pathogen"]
            assert mgmt["overview"]
            assert mgmt["favorable_conditions"]
            assert len(mgmt["scouting_symptoms"]) >= 2
            assert mgmt["preventive_management"]
            assert mgmt["recommended_approaches"]
            assert mgmt["when_to_investigate"]
            assert mgmt["uncertainty_disclosure"] == UNCERTAINTY_DISCLOSURE

            solutions = mgmt["solutions"]
            for tier in ("low_cost", "organic_biological", "chemical", "advanced_professional"):
                assert len(solutions[tier]) >= 1, f"Empty tier {tier} for {disease_name}"
                for item in solutions[tier]:
                    assert item["title"]
                    assert item["description"]
                    assert item["cost_category"] in ("low", "moderate", "high")
                    assert item["expected_benefit"]
                    assert item["limitations"]
                    assert item["timing"] in ("preventive", "scouting_and_intervention", "curative_support")
                    assert len(item["suitable_stages"]) >= 1
                    assert item["reference_source"]

            # Chemical entries must preserve official label & confirmation disclaimer
            for chem in solutions["chemical"]:
                assert CHEMICAL_LABEL_DISCLAIMER in chem["description"]
                assert "diagnosis" not in chem["expected_benefit"].lower()

    assert total == 16
    assert len(DISEASE_MANAGEMENT_DB) == 16


def test_assess_crop_attaches_management_without_altering_suitability() -> None:
    """assess_crop embeds management by default and omits it when include_management=False."""
    bundle = InputBundle(
        air_temperature_c=26.0,
        ext_relative_humidity_2m=88.0,
        illuminance_lux=4000.0,
        rain_detected=1,
        soil_moisture_pct=70.0,
        water_level_pct=60.0,
        assessment_time=datetime.now(UTC),
    )

    with_mgmt = assess_crop("rice", bundle, include_management=True)
    without_mgmt = assess_crop("rice", bundle, include_management=False)

    assert with_mgmt["overall_risk"] == without_mgmt["overall_risk"]
    assert len(with_mgmt["diseases"]) == 4
    for d_with, d_without in zip(with_mgmt["diseases"], without_mgmt["diseases"], strict=True):
        assert d_with["suitability_score"] == d_without["suitability_score"]
        assert d_with["risk_level"] == d_without["risk_level"]
        assert d_with["management"] is not None
        assert d_without["management"] is None


def test_disease_management_endpoint_for_all_crops(
    client: TestClient,
    viewer_headers: dict[str, str],
) -> None:
    """GET /api/diseases/{crop_id}/management returns 4 structured records per crop."""
    for crop_id in ("rice", "wheat", "maize", "sugarcane"):
        resp = client.get(f"/api/diseases/{crop_id}/management", headers=viewer_headers)
        assert resp.status_code == 200
        payload = resp.json()
        assert len(payload) == 4
        assert all(item["crop"] == crop_id for item in payload)

    bad = client.get("/api/diseases/barley/management", headers=viewer_headers)
    assert bad.status_code == 404
