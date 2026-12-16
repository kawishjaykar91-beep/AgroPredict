"""Tests for the FAO-56 irrigation service and advisory endpoints."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
import pytest
from fastapi.testclient import TestClient

from greenhouse import irrigation, weather
from greenhouse.models import Reading, WeatherObservation
from greenhouse.schemas import IrrigationAdvisoryOut


def test_fao56_example18_benchmark() -> None:
    """Validate calculated ET0 against official FAO-56 Paper 56 Example 18 (Uccle, Belgium).

    Benchmark Conditions:
      Location: Uccle, Belgium (50.8°N, elevation 100 m, Day of year J=187)
      Tmax = 21.5°C, Tmin = 12.3°C, Tmean = 16.9°C
      RHmax = 84%, RHmin = 63%
      u10 = 10 km/h (u2 = 2.08 m/s via log wind profile)
      Rs = 22.1 MJ/(m²·day)
      P = 100.1 kPa (1001 hPa)
    Expected Target: ET0 = 3.9 mm/day (within +/- 0.1 mm/day tolerance).
    """
    et0 = irrigation.calculate_penman_monteith_daily(
        t_mean=16.9,
        t_min=12.3,
        t_max=21.5,
        rh_mean=73.5,
        rh_min=63.0,
        rh_max=84.0,
        u10_kmh=10.0,
        rs_mj_m2=22.1,
        pressure_hpa=1001.0,
        lat_deg=50.8,
        day_of_year=187,
        elevation_m=100.0,
    )
    # FAO-56 benchmark is 3.9 mm/day
    assert 3.8 <= et0 <= 4.0, f"Expected ET0 approx 3.9 mm/day, got {et0}"


def test_penman_monteith_daily_benchmarks() -> None:
    """Verify FAO-56 Penman-Monteith daily ET0 calculation against standard physical bounds."""
    # Standard warm, semi-arid summer day
    et0 = irrigation.calculate_penman_monteith_daily(
        t_mean=25.0,
        t_min=18.0,
        t_max=32.0,
        rh_mean=50.0,
        u10_kmh=10.0,
        rs_mj_m2=20.0,
        pressure_hpa=1010.0,
    )
    assert 3.5 <= et0 <= 7.0
    assert isinstance(et0, float)

    # Cool, humid winter day should yield lower ET0
    et0_cool = irrigation.calculate_penman_monteith_daily(
        t_mean=10.0,
        t_min=5.0,
        t_max=15.0,
        rh_mean=85.0,
        u10_kmh=5.0,
        rs_mj_m2=8.0,
        pressure_hpa=1013.25,
    )
    assert 0.5 <= et0_cool < et0

    # Solar radiation missing proxy fallback (Hargreaves-Samani)
    et0_proxy = irrigation.calculate_penman_monteith_daily(
        t_mean=25.0,
        t_min=18.0,
        t_max=32.0,
        rh_mean=50.0,
        u10_kmh=10.0,
        rs_mj_m2=None,
    )
    assert et0_proxy > 0.0


def test_crop_kc_lookup_all_stages() -> None:
    """Verify Kc values for all 4 competition crops across all supported growth stages."""
    all_stages = {
        "rice": {
            "germination": 1.05,
            "seedling": 1.05,
            "tillering": 1.15,
            "booting": 1.20,
            "heading": 1.20,
            "ripening": 0.90,
        },
        "wheat": {
            "germination": 0.40,
            "seedling": 0.40,
            "tillering": 0.70,
            "jointing": 1.15,
            "heading": 1.15,
            "grain-fill": 1.15,
            "harvest": 0.30,
        },
        "maize": {
            "germination": 0.40,
            "seedling": 0.40,
            "vegetative": 0.80,
            "tasselling": 1.20,
            "silking": 1.20,
            "grain-fill": 1.15,
            "maturity": 0.60,
        },
        "sugarcane": {
            "germination": 0.40,
            "tillering": 0.85,
            "grand_growth": 1.25,
            "grand-growth": 1.25,
            "maturation": 0.75,
            "ripening": 0.75,
        },
    }

    for crop, stages in all_stages.items():
        for stage, expected_kc in stages.items():
            kc = irrigation.get_crop_kc(crop, stage)
            assert kc == expected_kc, f"Crop {crop} stage {stage} expected {expected_kc}, got {kc}"

    # Default fallback
    assert irrigation.get_crop_kc("rice", "unlisted") == 1.15
    assert irrigation.get_crop_kc("unknown_crop") == 1.0
    assert irrigation.get_crop_kc("sugarcane", "grand-growth") == 1.25
    assert irrigation.get_crop_kc("sugarcane", "maturation") == 0.75


def test_effective_precipitation() -> None:
    """Verify USDA SCS effective precipitation calculation."""
    assert irrigation.calculate_effective_precipitation(0.0) == 0.0
    assert irrigation.calculate_effective_precipitation(2.5) == 0.0
    assert irrigation.calculate_effective_precipitation(4.0) == 0.0

    peff = irrigation.calculate_effective_precipitation(15.0)
    assert peff == round(0.8 * 15.0 - 3.2, 2)
    assert peff > 0.0


def test_evaluate_soil_moisture_status() -> None:
    """Verify soil moisture status categorization against agronomic bounds."""
    status, _ = irrigation.evaluate_soil_moisture_status(None, 60.0, 85.0)
    assert status == "unavailable"

    status, _ = irrigation.evaluate_soil_moisture_status(40.0, 60.0, 85.0)
    assert status == "severe_deficit"

    status, _ = irrigation.evaluate_soil_moisture_status(55.0, 60.0, 85.0)
    assert status == "mild_deficit"

    status, _ = irrigation.evaluate_soil_moisture_status(75.0, 60.0, 85.0)
    assert status == "optimal"

    status, _ = irrigation.evaluate_soil_moisture_status(90.0, 60.0, 85.0)
    assert status == "saturated"


def test_api_irrigation_advisory_all_crops_and_stages(client: TestClient, viewer_headers: dict[str, str]) -> None:
    """Verify GET /api/irrigation/advisory responds for every crop and every supported stage."""
    all_stages = {
        "rice": ["seedling", "tillering", "booting", "heading", "ripening"],
        "wheat": ["seedling", "tillering", "jointing", "heading", "grain-fill", "harvest"],
        "maize": ["seedling", "vegetative", "tasselling", "silking", "grain-fill", "maturity"],
        "sugarcane": ["germination", "tillering", "grand_growth", "ripening"],
    }

    for crop, stages in all_stages.items():
        for stage in stages:
            resp = client.get(f"/api/irrigation/advisory?crop_id={crop}&growth_stage={stage}", headers=viewer_headers)
            assert resp.status_code == 200, f"Failed for {crop} stage {stage}: {resp.text}"
            data = resp.json()
            model = IrrigationAdvisoryOut.model_validate(data)
            assert model.crop_id == crop
            assert model.growth_stage == stage
            assert model.kc > 0.0
            assert model.et0_today_mm >= 0.0
            assert model.etc_today_mm >= 0.0
            assert model.et0_source in ("open-meteo-fao56", "fao56-penman-monteith-local", "climatological-fallback")


def test_api_irrigation_advisory_missing_weather_fallback(
    client: TestClient, viewer_headers: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify that when Open-Meteo is unavailable, local FAO-56 Penman-Monteith calculation takes over."""
    monkeypatch.setattr(weather, "get_daily_forecast", lambda lat, lon, days=7, bypass_cache=False: None)
    monkeypatch.setattr(weather, "get_current", lambda lat, lon, bypass_cache=False: {
        "temperature_2m": 26.5,
        "relative_humidity_2m": 55.0,
        "wind_speed_10m": 8.0,
        "precipitation": 0.0,
    })

    resp = client.get("/api/irrigation/advisory?crop_id=rice", headers=viewer_headers)
    assert resp.status_code == 200
    data = resp.json()
    model = IrrigationAdvisoryOut.model_validate(data)
    assert model.et0_source == "fao56-penman-monteith-local"
    assert model.et0_today_mm > 0.0
    assert model.etc_today_mm == round(model.kc * model.et0_today_mm, 2)


def test_api_irrigation_advisory_total_offline_climatological_fallback(
    client: TestClient, viewer_headers: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify that when all network and database observations are absent, a safe fallback is used."""
    monkeypatch.setattr(weather, "get_daily_forecast", lambda lat, lon, days=7, bypass_cache=False: None)
    monkeypatch.setattr(weather, "get_current", lambda lat, lon, bypass_cache=False: None)

    resp = client.get("/api/irrigation/advisory?crop_id=wheat", headers=viewer_headers)
    assert resp.status_code == 200
    data = resp.json()
    model = IrrigationAdvisoryOut.model_validate(data)
    assert model.et0_today_mm > 0.0
    assert model.etc_today_mm > 0.0
    assert model.soil_moisture_source in ("unavailable", "simulator", "esp32") or "simulated" in model.soil_moisture_source
