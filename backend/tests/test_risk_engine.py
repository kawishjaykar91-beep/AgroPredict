"""Unit tests for the enhanced dynamic agricultural risk engine.

Tests:
1. Microclimate telemetry attribution (BMP280 local sensor prioritized over regional weather).
2. Cardinal thermal suppression of fungal pathogens under extreme heat (75°C hot-air gun scenario).
3. Abiotic physiological crop thermal stress (lethal heat shock at 75°C, spikelet sterility at 36°C).
4. Vapor Pressure Deficit (VPD) calculation and transpirational stress classification with mixed-source provenance.
5. Full 16-pathogen catalogue coverage across all four crops (Rice, Wheat, Maize, Sugarcane).
6. Strict adherence to 4 recommendation categories without blind pesticide application commands.
7. Dynamic recalculation when inputs fluctuate and degraded confidence on missing inputs.
"""

from __future__ import annotations

import pytest
from datetime import UTC, datetime

from greenhouse.risk_engine import (
    CROP_PROFILES,
    DISEASE_ASSESSORS,
    InputBundle,
    assess_crop,
    assess_crop_thermal_stress,
    calculate_vpd,
)


def test_catalogue_completeness_16_diseases():
    """Verify all 4 crops have exactly 4 monitored diseases and matching evaluation functions."""
    assert len(CROP_PROFILES) == 4
    for crop_id in ("rice", "wheat", "maize", "sugarcane"):
        profile = CROP_PROFILES[crop_id]
        monitored = profile["diseases_monitored"]
        assert len(monitored) == 4, f"{crop_id} must advertise exactly 4 diseases"
        assessors = DISEASE_ASSESSORS[crop_id]
        assert len(assessors) == 4, f"{crop_id} must have exactly 4 evaluator functions"


def test_microclimate_temperature_precedence():
    """Verify local BMP280 air_temperature_c takes precedence over regional ext_temperature_2m."""
    bundle = InputBundle(
        air_temperature_c=31.5,
        ext_temperature_2m=25.0,
    )
    assert bundle.best_temperature == 31.5
    assert bundle.microclimate_delta == 6.5

    # Fallback to external when local sensor is disconnected
    bundle_no_local = InputBundle(
        air_temperature_c=None,
        ext_temperature_2m=24.0,
    )
    assert bundle_no_local.best_temperature == 24.0
    assert bundle_no_local.microclimate_delta is None


def test_extreme_heat_gun_75c_scenario():
    """Verify system behavior under the 75°C hot-air dryer test condition.

    Expected scientific response:
    - Fungal pathogens: Environmental suitability suppressed (suitability == 0.0%, risk == "low").
      Does NOT make unverified claims of pathogen biological sterilization or death.
    - Abiotic crop stress: "lethal_heat_shock" with emergency canopy cooling alert.
    - VPD: Extreme transpirational stress (>3.0 kPa).
    """
    inputs = InputBundle(
        air_temperature_c=75.0,
        ext_temperature_2m=26.0,
        ext_relative_humidity_2m=90.0,
        soil_moisture_pct=58.0,
        rain_detected=1,
        illuminance_lux=4000.0,
    )
    res = assess_crop("rice", inputs, growth_stage="heading")

    # 1. Abiotic heat stress must alert acute thermal tolerance threshold
    assert res["heat_stress"] == "lethal_heat_shock"
    assert "CRITICAL:" in res["heat_stress_detail"]
    assert "provisional acute thermal tolerance threshold" in res["heat_stress_detail"]
    assert "75.0 °C" in res["heat_stress_detail"]

    # 2. VPD must detect severe transpirational drying tension (>3.0 kPa)
    assert res["vpd_status"] == "extreme_transpirational_stress"
    assert res["vpd_kpa"] is not None and res["vpd_kpa"] > 3.0

    # 3. Microclimate delta must capture the +49°C divergence from regional weather
    assert res["microclimate_delta_c"] == 49.0

    # 4. Fungal pathogens must have infection suitability suppressed by 75°C heat
    assert len(res["diseases"]) == 4
    for d in res["diseases"]:
        assert d["risk_level"] == "low", f"{d['disease']} must be low at 75°C"
        assert d["suitability_score"] == 0.0, f"{d['disease']} suitability must be 0%"
        temp_factor = next(f for f in d["factors"] if f["name"] == "Temperature")
        assert "exceeds maximum thermal threshold for infection" in temp_factor["detail"]
        # Ensure unsupported mortality/death claims are absent
        assert "dead" not in temp_factor["detail"].lower()
        assert "inactivated" not in temp_factor["detail"].lower()
        assert "sterilized" not in temp_factor["detail"].lower()

    # Overall disease risk must be low (environmental suitability suppressed)
    assert res["overall_risk"] == "low"


def test_optimal_disease_conditions_rice_blast():
    """Verify that under blast-favorable conditions (25°C, 92% RH, leaf wetness), blast is High/Very High."""
    inputs = InputBundle(
        air_temperature_c=25.0,
        ext_relative_humidity_2m=92.0,
        rain_detected=1,
        illuminance_lux=3000.0,
    )
    res = assess_crop("rice", inputs, growth_stage="tillering")

    blast = next(d for d in res["diseases"] if "Rice Blast" in d["disease"])
    assert blast["risk_level"] in ("high", "very_high")
    assert blast["suitability_score"] is not None and blast["suitability_score"] >= 75.0
    assert res["heat_stress"] == "optimal"


def test_wheat_stripe_rust_cold_vs_warm():
    """Verify Wheat Stripe Rust thrives at 12°C but is halted above 23°C [CIMMYT2020]."""
    # 1. Cool moist conditions (12°C, 85% RH)
    cool_inputs = InputBundle(
        air_temperature_c=12.0,
        ext_relative_humidity_2m=85.0,
        rain_detected=1,
    )
    res_cool = assess_crop("wheat", cool_inputs, growth_stage="jointing")
    rust_cool = next(d for d in res_cool["diseases"] if "Stripe Rust" in d["disease"])
    assert rust_cool["risk_level"] in ("high", "very_high")
    assert rust_cool["suitability_score"] >= 75.0

    # 2. Warm conditions (28°C, 85% RH) - Stripe rust halted
    warm_inputs = InputBundle(
        air_temperature_c=28.0,
        ext_relative_humidity_2m=85.0,
        rain_detected=1,
    )
    res_warm = assess_crop("wheat", warm_inputs, growth_stage="jointing")
    rust_warm = next(d for d in res_warm["diseases"] if "Stripe Rust" in d["disease"])
    assert rust_warm["risk_level"] == "low"
    assert rust_warm["suitability_score"] == 0.0


def test_pollen_sterility_heat_warning_rice():
    """Verify that rice at heading stage with 36°C temperature alerts spikelet sterility risk."""
    inputs = InputBundle(
        air_temperature_c=36.0,
        ext_relative_humidity_2m=60.0,
    )
    res = assess_crop("rice", inputs, growth_stage="heading")
    assert res["heat_stress"] == "mild_heat_stress"
    assert "spikelet sterility" in res["heat_stress_detail"].lower()


def test_vpd_classification_and_provenance():
    """Verify VPD calculations and mixed-source provenance attribution."""
    # Optimal regime: 24°C, 65% RH
    vpd_opt, status_opt, detail_opt, src_opt = calculate_vpd(
        24.0, 65.0, temp_source="BMP280 (microclimate)", rh_source="open-meteo"
    )
    assert vpd_opt is not None and 0.8 <= vpd_opt <= 1.2
    assert status_opt == "optimal"
    assert "mixed-source" in src_opt
    assert "mixed-source microclimate temp" in detail_opt

    # Regional source without local sensor
    vpd_reg, status_reg, detail_reg, src_reg = calculate_vpd(
        24.0, 65.0, temp_source="open-meteo", rh_source="open-meteo"
    )
    assert "open-meteo regional" in src_reg
    assert "mixed-source" not in detail_reg

    # Low VPD condensation regime: 20°C, 95% RH
    vpd_low, status_low, _, _ = calculate_vpd(20.0, 95.0)
    assert vpd_low is not None and vpd_low < 0.4
    assert status_low == "high_humidity_condensation"

    # Extreme drying stress: 42°C, 20% RH
    vpd_ext, status_ext, _, _ = calculate_vpd(42.0, 20.0)
    assert vpd_ext is not None and vpd_ext > 5.0
    assert status_ext == "extreme_transpirational_stress"


def test_recommendation_categories_and_no_blind_sprays():
    """Verify all 16 diseases across various conditions adhere to 4 categories without blind chemical sprays."""
    valid_prefixes = (
        "No action required:",
        "Continue monitoring:",
        "Investigate possible stress:",
        "Take specific evidence-supported action:",
        "Insufficient environmental observations",
    )
    banned_chemical_phrases = (
        "spray fungicide",
        "routine spray",
        "prophylactic chemical",
        "apply systemic pesticide",
        "blind chemical application",
    )

    test_scenarios = [
        # Normal
        InputBundle(air_temperature_c=25.0, ext_relative_humidity_2m=85.0, rain_detected=1),
        # Hot gun 75°C
        InputBundle(air_temperature_c=75.0, ext_relative_humidity_2m=90.0, rain_detected=1),
        # Dry cool
        InputBundle(air_temperature_c=18.0, ext_relative_humidity_2m=40.0, rain_detected=0),
        # Missing data
        InputBundle(air_temperature_c=None, ext_temperature_2m=None),
    ]

    for crop_id in ("rice", "wheat", "maize", "sugarcane"):
        for inp in test_scenarios:
            res = assess_crop(crop_id, inp)
            for d in res["diseases"]:
                rec = d["recommendation"]
                assert any(rec.startswith(p) for p in valid_prefixes), (
                    f"Recommendation must begin with a recognized category: {rec}"
                )
                for banned in banned_chemical_phrases:
                    assert banned not in rec.lower(), f"Banned chemical phrase found in: {rec}"


def test_dynamic_recalculation_on_condition_change():
    """Verify that disease suitability score updates dynamically when environmental conditions shift."""
    # 1. Warm favorable condition for Rice Blast: 26°C, 95% RH, wet
    favorable = InputBundle(
        air_temperature_c=26.0,
        ext_relative_humidity_2m=95.0,
        rain_detected=1,
    )
    res_fav = assess_crop("rice", favorable)
    blast_fav = next(d for d in res_fav["diseases"] if "Rice Blast" in d["disease"])
    assert blast_fav["suitability_score"] > 80.0

    # 2. Shift temperature to 37°C (exceeding Blast T_max 35°C): suitability must drop to 0%
    high_temp = InputBundle(
        air_temperature_c=37.0,
        ext_relative_humidity_2m=95.0,
        rain_detected=1,
    )
    res_high = assess_crop("rice", high_temp)
    blast_high = next(d for d in res_high["diseases"] if "Rice Blast" in d["disease"])
    assert blast_high["suitability_score"] == 0.0
    assert blast_high["risk_level"] == "low"

    # 3. Shift humidity to 45% (dry air): suitability must drop
    dry = InputBundle(
        air_temperature_c=26.0,
        ext_relative_humidity_2m=45.0,
        rain_detected=0,
    )
    res_dry = assess_crop("rice", dry)
    blast_dry = next(d for d in res_dry["diseases"] if "Rice Blast" in d["disease"])
    assert blast_dry["suitability_score"] < blast_fav["suitability_score"]

    # 4. Missing inputs: confidence must drop to insufficient_data
    missing = InputBundle(
        air_temperature_c=None,
        ext_temperature_2m=None,
        ext_relative_humidity_2m=None,
    )
    res_missing = assess_crop("rice", missing)
    assert "temperature" in res_missing["missing_inputs"]
    assert res_missing["overall_risk"] == "insufficient_data"


def test_all_crops_evaluation_smoke():
    """Smoke test assessing all 4 crops to verify schema validity and 4 diseases returned for each."""
    inputs = InputBundle(
        air_temperature_c=24.0,
        ext_relative_humidity_2m=70.0,
        soil_moisture_pct=65.0,
        rain_detected=0,
        illuminance_lux=25000.0,
        water_level_pct=80.0,
    )
    for crop_id in ("rice", "wheat", "maize", "sugarcane"):
        res = assess_crop(crop_id, inputs)
        assert res["crop"] == crop_id
        assert len(res["diseases"]) == 4
        assert res["heat_stress"] == "optimal"
        assert res["vpd_kpa"] is not None
        assert "overall_risk" in res
