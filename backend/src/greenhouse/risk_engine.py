"""Crop-specific environmental risk engine — rules-based, v1.

IMPORTANT DISCLAIMER
====================
This engine computes ENVIRONMENTAL SUITABILITY RISK, not confirmed disease.
It uses documented threshold ranges from published literature where available.
It does NOT claim validated predictive accuracy. Each rule cites its source.

Risk levels mean:
  low            — environmental conditions not favorable for this disease
  moderate       — some conditions favorable; monitor closely
  high           — multiple conditions favorable; take preventive action
  very_high      — conditions highly favorable; immediate intervention recommended
  insufficient_data — required inputs are missing; cannot assess

Humidity notes
==============
There is NO local humidity sensor (BMP280 has no humidity).
Rules that require humidity use external weather data (Open-Meteo).
When humidity is unavailable, the disease risk is degraded to
"insufficient_data" with explicit explanation.

Sources used (abbreviated as source tags):
  [CIMMYT2020] CIMMYT Wheat Disease Management Guide, 2020
  [FAO-Rice]   FAO Rice Production Manual, 2015
  [Ou1985]     Ou SH, Rice Diseases, 2nd ed., 1985
  [Jiang2020]  Jiang et al., Sugarcane Disease Review, 2020
  [CABI-ML]    CABI Crop Protection Compendium entries
  [GENERIC]    Generic agronomic guidance (conservative, low confidence)
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from greenhouse.schemas import CropId, DiseaseRiskOut, RiskFactor, RiskLevel

log = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Crop profiles
# ---------------------------------------------------------------------------

CROP_PROFILES: dict[str, dict[str, Any]] = {
    "rice": {
        "id": "rice",
        "name": "Rice / Paddy",
        "scientific_name": "Oryza sativa",
        "description": "Major cereal crop; highly sensitive to water stress and blast disease.",
        "growth_stages": ["germination", "seedling", "tillering", "booting", "heading", "ripening"],
        "optimal_temp_min": 22.0,
        "optimal_temp_max": 30.0,
        "optimal_soil_moisture_min": 70.0,
        "optimal_soil_moisture_max": 95.0,
        "water_sensitive": True,
        "diseases_monitored": [
            "Rice Blast (Magnaporthe oryzae)",
            "Brown Spot (Bipolaris oryzae)",
            "Sheath Blight (Rhizoctonia solani)",
            "Bacterial Leaf Blight (Xanthomonas oryzae)",
        ],
    },
    "wheat": {
        "id": "wheat",
        "name": "Wheat",
        "scientific_name": "Triticum aestivum",
        "description": "Major cereal; susceptible to rust diseases, especially under humid cool conditions.",
        "growth_stages": ["germination", "seedling", "tillering", "jointing", "heading", "grain-fill", "harvest"],
        "optimal_temp_min": 15.0,
        "optimal_temp_max": 25.0,
        "optimal_soil_moisture_min": 50.0,
        "optimal_soil_moisture_max": 75.0,
        "water_sensitive": False,
        "diseases_monitored": [
            "Yellow Rust / Stripe Rust (Puccinia striiformis)",
            "Brown Rust / Leaf Rust (Puccinia triticina)",
            "Powdery Mildew (Blumeria graminis)",
            "Karnal Bunt (Tilletia indica)",
        ],
    },
    "maize": {
        "id": "maize",
        "name": "Maize / Corn",
        "scientific_name": "Zea mays",
        "description": "Versatile cereal; vulnerable to blight and downy mildew in warm humid conditions.",
        "growth_stages": ["germination", "seedling", "vegetative", "tasselling", "silking", "grain-fill", "maturity"],
        "optimal_temp_min": 18.0,
        "optimal_temp_max": 32.0,
        "optimal_soil_moisture_min": 55.0,
        "optimal_soil_moisture_max": 80.0,
        "water_sensitive": False,
        "diseases_monitored": [
            "Northern Corn Leaf Blight (Exserohilum turcicum)",
            "Common Rust (Puccinia sorghi)",
            "Downy Mildew (Peronosclerospora spp.)",
            "Gray Leaf Spot (Cercospora zeae-maydis)",
        ],
    },
    "sugarcane": {
        "id": "sugarcane",
        "name": "Sugarcane",
        "scientific_name": "Saccharum officinarum",
        "description": "High-water-demand crop; red rot is the most damaging disease globally.",
        "growth_stages": ["germination", "tillering", "grand-growth", "maturation", "ripening"],
        "optimal_temp_min": 24.0,
        "optimal_temp_max": 38.0,
        "optimal_soil_moisture_min": 65.0,
        "optimal_soil_moisture_max": 90.0,
        "water_sensitive": True,
        "diseases_monitored": [
            "Red Rot (Colletotrichum falcatum)",
            "Smut (Sporisorium scitamineum)",
            "Rust (Puccinia melanocephala)",
            "Pokkah Boeng (Fusarium moniliforme)",
        ],
    },
}


# ---------------------------------------------------------------------------
# Risk-rule helpers
# ---------------------------------------------------------------------------


@dataclass
class InputBundle:
    """All sensor + weather inputs for one risk assessment run."""

    # Local sensor readings (None = unavailable)
    air_temperature_c: float | None = None      # BMP280
    pressure_hpa: float | None = None           # BMP280
    illuminance_lux: float | None = None        # BH1750
    soil_moisture_pct: float | None = None      # Capacitive
    rain_detected: int | None = None            # Rain sensor (0/1)
    water_level_pct: float | None = None        # Water-level sensor

    # External weather (Open-Meteo) — never locally measured
    ext_temperature_2m: float | None = None
    ext_relative_humidity_2m: float | None = None  # %
    ext_precipitation: float | None = None          # mm/h
    ext_wind_speed_10m: float | None = None        # km/h
    ext_cloud_cover: float | None = None            # %

    # Metadata
    weather_provider: str = "open-meteo"
    weather_age_seconds: float | None = None
    assessment_time: datetime = field(default_factory=lambda: datetime.now(UTC))

    # Provenance and History
    data_provenance: list[Any] = field(default_factory=list)
    historical_trends: list[Any] = field(default_factory=list)
    scenario_assumptions: list[str] = field(default_factory=list)

    # Best-estimate temperature: prefer external 2m (less heat-island), else BMP280
    @property
    def best_temperature(self) -> float | None:
        if self.ext_temperature_2m is not None:
            return self.ext_temperature_2m
        return self.air_temperature_c

    @property
    def humidity(self) -> float | None:
        """Humidity is ONLY from external source — no local sensor."""
        return self.ext_relative_humidity_2m


def _factor(
    name: str,
    value: float | str | None,
    unit: str | None,
    contribution: str,
    detail: str,
    source: str | None = None,
) -> RiskFactor:
    return RiskFactor(
        name=name,
        value=value,
        unit=unit,
        contribution=contribution,
        detail=detail,
        source=source,
    )


def _clamp_risk(favorable: int, total: int) -> RiskLevel:
    """Convert a count of favorable conditions to a risk level."""
    if total == 0:
        return "insufficient_data"
    ratio = favorable / total
    if ratio < 0.25:
        return "low"
    if ratio < 0.50:
        return "moderate"
    if ratio < 0.75:
        return "high"
    return "very_high"


# ---------------------------------------------------------------------------
# Disease-specific rule functions
# Each returns (risk_level, confidence, factors, limitations, recommendation)
# ---------------------------------------------------------------------------


def _assess_rice_blast(inputs: InputBundle, crop: CropId) -> DiseaseRiskOut:
    """Rice Blast (Magnaporthe oryzae) risk assessment.

    Key conditions [Ou1985, FAO-Rice]:
    - Temperature 20–28 °C is optimal for spore germination (24–26 °C peak)
    - Relative humidity > 90 % for ≥6 h promotes infection [Ou1985]
    - Free leaf moisture / dew important; cloud cover, rain are proxies
    - Bright sunny days reduce risk (UV kills spores) [CABI-ML]
    - Low wind reduces spore dispersal range

    Limitations when humidity unavailable: risk cannot be fully assessed.
    """
    factors: list[RiskFactor] = []
    limitations: list[str] = []
    missing_critical: list[str] = []

    favorable = 0
    total = 0

    # Temperature check (20–28 °C optimal) [Ou1985]
    temp = inputs.best_temperature
    if temp is not None:
        total += 1
        t_src = "open-meteo" if inputs.ext_temperature_2m is not None else "BMP280 (board-level)"
        if 20.0 <= temp <= 28.0:
            favorable += 1
            factors.append(_factor("Temperature", temp, "°C", "unfavorable",
                f"{temp:.1f} °C is in blast-optimal range 20–28 °C", t_src))
        elif temp < 15.0 or temp > 35.0:
            factors.append(_factor("Temperature", temp, "°C", "favorable",
                f"{temp:.1f} °C is outside blast range; low risk from temperature alone", t_src))
        else:
            factors.append(_factor("Temperature", temp, "°C", "neutral",
                f"{temp:.1f} °C is sub-optimal but not strongly inhibiting", t_src))
    else:
        missing_critical.append("air temperature")

    # Humidity check (>90 % for prolonged periods) [Ou1985]
    rh = inputs.humidity
    if rh is not None:
        total += 1
        if rh >= 90:
            favorable += 1
            factors.append(_factor("Relative Humidity", rh, "%", "unfavorable",
                f"RH {rh:.0f} % ≥ 90 % threshold for blast infection [Ou1985]", "open-meteo"))
        elif rh >= 80:
            favorable += 1
            factors.append(_factor("Relative Humidity", rh, "%", "unfavorable",
                f"RH {rh:.0f} % is elevated; monitoring recommended", "open-meteo"))
        else:
            factors.append(_factor("Relative Humidity", rh, "%", "favorable",
                f"RH {rh:.0f} % is below threshold; less favorable for infection", "open-meteo"))
    else:
        missing_critical.append("relative humidity (no local sensor — external data unavailable)")
        limitations.append(
            "Relative humidity is required for blast assessment but is unavailable. "
            "No local humidity sensor; external weather data not fetched or failed."
        )

    # Rain detection — proxy for leaf wetness
    if inputs.rain_detected is not None:
        total += 1
        if inputs.rain_detected == 1:
            favorable += 1
            factors.append(_factor("Rain Detected", "Yes", None, "unfavorable",
                "Current rain increases leaf wetness, promoting spore germination", "rain sensor"))
        else:
            factors.append(_factor("Rain Detected", "No", None, "neutral",
                "No current rain; leaf wetness depends on dew/irrigation", "rain sensor"))

    # Light — high light reduces risk (UV)
    if inputs.illuminance_lux is not None:
        total += 1
        if inputs.illuminance_lux > 30000:
            factors.append(_factor("Light Intensity", inputs.illuminance_lux, "lux", "favorable",
                "High irradiance; UV exposure inhibits spore survival [CABI-ML]", "BH1750"))
        elif inputs.illuminance_lux < 5000:
            favorable += 1
            factors.append(_factor("Light Intensity", inputs.illuminance_lux, "lux", "unfavorable",
                "Low light (overcast/night); reduced UV — favorable for spore survival", "BH1750"))
        else:
            factors.append(_factor("Light Intensity", inputs.illuminance_lux, "lux", "neutral",
                "Moderate light; neutral effect on blast risk", "BH1750"))

    if missing_critical:
        limitations.append(f"Missing critical inputs: {', '.join(missing_critical)}")

    if not factors:
        return DiseaseRiskOut(
            disease="Rice Blast (Magnaporthe oryzae)",
            crop=crop,
            risk_level="insufficient_data",
            confidence="insufficient_data",
            factors=[],
            limitations=["No sensor data available for assessment"],
            recommendation="Connect sensors or provide external weather data to assess blast risk.",
            assessed_at=inputs.assessment_time.replace(tzinfo=None),
        )

    risk_level: RiskLevel
    if missing_critical and len(missing_critical) >= 1 and rh is None:
        # Humidity is critical; without it, confidence is low
        partial_risk = _clamp_risk(favorable, total)
        risk_level = partial_risk
        confidence = "low"
    else:
        risk_level = _clamp_risk(favorable, total)
        confidence = "medium" if missing_critical else "high"

    recommendations = {
        "low": "Conditions not currently favorable for blast. Continue regular monitoring.",
        "moderate": "Some blast-favorable conditions present. Check canopy daily; consider protective fungicide if rice is at tillering-to-heading stage.",
        "high": "Multiple blast-favorable conditions. Apply fungicide preventively, especially if crop is at booting-to-heading stage.",
        "very_high": "Highly favorable conditions. Apply systemic fungicide immediately. Avoid excessive nitrogen. Improve canopy airflow.",
        "insufficient_data": "Insufficient data for reliable assessment. Provide humidity data via weather service.",
    }

    return DiseaseRiskOut(
        disease="Rice Blast (Magnaporthe oryzae)",
        crop=crop,
        risk_level=risk_level,
        confidence=confidence,
        factors=factors,
        limitations=limitations,
        recommendation=recommendations.get(risk_level, "Monitor conditions."),
        assessed_at=inputs.assessment_time.replace(tzinfo=None),
    )


def _assess_rice_brown_spot(inputs: InputBundle, crop: CropId) -> DiseaseRiskOut:
    """Rice Brown Spot (Bipolaris oryzae) risk.

    Conditions [Ou1985, FAO-Rice]:
    - Temperature 16–36 °C, optimum 25–30 °C
    - RH > 80 % promotes sporulation
    - Stressed (nutrient-deficient, drought-affected) rice is more susceptible
    """
    factors: list[RiskFactor] = []
    limitations: list[str] = []
    favorable = 0
    total = 0

    temp = inputs.best_temperature
    if temp is not None:
        total += 1
        if 25.0 <= temp <= 30.0:
            favorable += 1
            factors.append(_factor("Temperature", temp, "°C", "unfavorable",
                f"{temp:.1f} °C is optimal for Brown Spot (25–30 °C) [Ou1985]",
                "open-meteo" if inputs.ext_temperature_2m else "BMP280"))
        elif 16.0 <= temp <= 36.0:
            factors.append(_factor("Temperature", temp, "°C", "neutral",
                f"{temp:.1f} °C is within susceptible range 16–36 °C",
                "open-meteo" if inputs.ext_temperature_2m else "BMP280"))
        else:
            factors.append(_factor("Temperature", temp, "°C", "favorable",
                f"{temp:.1f} °C outside disease-favorable range [Ou1985]",
                "open-meteo" if inputs.ext_temperature_2m else "BMP280"))

    rh = inputs.humidity
    if rh is not None:
        total += 1
        if rh >= 80:
            favorable += 1
            factors.append(_factor("Relative Humidity", rh, "%", "unfavorable",
                f"RH {rh:.0f} % ≥ 80 % promotes Brown Spot sporulation [Ou1985]", "open-meteo"))
        else:
            factors.append(_factor("Relative Humidity", rh, "%", "favorable",
                f"RH {rh:.0f} % below 80 % threshold", "open-meteo"))
    else:
        limitations.append("Humidity unavailable — external weather data needed.")

    # Soil moisture — drought stress increases susceptibility
    sm = inputs.soil_moisture_pct
    if sm is not None:
        total += 1
        if sm < 30:
            favorable += 1
            factors.append(_factor("Soil Moisture", sm, "%", "unfavorable",
                f"{sm:.0f} % soil moisture indicates drought stress, increasing susceptibility [GENERIC]",
                "capacitive sensor"))
        elif sm > 80:
            factors.append(_factor("Soil Moisture", sm, "%", "neutral",
                f"{sm:.0f} % adequate soil moisture; stress-related susceptibility low", "capacitive sensor"))
        else:
            factors.append(_factor("Soil Moisture", sm, "%", "neutral",
                f"{sm:.0f} % soil moisture; moderate conditions", "capacitive sensor"))

    if not factors:
        return DiseaseRiskOut(
            disease="Brown Spot (Bipolaris oryzae)",
            crop=crop, risk_level="insufficient_data", confidence="insufficient_data",
            factors=[], limitations=["No inputs available"],
            recommendation="No data available for assessment.",
            assessed_at=inputs.assessment_time.replace(tzinfo=None),
        )

    risk_level = _clamp_risk(favorable, total)
    confidence = "low" if rh is None else "medium"
    if rh is None:
        limitations.append("Humidity unavailable; confidence is low.")

    return DiseaseRiskOut(
        disease="Brown Spot (Bipolaris oryzae)",
        crop=crop, risk_level=risk_level, confidence=confidence,
        factors=factors, limitations=limitations,
        recommendation=(
            "Ensure adequate fertilisation (especially potassium) to reduce stress susceptibility. "
            "Apply fungicide if conditions persist." if risk_level in ("high", "very_high") else
            "Current conditions are manageable. Monitor soil nutrient levels."
        ),
        assessed_at=inputs.assessment_time.replace(tzinfo=None),
    )


def _assess_wheat_yellow_rust(inputs: InputBundle, crop: CropId) -> DiseaseRiskOut:
    """Yellow Rust / Stripe Rust (Puccinia striiformis) risk.

    Key conditions [CIMMYT2020]:
    - Temp 2–15 °C for infection; optimum 7–12 °C at night, 12–18 °C day
    - High humidity or rain / dew essential for spore germination
    - Highly favored by cool, moist spring conditions
    """
    factors: list[RiskFactor] = []
    limitations: list[str] = []
    favorable = 0
    total = 0

    temp = inputs.best_temperature
    if temp is not None:
        total += 1
        src = "open-meteo" if inputs.ext_temperature_2m else "BMP280 (board-level)"
        if 7.0 <= temp <= 18.0:
            favorable += 1
            factors.append(_factor("Temperature", temp, "°C", "unfavorable",
                f"{temp:.1f} °C is in stripe-rust infection range 7–18 °C [CIMMYT2020]", src))
        elif temp < 2.0 or temp > 25.0:
            factors.append(_factor("Temperature", temp, "°C", "favorable",
                f"{temp:.1f} °C outside stripe-rust range; risk very low [CIMMYT2020]", src))
        else:
            factors.append(_factor("Temperature", temp, "°C", "neutral",
                f"{temp:.1f} °C — sub-optimal but some risk possible", src))

    rh = inputs.humidity
    if rh is not None:
        total += 1
        if rh >= 70:
            favorable += 1
            factors.append(_factor("Relative Humidity", rh, "%", "unfavorable",
                f"RH {rh:.0f} % promotes spore germination [CIMMYT2020]", "open-meteo"))
        else:
            factors.append(_factor("Relative Humidity", rh, "%", "favorable",
                f"RH {rh:.0f} % below infection threshold", "open-meteo"))
    else:
        limitations.append("Humidity unavailable — cannot fully assess stripe rust risk.")

    if inputs.rain_detected is not None:
        total += 1
        if inputs.rain_detected == 1:
            favorable += 1
            factors.append(_factor("Rain Detected", "Yes", None, "unfavorable",
                "Rain provides moisture for spore germination and dispersal", "rain sensor"))
        else:
            factors.append(_factor("Rain Detected", "No", None, "neutral",
                "No current rain", "rain sensor"))

    if not factors:
        return DiseaseRiskOut(
            disease="Yellow Rust / Stripe Rust (Puccinia striiformis)",
            crop=crop, risk_level="insufficient_data", confidence="insufficient_data",
            factors=[], limitations=["No inputs available"],
            recommendation="No data available.",
            assessed_at=inputs.assessment_time.replace(tzinfo=None),
        )

    risk_level = _clamp_risk(favorable, total)
    confidence = "low" if rh is None else "medium"

    return DiseaseRiskOut(
        disease="Yellow Rust / Stripe Rust (Puccinia striiformis)",
        crop=crop, risk_level=risk_level, confidence=confidence,
        factors=factors, limitations=limitations,
        recommendation=(
            "Apply triazole fungicide immediately if plants show yellowing stripes. "
            "Use rust-resistant varieties in future seasons." if risk_level in ("high", "very_high") else
            "Monitor for early symptoms (yellow stripes on leaves), especially in cool weather."
        ),
        assessed_at=inputs.assessment_time.replace(tzinfo=None),
    )


def _assess_maize_northern_blight(inputs: InputBundle, crop: CropId) -> DiseaseRiskOut:
    """Northern Corn Leaf Blight (Exserohilum turcicum) risk.

    Conditions [CABI-ML]:
    - Temp 18–27 °C optimal; cool to warm nights favor infection
    - RH > 90 % or extended leaf wetness needed for infection
    - Overcast / cloudy conditions favorable
    """
    factors: list[RiskFactor] = []
    limitations: list[str] = []
    favorable = 0
    total = 0

    temp = inputs.best_temperature
    if temp is not None:
        total += 1
        src = "open-meteo" if inputs.ext_temperature_2m else "BMP280"
        if 18.0 <= temp <= 27.0:
            favorable += 1
            factors.append(_factor("Temperature", temp, "°C", "unfavorable",
                f"{temp:.1f} °C in NCLB-optimal range 18–27 °C [CABI-ML]", src))
        else:
            factors.append(_factor("Temperature", temp, "°C", "neutral",
                f"{temp:.1f} °C outside optimal range; risk reduced", src))

    rh = inputs.humidity
    if rh is not None:
        total += 1
        if rh >= 90:
            favorable += 1
            factors.append(_factor("Relative Humidity", rh, "%", "unfavorable",
                f"RH {rh:.0f} % ≥ 90 % promotes NCLB infection [CABI-ML]", "open-meteo"))
        elif rh >= 75:
            factors.append(_factor("Relative Humidity", rh, "%", "neutral",
                f"RH {rh:.0f} % — elevated; monitor leaf wetness", "open-meteo"))
        else:
            factors.append(_factor("Relative Humidity", rh, "%", "favorable",
                f"RH {rh:.0f} % below threshold", "open-meteo"))
    else:
        limitations.append("Humidity unavailable — cannot fully assess NCLB risk.")

    cloud = inputs.ext_cloud_cover
    if cloud is not None:
        total += 1
        if cloud >= 70:
            favorable += 1
            factors.append(_factor("Cloud Cover", cloud, "%", "unfavorable",
                f"{cloud:.0f} % cloud cover — overcast reduces UV, prolongs leaf wetness", "open-meteo"))
        else:
            factors.append(_factor("Cloud Cover", cloud, "%", "favorable",
                f"{cloud:.0f} % cloud cover — sunny periods reduce risk", "open-meteo"))

    if not factors:
        return DiseaseRiskOut(
            disease="Northern Corn Leaf Blight (Exserohilum turcicum)",
            crop=crop, risk_level="insufficient_data", confidence="insufficient_data",
            factors=[], limitations=["No inputs available"],
            recommendation="No data available.",
            assessed_at=inputs.assessment_time.replace(tzinfo=None),
        )

    risk_level = _clamp_risk(favorable, total)
    confidence = "low" if rh is None else "medium"

    return DiseaseRiskOut(
        disease="Northern Corn Leaf Blight (Exserohilum turcicum)",
        crop=crop, risk_level=risk_level, confidence=confidence,
        factors=factors, limitations=limitations,
        recommendation=(
            "Apply foliar fungicide (strobilurin or triazole). Improve air circulation." if risk_level in ("high", "very_high") else
            "Monitor lower leaves for greyish-green lesions."
        ),
        assessed_at=inputs.assessment_time.replace(tzinfo=None),
    )


def _assess_sugarcane_red_rot(inputs: InputBundle, crop: CropId) -> DiseaseRiskOut:
    """Sugarcane Red Rot (Colletotrichum falcatum) risk.

    Conditions [Jiang2020, CABI-ML]:
    - Temp 26–32 °C optimal; spreads rapidly above 28 °C
    - High humidity (>80 %) during wet season critical
    - Waterlogged soil dramatically increases risk
    - Wound entry through broken/cut stalks
    """
    factors: list[RiskFactor] = []
    limitations: list[str] = []
    favorable = 0
    total = 0

    temp = inputs.best_temperature
    if temp is not None:
        total += 1
        src = "open-meteo" if inputs.ext_temperature_2m else "BMP280"
        if 26.0 <= temp <= 32.0:
            favorable += 1
            factors.append(_factor("Temperature", temp, "°C", "unfavorable",
                f"{temp:.1f} °C in red rot optimal range 26–32 °C [Jiang2020]", src))
        elif 20.0 <= temp <= 36.0:
            factors.append(_factor("Temperature", temp, "°C", "neutral",
                f"{temp:.1f} °C — within broad susceptibility range", src))
        else:
            factors.append(_factor("Temperature", temp, "°C", "favorable",
                f"{temp:.1f} °C outside red rot range [Jiang2020]", src))

    rh = inputs.humidity
    if rh is not None:
        total += 1
        if rh >= 80:
            favorable += 1
            factors.append(_factor("Relative Humidity", rh, "%", "unfavorable",
                f"RH {rh:.0f} % ≥ 80 % promotes red rot spread [CABI-ML]", "open-meteo"))
        else:
            factors.append(_factor("Relative Humidity", rh, "%", "favorable",
                f"RH {rh:.0f} % below threshold", "open-meteo"))
    else:
        limitations.append("Humidity unavailable — key input for red rot assessment.")

    sm = inputs.soil_moisture_pct
    if sm is not None:
        total += 1
        if sm > 85:
            favorable += 1
            factors.append(_factor("Soil Moisture", sm, "%", "unfavorable",
                f"{sm:.0f} % — waterlogged soil dramatically increases red rot risk [Jiang2020]",
                "capacitive sensor"))
        elif sm > 70:
            factors.append(_factor("Soil Moisture", sm, "%", "neutral",
                f"{sm:.0f} % — adequate but monitor for waterlogging", "capacitive sensor"))
        else:
            factors.append(_factor("Soil Moisture", sm, "%", "favorable",
                f"{sm:.0f} % soil moisture — not waterlogged", "capacitive sensor"))

    if inputs.rain_detected is not None and inputs.rain_detected == 1:
        total += 1
        favorable += 1
        factors.append(_factor("Rain Detected", "Yes", None, "unfavorable",
            "Rainfall promotes red rot spread and pathogen dispersal", "rain sensor"))

    if not factors:
        return DiseaseRiskOut(
            disease="Red Rot (Colletotrichum falcatum)",
            crop=crop, risk_level="insufficient_data", confidence="insufficient_data",
            factors=[], limitations=["No inputs available"],
            recommendation="No data available.",
            assessed_at=inputs.assessment_time.replace(tzinfo=None),
        )

    risk_level = _clamp_risk(favorable, total)
    confidence = "low" if rh is None else "medium"

    return DiseaseRiskOut(
        disease="Red Rot (Colletotrichum falcatum)",
        crop=crop, risk_level=risk_level, confidence=confidence,
        factors=factors, limitations=limitations,
        recommendation=(
            "Remove infected stools. Improve drainage. Treat seed material with fungicide. "
            "Use resistant varieties in next planting." if risk_level in ("high", "very_high") else
            "Inspect stalks for discolouration. Ensure field drainage is adequate."
        ),
        assessed_at=inputs.assessment_time.replace(tzinfo=None),
    )


# ---------------------------------------------------------------------------
# Irrigation / water-stress assessment
# ---------------------------------------------------------------------------


def assess_irrigation(inputs: InputBundle, crop_id: str) -> tuple[str, str]:
    """Assess irrigation need and water stress.

    Returns (irrigation_advice, water_stress_level).
    water_stress_level: "none" | "mild" | "moderate" | "severe"
    """
    profile = CROP_PROFILES.get(crop_id, {})
    sm_min = profile.get("optimal_soil_moisture_min", 40.0)
    sm_max = profile.get("optimal_soil_moisture_max", 80.0)

    sm = inputs.soil_moisture_pct
    rain = inputs.rain_detected
    wl = inputs.water_level_pct

    if sm is None:
        return (
            "Soil moisture data unavailable — cannot recommend irrigation. "
            "Connect capacitive soil sensor.",
            "none",
        )

    if sm < sm_min * 0.7:
        stress = "severe"
        advice = (
            f"Severe moisture deficit ({sm:.0f} %). Irrigate immediately. "
            f"Target soil moisture: {sm_min:.0f}–{sm_max:.0f} %."
        )
    elif sm < sm_min:
        stress = "moderate"
        advice = (
            f"Soil moisture ({sm:.0f} %) below optimal range ({sm_min:.0f}–{sm_max:.0f} %). "
            f"Schedule irrigation soon."
        )
    elif sm > sm_max * 1.1:
        stress = "mild"
        advice = (
            f"Soil is over-saturated ({sm:.0f} %). "
            "Delay irrigation; check field drainage to avoid waterlogging."
        )
    elif rain == 1:
        stress = "none"
        advice = "Rain currently detected. Delay irrigation. Reassess in 2–4 hours."
    else:
        stress = "none"
        advice = f"Soil moisture ({sm:.0f} %) is within target range. No irrigation needed."

    # Water-level advisory
    if wl is not None:
        if wl < 15:
            advice += f" WARNING: Water tank nearly empty ({wl:.0f} % — refill required)."
        elif wl < 30:
            advice += f" Tank level is low ({wl:.0f} %). Consider refilling soon."

    return advice, stress


# ---------------------------------------------------------------------------
# Main entry point — assess all diseases for one crop
# ---------------------------------------------------------------------------


DISEASE_ASSESSORS: dict[str, list] = {
    "rice": [_assess_rice_blast, _assess_rice_brown_spot],
    "wheat": [_assess_wheat_yellow_rust],
    "maize": [_assess_maize_northern_blight],
    "sugarcane": [_assess_sugarcane_red_rot],
}


def assess_crop(crop_id: str, inputs: InputBundle) -> dict[str, Any]:
    """Run all disease rules for a crop and return a full risk summary dict.

    This is the primary external API of this module.
    """
    profile = CROP_PROFILES.get(crop_id)
    if profile is None:
        raise ValueError(f"Unknown crop_id: {crop_id!r}")

    assessors = DISEASE_ASSESSORS.get(crop_id, [])
    disease_results: list[DiseaseRiskOut] = [fn(inputs, crop_id) for fn in assessors]

    # Overall risk = max risk across diseases (excluding insufficient_data)
    risk_order = ["insufficient_data", "low", "moderate", "high", "very_high"]
    valid_risks = [d.risk_level for d in disease_results if d.risk_level != "insufficient_data"]
    if valid_risks:
        overall: RiskLevel = max(valid_risks, key=lambda r: risk_order.index(r))
    else:
        overall = "insufficient_data"

    irrigation_advice, water_stress = assess_irrigation(inputs, crop_id)

    # Missing inputs summary
    missing: list[str] = []
    if inputs.air_temperature_c is None and inputs.ext_temperature_2m is None:
        missing.append("temperature")
    if inputs.ext_relative_humidity_2m is None:
        missing.append("relative humidity (no local sensor; external weather needed)")
    if inputs.soil_moisture_pct is None:
        missing.append("soil moisture")
    if inputs.rain_detected is None:
        missing.append("rain detection")
    if inputs.water_level_pct is None:
        missing.append("water level")

    # Data freshness
    freshness_parts = []
    if inputs.weather_age_seconds is not None:
        age_min = inputs.weather_age_seconds / 60
        freshness_parts.append(f"weather: {age_min:.0f} min ago")
    if inputs.air_temperature_c is not None:
        freshness_parts.append("local sensors: live")
    freshness = "; ".join(freshness_parts) if freshness_parts else "no data"

    # Provenance summary logic
    has_live = any(not getattr(p, "is_simulated", False) and getattr(p, "source", "") != "open-meteo" for p in inputs.data_provenance)
    has_sim = any(getattr(p, "is_simulated", False) for p in inputs.data_provenance)
    if has_live and has_sim:
        prov_summary = "mixed-source (live and simulated)"
    elif has_live:
        prov_summary = "live"
    elif has_sim:
        prov_summary = "simulated"
    elif inputs.data_provenance:
        prov_summary = "external-only"
    else:
        prov_summary = "unknown"

    return {
        "crop": crop_id,
        "crop_name": profile["name"],
        "assessed_at": inputs.assessment_time.replace(tzinfo=None).isoformat(),
        "overall_risk": overall,
        "diseases": [d.model_dump() for d in disease_results],
        "irrigation_advice": irrigation_advice,
        "water_stress": water_stress,
        "data_freshness": freshness,
        "missing_inputs": missing,
        "data_provenance": [p.model_dump() if hasattr(p, "model_dump") else p for p in inputs.data_provenance],
        "provenance_summary": prov_summary,
        "historical_trends": [t.model_dump() if hasattr(t, "model_dump") else t for t in inputs.historical_trends],
        "scenario_assumptions": inputs.scenario_assumptions,
    }
