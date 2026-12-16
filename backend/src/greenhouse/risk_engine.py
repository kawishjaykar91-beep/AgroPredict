"""Crop-specific environmental risk engine — scientifically defensible, v2.1.

SCIENTIFIC PRINCIPLES & GOVERNANCE
==================================
1. BIOTIC ENVIRONMENTAL SUITABILITY RISK:
   - Evaluates environmental suitability for 16 major crop pathogens across
     Rice, Wheat, Maize, and Sugarcane.
   - Suitability is non-linear and governed by documented cardinal thermal
     envelopes (T_min, T_opt_low, T_opt_high, T_max) and moisture/wetness.
   - SCIENTIFIC BOUNDARY: S(T) = 0.0 indicates ambient thermal conditions
     suppress active infection and germination processes. It does NOT claim
     pathogen death, spore mortality, or field eradication from air temperature alone.
   - Disease suitability remains biologically independent of crop physiological stress.

2. ABIOTIC PHYSIOLOGICAL CROP STRESS:
   - Evaluates physiological thermal strain using documented cardinal thresholds
     (T_base, T_opt_min, T_opt_max, T_stress_heat, T_severe_injury, T_acute_shock_provisional).
   - Accounts for crop growth stage sensitivity (e.g. spikelet sterility at anthesis/heading for rice,
     pollen desiccation at silking for maize, grain-fill shock for wheat).
   - Lethal thresholds are provisional for acute exposure; field survival depends on tissue hydration
     and transpirational cooling.

3. VAPOR PRESSURE DEFICIT (VPD) & TELEMETRY PROVENANCE:
   - Computes continuous Vapor Pressure Deficit (VPD in kPa) from temperature and relative humidity.
   - Because the local BMP280 does not measure humidity, when local temperature is combined with
     regional Open-Meteo relative humidity, the result is explicitly attributed as an
     "estimated (mixed-source: BMP280 microclimate temperature + Open-Meteo regional humidity)".
   - Both input values, sources, and timestamps are exposed.

4. EVIDENCE-GROUNDED RECOMMENDATIONS:
   - The engine returns recommendations categorized into:
     * No action required
     * Continue monitoring
     * Investigate possible stress
     * Take a specific evidence-supported action
   - Does NOT automatically prescribe blind chemical pesticide spraying or unverified irrigation.

Sources cited:
  [Ou1985]      Ou SH, Rice Diseases, 2nd ed., 1985
  [Yoshida1981] Yoshida S, Fundamentals of Rice Crop Science, IRRI, 1981
  [Matsui2000]  Matsui T et al., High temperature at flowering inhibits pollen, Plant Prod Sci 3:430-434, 2000
  [Prasad2006]  Prasad PVV et al., Impact of high temperature on pollen viability in rice, Funct Plant Biol, 2006
  [FAO-Rice]    FAO Rice Production Manual, 2015
  [CIMMYT2020]  CIMMYT Wheat Disease Management Guide, 2020
  [Chen2005]    Chen XM, Epidemiology and control of stripe rust on wheat, 2005
  [Bolton2008]  Bolton MD et al., Wheat leaf rust caused by Puccinia triticina, 2008
  [Wardlaw2002] Wardlaw IF et al., Grain growth of wheat under heat stress, Funct Plant Biol 29:1069-1077, 2002
  [Stone1994]   Stone PJ, Nicolas ME, Wheat grain development under high temperature, Aust J Plant Physiol, 1994
  [Nagarajan97] Nagarajan S et al., Karnal Bunt of Wheat: A Review, 1997
  [CABI-ML]     CABI Crop Protection Compendium entries (Maize & Sugarcane)
  [Schoper1987] Schoper JB et al., Maize pollen viability under heat stress, Plant Physiol 83:121-125, 1987
  [Herrero1980] Herrero MP, Johnson RR, High temperature effects on maize silk receptivity, Crop Sci, 1980
  [Jiang2020]   Jiang et al., Sugarcane Disease Review, 2020
  [Inman1994]   Inman-Bamber NG, Temperature effects on sugarcane development, Field Crops Res, 1994
  [Viswan2010]  Viswanathan R, Red rot of sugarcane, 2010
  [FAO56]       Allen RG et al., FAO-56 Crop Evapotranspiration, 1998
"""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from greenhouse.disease_management import get_disease_management
from greenhouse.schemas import CropId, DiseaseManagementOut, DiseaseRiskOut, RiskFactor, RiskLevel

log = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Crop profiles with documented physiological thermal envelopes & provenance
# ---------------------------------------------------------------------------

CROP_PROFILES: dict[str, dict[str, Any]] = {
    "rice": {
        "id": "rice",
        "name": "Rice / Paddy",
        "scientific_name": "Oryza sativa",
        "description": "Major cereal crop; sensitive to high-temperature spikelet sterility and blast disease.",
        "growth_stages": ["germination", "seedling", "tillering", "booting", "heading", "ripening"],
        "optimal_temp_min": 22.0,
        "optimal_temp_max": 30.0,
        "temp_base": 10.0,
        "temp_crit": 35.0,
        "temp_severe": 40.0,
        "temp_lethal": 48.0,
        "optimal_soil_moisture_min": 70.0,
        "optimal_soil_moisture_max": 95.0,
        "water_sensitive": True,
        "thermal_envelope": {
            "t_base": 10.0,
            "t_opt_min": 22.0,
            "t_opt_max": 30.0,
            "t_stress_heat": 35.0,
            "t_severe_injury": 40.0,
            "t_acute_shock_provisional": 48.0,
            "stage_critical_limits": {
                "heading": (35.0, "Spikelet sterility hazard during anthesis [Matsui2000, Prasad2006]"),
                "booting": (35.0, "Microspore development impairment [Yoshida1981]"),
                "seedling": (13.0, "Chilling stunting hazard [FAO-Rice]"),
            },
            "evidence_citations": [
                "Yoshida S (1981) Fundamentals of Rice Crop Science. IRRI.",
                "Matsui T et al. (2000) High temperature at flowering inhibits pollen. Plant Prod Sci 3:430-434.",
                "Prasad PVV et al. (2006) Impact of high temperature on pollen viability in rice. Funct Plant Biol 33:1077-1085.",
            ],
            "uncertainty_note": "Field canopy temperature may deviate from ambient air by 2–6°C depending on transpirational cooling and solar irradiance. Lethal limits represent acute short-term heat shock thresholds and are provisional.",
        },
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
        "description": "Major temperate cereal; highly sensitive to rusts in cool-humid weather and heat shock during grain filling.",
        "growth_stages": ["germination", "seedling", "tillering", "jointing", "heading", "grain-fill", "harvest"],
        "optimal_temp_min": 15.0,
        "optimal_temp_max": 22.0,
        "temp_base": 4.0,
        "temp_crit": 28.0,
        "temp_severe": 34.0,
        "temp_lethal": 42.0,
        "optimal_soil_moisture_min": 50.0,
        "optimal_soil_moisture_max": 75.0,
        "water_sensitive": False,
        "thermal_envelope": {
            "t_base": 4.0,
            "t_opt_min": 15.0,
            "t_opt_max": 22.0,
            "t_stress_heat": 28.0,
            "t_severe_injury": 34.0,
            "t_acute_shock_provisional": 42.0,
            "stage_critical_limits": {
                "heading": (28.0, "Pollen viability impairment [CIMMYT2020]"),
                "grain-fill": (28.0, "Accelerated senescence and starch synthesis inhibition [Wardlaw2002, Stone1994]"),
                "jointing": (30.0, "Spikelet abortion during reproductive development [CIMMYT2020]"),
            },
            "evidence_citations": [
                "Stone PJ, Nicolas ME (1994) Wheat grain development under high temperature. Aust J Plant Physiol 21:887-900.",
                "Wardlaw IF et al. (2002) Grain growth of wheat under heat stress. Funct Plant Biol 29:1069-1077.",
                "Acevedo E et al. (2002) Wheat Growth and Physiology. FAO Plant Production and Protection Series.",
            ],
            "uncertainty_note": "Wheat is particularly vulnerable to supra-optimal temperatures during reproductive stages. Lethal thresholds are provisional for acute exposure.",
        },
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
        "description": "Versatile cereal; vulnerable to leaf blights in warm-humid conditions and silk desiccation during heatwaves.",
        "growth_stages": ["germination", "seedling", "vegetative", "tasselling", "silking", "grain-fill", "maturity"],
        "optimal_temp_min": 20.0,
        "optimal_temp_max": 30.0,
        "temp_base": 10.0,
        "temp_crit": 35.0,
        "temp_severe": 40.0,
        "temp_lethal": 46.0,
        "optimal_soil_moisture_min": 55.0,
        "optimal_soil_moisture_max": 80.0,
        "water_sensitive": False,
        "thermal_envelope": {
            "t_base": 10.0,
            "t_opt_min": 20.0,
            "t_opt_max": 30.0,
            "t_stress_heat": 35.0,
            "t_severe_injury": 40.0,
            "t_acute_shock_provisional": 46.0,
            "stage_critical_limits": {
                "tasselling": (35.0, "Pollen desiccation and shedding inhibition [Schoper1987]"),
                "silking": (35.0, "Silk drying causing anthesis-silking interval widening [Herrero1980]"),
                "grain-fill": (36.0, "Reduced grain-filling duration and kernel abortion [CABI-ML]"),
            },
            "evidence_citations": [
                "Schoper JB et al. (1987) Maize pollen viability under heat stress. Plant Physiol 83:121-125.",
                "Herrero MP, Johnson RR (1980) High temperature effects on maize silk receptivity. Crop Sci 20:796-800.",
                "NeSmith DS, Ritchie JT (1992) Maize response to high temperatures during developmental phases. Field Crops Res.",
            ],
            "uncertainty_note": "High atmospheric VPD during pollination exacerbates silk desiccation even when soil moisture is adequate. Lethal thresholds are provisional.",
        },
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
        "description": "High-water-demand perennial; vulnerable to red rot and smut in hot, waterlogged environments.",
        "growth_stages": ["germination", "tillering", "grand-growth", "maturation", "ripening"],
        "optimal_temp_min": 24.0,
        "optimal_temp_max": 35.0,
        "temp_base": 15.0,
        "temp_crit": 38.0,
        "temp_severe": 43.0,
        "temp_lethal": 52.0,
        "optimal_soil_moisture_min": 65.0,
        "optimal_soil_moisture_max": 90.0,
        "water_sensitive": True,
        "thermal_envelope": {
            "t_base": 15.0,
            "t_opt_min": 24.0,
            "t_opt_max": 35.0,
            "t_stress_heat": 38.0,
            "t_severe_injury": 43.0,
            "t_acute_shock_provisional": 50.0,
            "stage_critical_limits": {
                "germination": (18.0, "Sett bud sprouting inhibited below 18°C [Inman1994]"),
                "grand-growth": (40.0, "Stomatal closure and reduced internode elongation [Jiang2020]"),
            },
            "evidence_citations": [
                "Inman-Bamber NG (1994) Temperature and seasonal effects on sugarcane growth and development. Field Crops Res 36:41-51.",
                "Jiang et al. (2020) Sugarcane Physiology and Pathology Compendium.",
                "Viswanathan R (2010) Plant Pathology in Sugarcane. Directorate of Sugarcane Breeding.",
            ],
            "uncertainty_note": "C4 metabolism allows high heat tolerance if root-zone moisture is available. Lethal limits represent acute cellular shock under high radiation and are provisional.",
        },
        "diseases_monitored": [
            "Red Rot (Colletotrichum falcatum)",
            "Sugarcane Smut (Sporisorium scitamineum)",
            "Sugarcane Rust (Puccinia melanocephala)",
            "Pokkah Boeng (Fusarium moniliforme)",
        ],
    },
}


# ---------------------------------------------------------------------------
# Telemetry input bundle
# ---------------------------------------------------------------------------


@dataclass
class InputBundle:
    """All sensor + weather inputs for one risk assessment run."""

    # Local sensor readings (None = unavailable)
    air_temperature_c: float | None = None      # BMP280
    pressure_hpa: float | None = None           # BMP280
    illuminance_lux: float | None = None        # BH1750
    soil_moisture_pct: float | None = None      # Capacitive probe
    rain_detected: int | None = None            # HW-103 surface wetness detector (0/1)
    water_level_pct: float | None = None        # Water-level sensor

    # External weather (Open-Meteo) — macro-environmental context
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

    @property
    def best_temperature(self) -> float | None:
        """Effective temperature for microclimate assessment.

        Prioritizes local hardware sensor (BMP280) when available, as microclimate
        temperature reflects the actual physical conditions experienced by the crop canopy.
        External Open-Meteo temperature serves as the macro-weather fallback.
        """
        if self.air_temperature_c is not None:
            return self.air_temperature_c
        return self.ext_temperature_2m

    @property
    def microclimate_delta(self) -> float | None:
        """Difference between local microclimate and external regional weather (local - ext)."""
        if self.air_temperature_c is not None and self.ext_temperature_2m is not None:
            return round(self.air_temperature_c - self.ext_temperature_2m, 1)
        return None

    @property
    def humidity(self) -> float | None:
        """Humidity is sourced from external regional weather (no on-board hygrometer)."""
        return self.ext_relative_humidity_2m


# ---------------------------------------------------------------------------
# Abiotic physiological stress & VPD calculations
# ---------------------------------------------------------------------------


def calculate_vpd(
    temp_c: float | None,
    rh_pct: float | None,
    temp_source: str = "BMP280 (microclimate)",
    rh_source: str = "open-meteo (regional)",
) -> tuple[float | None, str | None, str | None, str | None]:
    """Calculate Vapor Pressure Deficit (VPD in kPa) and classify transpirational status.

    Returns:
      (vpd_kpa, vpd_status, vpd_detail, vpd_source_attribution)

    Formula:
      e_s(T) = 0.61078 * exp((17.27 * T) / (T + 237.3))  [saturation vapor pressure, kPa]
      e_a = e_s(T) * (RH / 100.0)                         [actual vapor pressure, kPa]
      VPD = max(0.0, e_s - e_a)                           [vapor pressure deficit, kPa]
    """
    if temp_c is None or rh_pct is None:
        return None, None, None, None

    is_mixed = "microclimate" in temp_source.lower() or "bmp280" in temp_source.lower()
    source_attr = (
        "estimated (mixed-source: BMP280 microclimate temperature + Open-Meteo regional humidity)"
        if is_mixed else
        "open-meteo regional (co-located 2m temperature + humidity)"
    )

    es = 0.61078 * math.exp((17.27 * temp_c) / (temp_c + 237.3))
    ea = es * (max(0.0, min(100.0, rh_pct)) / 100.0)
    vpd = max(0.0, round(es - ea, 2))

    if vpd < 0.4:
        status = "high_humidity_condensation"
        base_desc = f"VPD is low ({vpd:.2f} kPa). Atmospheric evaporative demand is low; condensation on foliage promotes fungal infection suitability."
    elif vpd <= 1.2:
        status = "optimal"
        base_desc = f"VPD is optimal ({vpd:.2f} kPa). Crop can transpire freely and transport nutrients without excessive water loss."
    elif vpd <= 2.0:
        status = "mild_atmospheric_stress"
        base_desc = f"VPD is moderately elevated ({vpd:.2f} kPa). Atmospheric drying demand is increasing; monitor soil moisture."
    elif vpd <= 3.0:
        status = "high_transpirational_stress"
        base_desc = f"VPD is high ({vpd:.2f} kPa). Excessive transpirational pull; stomata constricting to conserve moisture."
    else:
        status = "extreme_transpirational_stress"
        base_desc = f"VPD is extreme ({vpd:.2f} kPa). Severe atmospheric drying tension; plant risks complete stomatal closure, wilting, and cavitation."

    prov_note = " (Estimated using mixed-source microclimate temp and regional humidity)" if is_mixed else ""
    detail = f"{base_desc}{prov_note}"

    return vpd, status, detail, source_attr


def assess_crop_thermal_stress(
    temp_c: float | None,
    crop_id: str,
    growth_stage: str | None = None,
) -> tuple[str, str, str | None]:
    """Assess physiological thermal stress on the crop using cardinal temperature thresholds.

    Returns: (heat_stress_level, detail_message, uncertainty_note)
    Levels: "optimal" | "mild_heat_stress" | "severe_heat_stress" | "lethal_heat_shock" | "cold_stress" | "frost_risk"
    """
    if temp_c is None:
        return "optimal", "Temperature data unavailable — cannot assess physiological heat stress.", None

    profile = CROP_PROFILES.get(crop_id, {})
    envelope = profile.get("thermal_envelope", {})
    t_base = envelope.get("t_base", profile.get("temp_base", 10.0))
    t_opt_min = envelope.get("t_opt_min", profile.get("optimal_temp_min", 20.0))
    t_opt_max = envelope.get("t_opt_max", profile.get("optimal_temp_max", 30.0))
    t_crit = envelope.get("t_stress_heat", profile.get("temp_crit", 35.0))
    t_severe = envelope.get("t_severe_injury", profile.get("temp_severe", 40.0))
    t_lethal = envelope.get("t_acute_shock_provisional", profile.get("temp_lethal", 48.0))
    crop_name = profile.get("name", crop_id)
    uncertainty = envelope.get("uncertainty_note")

    # Stage-specific limits check
    stage_limits = envelope.get("stage_critical_limits", {})
    stage_note = ""
    if growth_stage and growth_stage in stage_limits:
        limit_val, limit_desc = stage_limits[growth_stage]
        if temp_c >= limit_val:
            stage_note = f" Critical growth stage alert ({growth_stage}): {limit_desc}."

    if temp_c >= t_lethal:
        return (
            "lethal_heat_shock",
            f"CRITICAL: Measured air temperature ({temp_c:.1f} °C) exceeds provisional acute thermal tolerance threshold ({t_lethal:.0f} °C) for {crop_name}. High risk of acute tissue injury and transpirational failure. In-field damage depends on exposure duration and canopy transpirational cooling.{stage_note}",
            uncertainty,
        )
    if temp_c >= t_severe:
        return (
            "severe_heat_stress",
            f"Severe heat stress ({temp_c:.1f} °C ≥ {t_severe:.0f} °C). High risk of stomatal closure, photosynthetic impairment, and leaf scorch.{stage_note}",
            uncertainty,
        )
    if temp_c >= t_crit or stage_note:
        return (
            "mild_heat_stress",
            f"Heat stress detected ({temp_c:.1f} °C ≥ {t_crit:.0f} °C). Crop transpirational cooling strained.{stage_note}",
            uncertainty,
        )
    if temp_c < 0.0:
        return (
            "frost_risk",
            f"Frost hazard ({temp_c:.1f} °C ≤ 0.0 °C). Ice crystal formation risks rupturing plant cell walls.",
            uncertainty,
        )
    if temp_c < t_base:
        return (
            "cold_stress",
            f"Chilling stress ({temp_c:.1f} °C < base {t_base:.0f} °C). Vegetative metabolic activity and nutrient uptake arrested.",
            uncertainty,
        )
    if temp_c < t_opt_min:
        return (
            "optimal",
            f"Sub-optimal cool temperature ({temp_c:.1f} °C), but above base threshold ({t_base:.0f} °C). Growth is slow but uninjured.",
            uncertainty,
        )

    return (
        "optimal",
        f"Temperature ({temp_c:.1f} °C) is within optimal physiological range ({t_opt_min:.0f}–{t_opt_max:.0f} °C) for {crop_name}.",
        uncertainty,
    )


# ---------------------------------------------------------------------------
# Biotic pathogen cardinal modeling helpers
# ---------------------------------------------------------------------------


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


def _cardinal_thermal_suitability(
    temp: float | None,
    t_min: float,
    t_opt_low: float,
    t_opt_high: float,
    t_max: float,
) -> tuple[float, str]:
    """Compute continuous thermal suitability S(T) in [0.0, 1.0] and an agronomic explanation.

    Assesses environmental suitability for active spore germination and infection development:
    - If temp > t_max, S(T) = 0.0 (ambient thermal environment suppresses infection processes).
    - If temp < t_min, S(T) = 0.0 (temperatures below minimum threshold suppress infection).
    - If t_opt_low <= temp <= t_opt_high, S(T) = 1.0 (optimal thermal velocity).

    SCIENTIFIC NOTE: S(T) = 0.0 reflects environmental suppression of active infection;
    it does NOT claim biological mortality or death of fungal spores/inoculum in the field.
    """
    if temp is None:
        return 0.0, "Temperature data unavailable"

    if temp > t_max:
        return 0.0, f"{temp:.1f} °C exceeds maximum thermal threshold for infection ({t_max:.0f} °C); ambient conditions suppress active germination and disease progression"
    if temp < t_min:
        return 0.0, f"{temp:.1f} °C is below minimum infection threshold ({t_min:.0f} °C); ambient conditions suppress pathogen activity"
    if t_opt_low <= temp <= t_opt_high:
        return 1.0, f"{temp:.1f} °C is within the documented optimal infection range ({t_opt_low:.0f}–{t_opt_high:.0f} °C)"
    if temp < t_opt_low:
        s = (temp - t_min) / (t_opt_low - t_min)
        return max(0.05, min(0.95, s)), f"{temp:.1f} °C is sub-optimal ({t_min:.0f}–{t_opt_low:.0f} °C); pathogen development rate is restricted"
    else:  # temp > t_opt_high and temp <= t_max
        s = (t_max - temp) / (t_max - t_opt_high)
        return max(0.05, min(0.95, s)), f"{temp:.1f} °C is supra-optimal ({t_opt_high:.0f}–{t_max:.0f} °C); pathogen development rate is restricted"


def _suitability_to_risk(score_pct: float) -> RiskLevel:
    """Convert a continuous 0-100% suitability score to categorical risk level."""
    if score_pct < 20.0:
        return "low"
    if score_pct < 50.0:
        return "moderate"
    if score_pct < 75.0:
        return "high"
    return "very_high"


def _generate_disease_recommendation(
    disease_name: str,
    crop_name: str,
    risk_level: RiskLevel,
    suitability_pct: float,
    temp: float | None,
    rh: float | None,
    rain: int | None,
    temp_suppressed: bool,
    crop_heat_stress: str = "optimal",
) -> str:
    """Generate evidence-grounded agronomic recommendation belonging to one of 4 strict categories:

    1. No action required
    2. Continue monitoring
    3. Investigate possible stress
    4. Take a specific evidence-supported action

    SCIENTIFIC GOVERNANCE: Avoids automated commands to spray chemical pesticides or irrigate blindly.
    """
    if risk_level == "insufficient_data":
        return f"Insufficient environmental observations to assess {disease_name}. Connect local sensors or verify external weather data."

    # Category 1: No action required
    if risk_level == "low":
        if temp_suppressed and temp is not None:
            if crop_heat_stress in ("severe_heat_stress", "lethal_heat_shock", "mild_heat_stress"):
                # Category 3: Investigate possible stress
                return (
                    f"Investigate possible stress: Ambient temperature ({temp:.1f} °C) suppresses {disease_name} infection suitability (0%), "
                    f"but physiological crop heat stress is active ({crop_heat_stress.replace('_', ' ')}). Monitor canopy hydration and transpirational strain."
                )
            return (
                f"No action required: Ambient temperature ({temp:.1f} °C) is outside the permissive infection envelope for {disease_name}. "
                f"Environmental suitability is negligible (0%)."
            )
        if rh is not None and rh < 65:
            return (
                f"No action required: Relative humidity ({rh:.0f}%) is below sporulation thresholds for {disease_name}. "
                f"Environmental conditions currently do not favor infection."
            )
        return f"No action required: Current environmental suitability ({suitability_pct:.0f}%) is low for {disease_name}. Continue regular crop monitoring."

    # Category 2: Continue monitoring
    if risk_level == "moderate":
        evidence_parts = []
        if temp is not None:
            evidence_parts.append(f"temperature {temp:.1f} °C")
        if rh is not None:
            evidence_parts.append(f"RH {rh:.0f}%")
        evidence_str = ", ".join(evidence_parts) if evidence_parts else "environmental factors"
        return (
            f"Continue monitoring: Moderate suitability ({suitability_pct:.0f}%) based on {evidence_str}. "
            f"Inspect lower canopy and leaf sheaths during routine scouting for early symptom development."
        )

    # Category 4: Take a specific evidence-supported action
    if risk_level in ("high", "very_high"):
        drivers = []
        if temp is not None:
            drivers.append(f"favorable temperature ({temp:.1f} °C)")
        if rh is not None and rh >= 80:
            drivers.append(f"elevated humidity ({rh:.0f}%)")
        if rain == 1:
            drivers.append("leaf surface wetness")
        driver_str = "; ".join(drivers) if drivers else "environmental suitability"

        return (
            f"Take specific evidence-supported action: High environmental suitability ({suitability_pct:.0f}%) driven by {driver_str}. "
            f"Perform targeted field scouting for characteristic lesions; ensure furrow/field drainage to lower canopy humidity, "
            f"and avoid excessive nitrogen top-dressing. If disease presence is confirmed in-field, consult local extension advisories for certified management protocols."
        )

    return "Continue routine crop scouting and monitor microclimate conditions."


def _build_disease_out(
    disease: str,
    crop: CropId,
    suitability_pct: float,
    confidence: str,
    factors: list[RiskFactor],
    limitations: list[str],
    rec: str,
    assessed_at: datetime,
    is_missing_critical: bool = False,
) -> DiseaseRiskOut:
    if is_missing_critical:
        risk_level: RiskLevel = "insufficient_data"
        confidence = "insufficient_data"
    else:
        risk_level = _suitability_to_risk(suitability_pct)

    return DiseaseRiskOut(
        disease=disease,
        crop=crop,
        risk_level=risk_level,
        confidence=confidence,
        factors=factors,
        limitations=limitations,
        recommendation=rec,
        assessed_at=assessed_at.replace(tzinfo=None),
        suitability_score=round(suitability_pct, 1) if not is_missing_critical else None,
    )


# ---------------------------------------------------------------------------
# 16 Pathogen Evaluation Rules (4 Crops x 4 Diseases)
# ---------------------------------------------------------------------------

# === RICE DISEASES ===


def _assess_rice_blast(inputs: InputBundle, crop: CropId, crop_heat_stress: str = "optimal") -> DiseaseRiskOut:
    """Rice Blast (Magnaporthe oryzae) risk assessment [Ou1985, FAO-Rice]."""
    factors: list[RiskFactor] = []
    limitations: list[str] = []
    temp = inputs.best_temperature
    rh = inputs.humidity
    rain = inputs.rain_detected
    lux = inputs.illuminance_lux

    if temp is None:
        return _build_disease_out(
            "Rice Blast (Magnaporthe oryzae)", crop, 0.0, "insufficient_data",
            [], ["Temperature data unavailable"], "Insufficient environmental observations: temperature data unavailable for assessment.",
            inputs.assessment_time, is_missing_critical=True
        )

    t_src = "BMP280 (microclimate)" if inputs.air_temperature_c is not None else "open-meteo (regional)"
    s_temp, t_msg = _cardinal_thermal_suitability(temp, 15.0, 20.0, 28.0, 35.0)
    t_contrib = "unfavorable" if s_temp >= 0.8 else "favorable" if s_temp == 0.0 else "neutral"
    factors.append(_factor("Temperature", temp, "°C", t_contrib, t_msg, t_src))

    if rh is not None:
        if rh >= 90:
            s_moist = 0.95
            factors.append(_factor("Relative Humidity", rh, "%", "unfavorable", f"RH {rh:.0f}% ≥ 90% threshold for blast infection [Ou1985]", "open-meteo"))
        elif rh >= 80:
            s_moist = 0.70
            factors.append(_factor("Relative Humidity", rh, "%", "unfavorable", f"RH {rh:.0f}% is elevated; supports blast conidia germination", "open-meteo"))
        else:
            s_moist = 0.20
            factors.append(_factor("Relative Humidity", rh, "%", "favorable", f"RH {rh:.0f}% is below infection threshold", "open-meteo"))
    else:
        s_moist = 0.40
        limitations.append("Relative humidity unavailable; external weather needed.")

    if rain is not None:
        if rain == 1:
            s_moist = min(1.0, s_moist + 0.25)
            factors.append(_factor("Surface Wetness Detected", "Yes", None, "unfavorable", "Free surface wetness on leaf plate promotes appressorium formation", "HW-103 surface wetness detector"))
        else:
            factors.append(_factor("Surface Wetness Detected", "No", None, "neutral", "No surface wetness on sensor plate", "HW-103 surface wetness detector"))

    s_light = 1.0
    if lux is not None:
        if lux > 30000:
            s_light = 0.75
            factors.append(_factor("Solar Radiation / Light", lux, "lux", "favorable", f"High light ({lux:.0f} lux) provides UV inhibition of blast conidia [CABI-ML]", "BH1750"))
        elif lux < 5000:
            s_light = 1.0
            factors.append(_factor("Solar Radiation / Light", lux, "lux", "unfavorable", f"Low light ({lux:.0f} lux) maintains leaf wetness and spore viability", "BH1750"))
        else:
            factors.append(_factor("Solar Radiation / Light", lux, "lux", "neutral", f"Moderate light ({lux:.0f} lux)", "BH1750"))

    suitability = s_temp * s_moist * s_light * 100.0
    confidence = "low" if rh is None else "high"
    risk_level = _suitability_to_risk(suitability)
    rec = _generate_disease_recommendation(
        "Rice Blast", "Rice", risk_level, suitability, temp, rh, rain,
        temp_suppressed=(s_temp == 0.0), crop_heat_stress=crop_heat_stress
    )
    return _build_disease_out("Rice Blast (Magnaporthe oryzae)", crop, suitability, confidence, factors, limitations, rec, inputs.assessment_time)


def _assess_rice_brown_spot(inputs: InputBundle, crop: CropId, crop_heat_stress: str = "optimal") -> DiseaseRiskOut:
    """Rice Brown Spot (Bipolaris oryzae) risk assessment [Ou1985, IRRI]."""
    factors: list[RiskFactor] = []
    limitations: list[str] = []
    temp = inputs.best_temperature
    rh = inputs.humidity
    sm = inputs.soil_moisture_pct

    if temp is None:
        return _build_disease_out(
            "Brown Spot (Bipolaris oryzae)", crop, 0.0, "insufficient_data",
            [], ["Temperature data unavailable"], "Insufficient environmental observations: temperature data unavailable for assessment.",
            inputs.assessment_time, is_missing_critical=True
        )

    t_src = "BMP280 (microclimate)" if inputs.air_temperature_c is not None else "open-meteo (regional)"
    s_temp, t_msg = _cardinal_thermal_suitability(temp, 16.0, 25.0, 30.0, 36.0)
    t_contrib = "unfavorable" if s_temp >= 0.8 else "favorable" if s_temp == 0.0 else "neutral"
    factors.append(_factor("Temperature", temp, "°C", t_contrib, t_msg, t_src))

    if rh is not None:
        if rh >= 80:
            s_moist = 0.85
            factors.append(_factor("Relative Humidity", rh, "%", "unfavorable", f"RH {rh:.0f}% ≥ 80% promotes Brown Spot sporulation [Ou1985]", "open-meteo"))
        else:
            s_moist = 0.30
            factors.append(_factor("Relative Humidity", rh, "%", "favorable", f"RH {rh:.0f}% below sporulation threshold", "open-meteo"))
    else:
        s_moist = 0.40
        limitations.append("Humidity unavailable.")

    s_stress = 1.0
    if sm is not None:
        if sm < 35:
            s_stress = 1.3
            factors.append(_factor("Soil Moisture", sm, "%", "unfavorable", f"Soil moisture deficit ({sm:.0f}%) stresses rice, increasing brown spot susceptibility [IRRI]", "capacitive sensor"))
        else:
            factors.append(_factor("Soil Moisture", sm, "%", "neutral", f"Soil moisture ({sm:.0f}%) is adequate; stress-induced susceptibility low", "capacitive sensor"))

    suitability = min(100.0, s_temp * s_moist * s_stress * 100.0)
    confidence = "low" if rh is None else "medium"
    risk_level = _suitability_to_risk(suitability)
    rec = _generate_disease_recommendation(
        "Brown Spot", "Rice", risk_level, suitability, temp, rh, None,
        temp_suppressed=(s_temp == 0.0), crop_heat_stress=crop_heat_stress
    )
    return _build_disease_out("Brown Spot (Bipolaris oryzae)", crop, suitability, confidence, factors, limitations, rec, inputs.assessment_time)


def _assess_rice_sheath_blight(inputs: InputBundle, crop: CropId, crop_heat_stress: str = "optimal") -> DiseaseRiskOut:
    """Rice Sheath Blight (Rhizoctonia solani) risk assessment [IRRI, Ou1985]."""
    factors: list[RiskFactor] = []
    limitations: list[str] = []
    temp = inputs.best_temperature
    rh = inputs.humidity
    rain = inputs.rain_detected

    if temp is None:
        return _build_disease_out(
            "Sheath Blight (Rhizoctonia solani)", crop, 0.0, "insufficient_data",
            [], ["Temperature data unavailable"], "Insufficient environmental observations: temperature data unavailable for assessment.",
            inputs.assessment_time, is_missing_critical=True
        )

    t_src = "BMP280 (microclimate)" if inputs.air_temperature_c is not None else "open-meteo (regional)"
    s_temp, t_msg = _cardinal_thermal_suitability(temp, 20.0, 28.0, 32.0, 38.0)
    t_contrib = "unfavorable" if s_temp >= 0.8 else "favorable" if s_temp == 0.0 else "neutral"
    factors.append(_factor("Temperature", temp, "°C", t_contrib, t_msg, t_src))

    if rh is not None:
        if rh >= 85:
            s_moist = 0.90
            factors.append(_factor("Relative Humidity", rh, "%", "unfavorable", f"RH {rh:.0f}% ≥ 85% provides high canopy humidity for mycelial run [IRRI]", "open-meteo"))
        else:
            s_moist = 0.25
            factors.append(_factor("Relative Humidity", rh, "%", "favorable", f"RH {rh:.0f}% is sub-optimal for sclerotial germination", "open-meteo"))
    else:
        s_moist = 0.35
        limitations.append("Humidity unavailable.")

    if rain == 1:
        s_moist = min(1.0, s_moist + 0.15)
        factors.append(_factor("Surface Wetness Detected", "Yes", None, "unfavorable", "Canopy wetness allows sclerotia to float and attach to sheaths", "HW-103"))

    suitability = s_temp * s_moist * 100.0
    confidence = "low" if rh is None else "medium"
    risk_level = _suitability_to_risk(suitability)
    rec = _generate_disease_recommendation(
        "Sheath Blight", "Rice", risk_level, suitability, temp, rh, rain,
        temp_suppressed=(s_temp == 0.0), crop_heat_stress=crop_heat_stress
    )
    return _build_disease_out("Sheath Blight (Rhizoctonia solani)", crop, suitability, confidence, factors, limitations, rec, inputs.assessment_time)


def _assess_rice_bacterial_blight(inputs: InputBundle, crop: CropId, crop_heat_stress: str = "optimal") -> DiseaseRiskOut:
    """Rice Bacterial Leaf Blight (Xanthomonas oryzae) risk assessment [Ou1985, CABI]."""
    factors: list[RiskFactor] = []
    limitations: list[str] = []
    temp = inputs.best_temperature
    rh = inputs.humidity
    rain = inputs.rain_detected
    wind = inputs.ext_wind_speed_10m

    if temp is None:
        return _build_disease_out(
            "Bacterial Leaf Blight (Xanthomonas oryzae)", crop, 0.0, "insufficient_data",
            [], ["Temperature data unavailable"], "Insufficient environmental observations: temperature data unavailable for assessment.",
            inputs.assessment_time, is_missing_critical=True
        )

    t_src = "BMP280 (microclimate)" if inputs.air_temperature_c is not None else "open-meteo (regional)"
    s_temp, t_msg = _cardinal_thermal_suitability(temp, 20.0, 25.0, 34.0, 40.0)
    t_contrib = "unfavorable" if s_temp >= 0.8 else "favorable" if s_temp == 0.0 else "neutral"
    factors.append(_factor("Temperature", temp, "°C", t_contrib, t_msg, t_src))

    s_moist = 0.30
    if rain == 1:
        s_moist = 0.90
        factors.append(_factor("Rain / Surface Water", "Detected", None, "unfavorable", "Splashing raindrops disperse bacterial ooze from infected leaves [Ou1985]", "HW-103"))
    elif rh is not None and rh >= 85:
        s_moist = 0.70
        factors.append(_factor("Relative Humidity", rh, "%", "unfavorable", f"RH {rh:.0f}% promotes bacterial exudation and leaf guttation droplets", "open-meteo"))
    elif rh is not None:
        factors.append(_factor("Relative Humidity", rh, "%", "favorable", f"RH {rh:.0f}% restricts bacterial multiplication", "open-meteo"))

    s_wind = 1.0
    if wind is not None and wind >= 15.0:
        s_wind = 1.2
        factors.append(_factor("Wind Speed", wind, "km/h", "unfavorable", f"Gusts ({wind:.1f} km/h) cause mechanical leaf abrasion, facilitating bacterial penetration", "open-meteo"))

    suitability = min(100.0, s_temp * s_moist * s_wind * 100.0)
    confidence = "low" if rh is None else "medium"
    risk_level = _suitability_to_risk(suitability)
    rec = _generate_disease_recommendation(
        "Bacterial Leaf Blight", "Rice", risk_level, suitability, temp, rh, rain,
        temp_suppressed=(s_temp == 0.0), crop_heat_stress=crop_heat_stress
    )
    return _build_disease_out("Bacterial Leaf Blight (Xanthomonas oryzae)", crop, suitability, confidence, factors, limitations, rec, inputs.assessment_time)


# === WHEAT DISEASES ===


def _assess_wheat_yellow_rust(inputs: InputBundle, crop: CropId, crop_heat_stress: str = "optimal") -> DiseaseRiskOut:
    """Wheat Yellow Rust / Stripe Rust (Puccinia striiformis) risk [CIMMYT2020, Chen2005]."""
    factors: list[RiskFactor] = []
    limitations: list[str] = []
    temp = inputs.best_temperature
    rh = inputs.humidity
    rain = inputs.rain_detected

    if temp is None:
        return _build_disease_out(
            "Yellow Rust / Stripe Rust (Puccinia striiformis)", crop, 0.0, "insufficient_data",
            [], ["Temperature data unavailable"], "Insufficient environmental observations: temperature data unavailable for assessment.",
            inputs.assessment_time, is_missing_critical=True
        )

    t_src = "BMP280 (microclimate)" if inputs.air_temperature_c is not None else "open-meteo (regional)"
    s_temp, t_msg = _cardinal_thermal_suitability(temp, 2.0, 7.0, 15.0, 23.0)
    t_contrib = "unfavorable" if s_temp >= 0.8 else "favorable" if s_temp == 0.0 else "neutral"
    factors.append(_factor("Temperature", temp, "°C", t_contrib, t_msg, t_src))

    if rh is not None:
        if rh >= 75:
            s_moist = 0.90
            factors.append(_factor("Relative Humidity", rh, "%", "unfavorable", f"RH {rh:.0f}% ≥ 75% essential for stripe rust urediniospore germination [CIMMYT2020]", "open-meteo"))
        else:
            s_moist = 0.20
            factors.append(_factor("Relative Humidity", rh, "%", "favorable", f"RH {rh:.0f}% below infection threshold", "open-meteo"))
    else:
        s_moist = 0.35
        limitations.append("Humidity unavailable.")

    if rain == 1:
        s_moist = min(1.0, s_moist + 0.15)
        factors.append(_factor("Surface Moisture", "Present", None, "unfavorable", "Free leaf moisture enables rapid germ-tube penetration", "HW-103"))

    suitability = s_temp * s_moist * 100.0
    confidence = "low" if rh is None else "high"
    risk_level = _suitability_to_risk(suitability)
    rec = _generate_disease_recommendation(
        "Stripe Rust", "Wheat", risk_level, suitability, temp, rh, rain,
        temp_suppressed=(s_temp == 0.0), crop_heat_stress=crop_heat_stress
    )
    return _build_disease_out("Yellow Rust / Stripe Rust (Puccinia striiformis)", crop, suitability, confidence, factors, limitations, rec, inputs.assessment_time)


def _assess_wheat_leaf_rust(inputs: InputBundle, crop: CropId, crop_heat_stress: str = "optimal") -> DiseaseRiskOut:
    """Wheat Leaf Rust / Brown Rust (Puccinia triticina) risk [CIMMYT2020, Bolton2008]."""
    factors: list[RiskFactor] = []
    limitations: list[str] = []
    temp = inputs.best_temperature
    rh = inputs.humidity
    rain = inputs.rain_detected

    if temp is None:
        return _build_disease_out(
            "Brown Rust / Leaf Rust (Puccinia triticina)", crop, 0.0, "insufficient_data",
            [], ["Temperature data unavailable"], "Insufficient environmental observations: temperature data unavailable for assessment.",
            inputs.assessment_time, is_missing_critical=True
        )

    t_src = "BMP280 (microclimate)" if inputs.air_temperature_c is not None else "open-meteo (regional)"
    s_temp, t_msg = _cardinal_thermal_suitability(temp, 10.0, 18.0, 25.0, 32.0)
    t_contrib = "unfavorable" if s_temp >= 0.8 else "favorable" if s_temp == 0.0 else "neutral"
    factors.append(_factor("Temperature", temp, "°C", t_contrib, t_msg, t_src))

    if rh is not None:
        if rh >= 80:
            s_moist = 0.85
            factors.append(_factor("Relative Humidity", rh, "%", "unfavorable", f"RH {rh:.0f}% ≥ 80% enables leaf rust urediniospore sporulation", "open-meteo"))
        else:
            s_moist = 0.25
            factors.append(_factor("Relative Humidity", rh, "%", "favorable", f"RH {rh:.0f}% below infection threshold", "open-meteo"))
    else:
        s_moist = 0.35
        limitations.append("Humidity unavailable.")

    if rain == 1:
        s_moist = min(1.0, s_moist + 0.15)
        factors.append(_factor("Surface Wetness Detected", "Yes", None, "unfavorable", "Free moisture on leaves facilitates appressorium formation", "HW-103"))

    suitability = s_temp * s_moist * 100.0
    confidence = "low" if rh is None else "medium"
    risk_level = _suitability_to_risk(suitability)
    rec = _generate_disease_recommendation(
        "Leaf Rust", "Wheat", risk_level, suitability, temp, rh, rain,
        temp_suppressed=(s_temp == 0.0), crop_heat_stress=crop_heat_stress
    )
    return _build_disease_out("Brown Rust / Leaf Rust (Puccinia triticina)", crop, suitability, confidence, factors, limitations, rec, inputs.assessment_time)


def _assess_wheat_powdery_mildew(inputs: InputBundle, crop: CropId, crop_heat_stress: str = "optimal") -> DiseaseRiskOut:
    """Wheat Powdery Mildew (Blumeria graminis) risk [CIMMYT2020]."""
    factors: list[RiskFactor] = []
    limitations: list[str] = []
    temp = inputs.best_temperature
    rh = inputs.humidity
    rain = inputs.rain_detected
    lux = inputs.illuminance_lux

    if temp is None:
        return _build_disease_out(
            "Powdery Mildew (Blumeria graminis)", crop, 0.0, "insufficient_data",
            [], ["Temperature data unavailable"], "Insufficient environmental observations: temperature data unavailable for assessment.",
            inputs.assessment_time, is_missing_critical=True
        )

    t_src = "BMP280 (microclimate)" if inputs.air_temperature_c is not None else "open-meteo (regional)"
    s_temp, t_msg = _cardinal_thermal_suitability(temp, 5.0, 15.0, 22.0, 28.0)
    t_contrib = "unfavorable" if s_temp >= 0.8 else "favorable" if s_temp == 0.0 else "neutral"
    factors.append(_factor("Temperature", temp, "°C", t_contrib, t_msg, t_src))

    if rh is not None:
        if 70 <= rh <= 95:
            s_moist = 0.90
            factors.append(_factor("Relative Humidity", rh, "%", "unfavorable", f"RH {rh:.0f}% in optimal range (70–95%) for powdery mildew conidia [CIMMYT2020]", "open-meteo"))
        else:
            s_moist = 0.30
            factors.append(_factor("Relative Humidity", rh, "%", "favorable", f"RH {rh:.0f}% outside peak mildew sporulation range", "open-meteo"))
    else:
        s_moist = 0.40
        limitations.append("Humidity unavailable.")

    # Free liquid water washes conidia off and reduces infection
    if rain == 1:
        s_moist *= 0.6
        factors.append(_factor("Surface Liquid Rain", "Present", None, "favorable", "Free water droplets disrupt dry mildew conidia germination", "HW-103"))

    s_light = 1.0
    if lux is not None and lux < 8000:
        s_light = 1.15
        factors.append(_factor("Canopy Shading", lux, "lux", "unfavorable", "Dense canopy shade promotes powdery mildew survival", "BH1750"))

    suitability = min(100.0, s_temp * s_moist * s_light * 100.0)
    confidence = "low" if rh is None else "medium"
    risk_level = _suitability_to_risk(suitability)
    rec = _generate_disease_recommendation(
        "Powdery Mildew", "Wheat", risk_level, suitability, temp, rh, rain,
        temp_suppressed=(s_temp == 0.0), crop_heat_stress=crop_heat_stress
    )
    return _build_disease_out("Powdery Mildew (Blumeria graminis)", crop, suitability, confidence, factors, limitations, rec, inputs.assessment_time)


def _assess_wheat_karnal_bunt(inputs: InputBundle, crop: CropId, crop_heat_stress: str = "optimal") -> DiseaseRiskOut:
    """Wheat Karnal Bunt (Tilletia indica) risk [CIMMYT2020, Nagarajan97]."""
    factors: list[RiskFactor] = []
    limitations: list[str] = []
    temp = inputs.best_temperature
    rh = inputs.humidity
    rain = inputs.rain_detected

    if temp is None:
        return _build_disease_out(
            "Karnal Bunt (Tilletia indica)", crop, 0.0, "insufficient_data",
            [], ["Temperature data unavailable"], "Insufficient environmental observations: temperature data unavailable for assessment.",
            inputs.assessment_time, is_missing_critical=True
        )

    t_src = "BMP280 (microclimate)" if inputs.air_temperature_c is not None else "open-meteo (regional)"
    s_temp, t_msg = _cardinal_thermal_suitability(temp, 8.0, 15.0, 22.0, 26.0)
    t_contrib = "unfavorable" if s_temp >= 0.8 else "favorable" if s_temp == 0.0 else "neutral"
    factors.append(_factor("Temperature", temp, "°C", t_contrib, t_msg, t_src))

    if rh is not None:
        if rh >= 80:
            s_moist = 0.85
            factors.append(_factor("Relative Humidity", rh, "%", "unfavorable", f"RH {rh:.0f}% ≥ 80% during heading/anthesis promotes teliospore germination", "open-meteo"))
        else:
            s_moist = 0.20
            factors.append(_factor("Relative Humidity", rh, "%", "favorable", f"RH {rh:.0f}% is dry; teliospore germination inhibited", "open-meteo"))
    else:
        s_moist = 0.35
        limitations.append("Humidity unavailable.")

    if rain == 1:
        s_moist = min(1.0, s_moist + 0.20)
        factors.append(_factor("Rainfall at Heading", "Yes", None, "unfavorable", "Light showers at heading allow allantoid secondary sporidia to reach wheat florets", "HW-103"))

    suitability = s_temp * s_moist * 100.0
    confidence = "low" if rh is None else "medium"
    risk_level = _suitability_to_risk(suitability)
    rec = _generate_disease_recommendation(
        "Karnal Bunt", "Wheat", risk_level, suitability, temp, rh, rain,
        temp_suppressed=(s_temp == 0.0), crop_heat_stress=crop_heat_stress
    )
    return _build_disease_out("Karnal Bunt (Tilletia indica)", crop, suitability, confidence, factors, limitations, rec, inputs.assessment_time)


# === MAIZE DISEASES ===


def _assess_maize_northern_blight(inputs: InputBundle, crop: CropId, crop_heat_stress: str = "optimal") -> DiseaseRiskOut:
    """Northern Corn Leaf Blight (Exserohilum turcicum) risk [CABI-ML, CIMMYT]."""
    factors: list[RiskFactor] = []
    limitations: list[str] = []
    temp = inputs.best_temperature
    rh = inputs.humidity
    cloud = inputs.ext_cloud_cover

    if temp is None:
        return _build_disease_out(
            "Northern Corn Leaf Blight (Exserohilum turcicum)", crop, 0.0, "insufficient_data",
            [], ["Temperature data unavailable"], "Insufficient environmental observations: temperature data unavailable for assessment.",
            inputs.assessment_time, is_missing_critical=True
        )

    t_src = "BMP280 (microclimate)" if inputs.air_temperature_c is not None else "open-meteo (regional)"
    s_temp, t_msg = _cardinal_thermal_suitability(temp, 15.0, 18.0, 27.0, 34.0)
    t_contrib = "unfavorable" if s_temp >= 0.8 else "favorable" if s_temp == 0.0 else "neutral"
    factors.append(_factor("Temperature", temp, "°C", t_contrib, t_msg, t_src))

    if rh is not None:
        if rh >= 90:
            s_moist = 0.95
            factors.append(_factor("Relative Humidity", rh, "%", "unfavorable", f"RH {rh:.0f}% ≥ 90% promotes NCLB spore germination [CABI-ML]", "open-meteo"))
        elif rh >= 75:
            s_moist = 0.65
            factors.append(_factor("Relative Humidity", rh, "%", "unfavorable", f"RH {rh:.0f}% is elevated; supports lesion development", "open-meteo"))
        else:
            s_moist = 0.20
            factors.append(_factor("Relative Humidity", rh, "%", "favorable", f"RH {rh:.0f}% below threshold", "open-meteo"))
    else:
        s_moist = 0.35
        limitations.append("Humidity unavailable.")

    s_cloud = 1.0
    if cloud is not None and cloud >= 70:
        s_cloud = 1.15
        factors.append(_factor("Cloud Cover", cloud, "%", "unfavorable", f"Overcast skies ({cloud:.0f}%) reduce UV radiation and extend leaf dew duration", "open-meteo"))

    suitability = min(100.0, s_temp * s_moist * s_cloud * 100.0)
    confidence = "low" if rh is None else "medium"
    risk_level = _suitability_to_risk(suitability)
    rec = _generate_disease_recommendation(
        "Northern Corn Leaf Blight", "Maize", risk_level, suitability, temp, rh, None,
        temp_suppressed=(s_temp == 0.0), crop_heat_stress=crop_heat_stress
    )
    return _build_disease_out("Northern Corn Leaf Blight (Exserohilum turcicum)", crop, suitability, confidence, factors, limitations, rec, inputs.assessment_time)


def _assess_maize_common_rust(inputs: InputBundle, crop: CropId, crop_heat_stress: str = "optimal") -> DiseaseRiskOut:
    """Maize Common Rust (Puccinia sorghi) risk [CABI-ML]."""
    factors: list[RiskFactor] = []
    limitations: list[str] = []
    temp = inputs.best_temperature
    rh = inputs.humidity
    rain = inputs.rain_detected

    if temp is None:
        return _build_disease_out(
            "Common Rust (Puccinia sorghi)", crop, 0.0, "insufficient_data",
            [], ["Temperature data unavailable"], "Insufficient environmental observations: temperature data unavailable for assessment.",
            inputs.assessment_time, is_missing_critical=True
        )

    t_src = "BMP280 (microclimate)" if inputs.air_temperature_c is not None else "open-meteo (regional)"
    s_temp, t_msg = _cardinal_thermal_suitability(temp, 12.0, 16.0, 24.0, 30.0)
    t_contrib = "unfavorable" if s_temp >= 0.8 else "favorable" if s_temp == 0.0 else "neutral"
    factors.append(_factor("Temperature", temp, "°C", t_contrib, t_msg, t_src))

    if rh is not None:
        if rh >= 85:
            s_moist = 0.85
            factors.append(_factor("Relative Humidity", rh, "%", "unfavorable", f"RH {rh:.0f}% ≥ 85% with high dew encourages urediniospore germination", "open-meteo"))
        else:
            s_moist = 0.25
            factors.append(_factor("Relative Humidity", rh, "%", "favorable", f"RH {rh:.0f}% is dry; rust sporulation limited", "open-meteo"))
    else:
        s_moist = 0.35
        limitations.append("Humidity unavailable.")

    if rain == 1:
        s_moist = min(1.0, s_moist + 0.15)
        factors.append(_factor("Leaf Wetness", "Present", None, "unfavorable", "Extended dew and moisture on leaf surfaces accelerate pustule eruption", "HW-103"))

    suitability = s_temp * s_moist * 100.0
    confidence = "low" if rh is None else "medium"
    risk_level = _suitability_to_risk(suitability)
    rec = _generate_disease_recommendation(
        "Common Rust", "Maize", risk_level, suitability, temp, rh, rain,
        temp_suppressed=(s_temp == 0.0), crop_heat_stress=crop_heat_stress
    )
    return _build_disease_out("Common Rust (Puccinia sorghi)", crop, suitability, confidence, factors, limitations, rec, inputs.assessment_time)


def _assess_maize_downy_mildew(inputs: InputBundle, crop: CropId, crop_heat_stress: str = "optimal") -> DiseaseRiskOut:
    """Maize Downy Mildew (Peronosclerospora spp.) risk [CABI-ML]."""
    factors: list[RiskFactor] = []
    limitations: list[str] = []
    temp = inputs.best_temperature
    rh = inputs.humidity
    rain = inputs.rain_detected

    if temp is None:
        return _build_disease_out(
            "Downy Mildew (Peronosclerospora spp.)", crop, 0.0, "insufficient_data",
            [], ["Temperature data unavailable"], "Insufficient environmental observations: temperature data unavailable for assessment.",
            inputs.assessment_time, is_missing_critical=True
        )

    t_src = "BMP280 (microclimate)" if inputs.air_temperature_c is not None else "open-meteo (regional)"
    s_temp, t_msg = _cardinal_thermal_suitability(temp, 14.0, 20.0, 26.0, 32.0)
    t_contrib = "unfavorable" if s_temp >= 0.8 else "favorable" if s_temp == 0.0 else "neutral"
    factors.append(_factor("Temperature", temp, "°C", t_contrib, t_msg, t_src))

    if rh is not None:
        if rh >= 90:
            s_moist = 0.95
            factors.append(_factor("Relative Humidity", rh, "%", "unfavorable", f"RH {rh:.0f}% ≥ 90% is critical for nocturnal conidial production", "open-meteo"))
        else:
            s_moist = 0.20
            factors.append(_factor("Relative Humidity", rh, "%", "favorable", f"RH {rh:.0f}% insufficient for downy mildew sporulation", "open-meteo"))
    else:
        s_moist = 0.35
        limitations.append("Humidity unavailable.")

    if rain == 1:
        s_moist = min(1.0, s_moist + 0.15)
        factors.append(_factor("Whorl Wetness", "Present", None, "unfavorable", "Free water in maize whorl allows conidia to enter young growing point", "HW-103"))

    suitability = s_temp * s_moist * 100.0
    confidence = "low" if rh is None else "medium"
    risk_level = _suitability_to_risk(suitability)
    rec = _generate_disease_recommendation(
        "Downy Mildew", "Maize", risk_level, suitability, temp, rh, rain,
        temp_suppressed=(s_temp == 0.0), crop_heat_stress=crop_heat_stress
    )
    return _build_disease_out("Downy Mildew (Peronosclerospora spp.)", crop, suitability, confidence, factors, limitations, rec, inputs.assessment_time)


def _assess_maize_gray_leaf_spot(inputs: InputBundle, crop: CropId, crop_heat_stress: str = "optimal") -> DiseaseRiskOut:
    """Maize Gray Leaf Spot (Cercospora zeae-maydis) risk [CABI-ML]."""
    factors: list[RiskFactor] = []
    limitations: list[str] = []
    temp = inputs.best_temperature
    rh = inputs.humidity

    if temp is None:
        return _build_disease_out(
            "Gray Leaf Spot (Cercospora zeae-maydis)", crop, 0.0, "insufficient_data",
            [], ["Temperature data unavailable"], "Insufficient environmental observations: temperature data unavailable for assessment.",
            inputs.assessment_time, is_missing_critical=True
        )

    t_src = "BMP280 (microclimate)" if inputs.air_temperature_c is not None else "open-meteo (regional)"
    s_temp, t_msg = _cardinal_thermal_suitability(temp, 18.0, 25.0, 30.0, 35.0)
    t_contrib = "unfavorable" if s_temp >= 0.8 else "favorable" if s_temp == 0.0 else "neutral"
    factors.append(_factor("Temperature", temp, "°C", t_contrib, t_msg, t_src))

    if rh is not None:
        if rh >= 85:
            s_moist = 0.90
            factors.append(_factor("Relative Humidity", rh, "%", "unfavorable", f"RH {rh:.0f}% ≥ 85% provides sustained moisture needed for GLS infection", "open-meteo"))
        else:
            s_moist = 0.25
            factors.append(_factor("Relative Humidity", rh, "%", "favorable", f"RH {rh:.0f}% is sub-optimal for Cercospora conidia", "open-meteo"))
    else:
        s_moist = 0.35
        limitations.append("Humidity unavailable.")

    suitability = s_temp * s_moist * 100.0
    confidence = "low" if rh is None else "medium"
    risk_level = _suitability_to_risk(suitability)
    rec = _generate_disease_recommendation(
        "Gray Leaf Spot", "Maize", risk_level, suitability, temp, rh, None,
        temp_suppressed=(s_temp == 0.0), crop_heat_stress=crop_heat_stress
    )
    return _build_disease_out("Gray Leaf Spot (Cercospora zeae-maydis)", crop, suitability, confidence, factors, limitations, rec, inputs.assessment_time)


# === SUGARCANE DISEASES ===


def _assess_sugarcane_red_rot(inputs: InputBundle, crop: CropId, crop_heat_stress: str = "optimal") -> DiseaseRiskOut:
    """Sugarcane Red Rot (Colletotrichum falcatum) risk [Jiang2020, Viswan2010]."""
    factors: list[RiskFactor] = []
    limitations: list[str] = []
    temp = inputs.best_temperature
    rh = inputs.humidity
    sm = inputs.soil_moisture_pct
    rain = inputs.rain_detected

    if temp is None:
        return _build_disease_out(
            "Red Rot (Colletotrichum falcatum)", crop, 0.0, "insufficient_data",
            [], ["Temperature data unavailable"], "Insufficient environmental observations: temperature data unavailable for assessment.",
            inputs.assessment_time, is_missing_critical=True
        )

    t_src = "BMP280 (microclimate)" if inputs.air_temperature_c is not None else "open-meteo (regional)"
    s_temp, t_msg = _cardinal_thermal_suitability(temp, 18.0, 26.0, 32.0, 38.0)
    t_contrib = "unfavorable" if s_temp >= 0.8 else "favorable" if s_temp == 0.0 else "neutral"
    factors.append(_factor("Temperature", temp, "°C", t_contrib, t_msg, t_src))

    if rh is not None:
        if rh >= 80:
            s_moist = 0.85
            factors.append(_factor("Relative Humidity", rh, "%", "unfavorable", f"RH {rh:.0f}% ≥ 80% promotes conidial sporulation in leaf midribs [Jiang2020]", "open-meteo"))
        else:
            s_moist = 0.30
            factors.append(_factor("Relative Humidity", rh, "%", "favorable", f"RH {rh:.0f}% below threshold", "open-meteo"))
    else:
        s_moist = 0.40
        limitations.append("Humidity unavailable.")

    s_sm = 1.0
    if sm is not None:
        if sm > 85:
            s_sm = 1.25
            factors.append(_factor("Soil Moisture", sm, "%", "unfavorable", f"{sm:.0f}% — waterlogged soil dramatically accelerates red rot infection in setts and roots [Jiang2020]", "capacitive sensor"))
        else:
            factors.append(_factor("Soil Moisture", sm, "%", "neutral", f"{sm:.0f}% soil moisture — field is not severely waterlogged", "capacitive sensor"))

    if rain == 1:
        s_moist = min(1.0, s_moist + 0.15)
        factors.append(_factor("Surface Wetness Detected", "Yes", None, "unfavorable", "Standing surface water spreads conidia from infected stalks to healthy stools", "HW-103"))

    suitability = min(100.0, s_temp * s_moist * s_sm * 100.0)
    confidence = "low" if rh is None else "medium"
    risk_level = _suitability_to_risk(suitability)
    rec = _generate_disease_recommendation(
        "Red Rot", "Sugarcane", risk_level, suitability, temp, rh, rain,
        temp_suppressed=(s_temp == 0.0), crop_heat_stress=crop_heat_stress
    )
    return _build_disease_out("Red Rot (Colletotrichum falcatum)", crop, suitability, confidence, factors, limitations, rec, inputs.assessment_time)


def _assess_sugarcane_smut(inputs: InputBundle, crop: CropId, crop_heat_stress: str = "optimal") -> DiseaseRiskOut:
    """Sugarcane Smut (Sporisorium scitamineum) risk [Jiang2020]."""
    factors: list[RiskFactor] = []
    limitations: list[str] = []
    temp = inputs.best_temperature
    rh = inputs.humidity
    wind = inputs.ext_wind_speed_10m

    if temp is None:
        return _build_disease_out(
            "Sugarcane Smut (Sporisorium scitamineum)", crop, 0.0, "insufficient_data",
            [], ["Temperature data unavailable"], "Insufficient environmental observations: temperature data unavailable for assessment.",
            inputs.assessment_time, is_missing_critical=True
        )

    t_src = "BMP280 (microclimate)" if inputs.air_temperature_c is not None else "open-meteo (regional)"
    s_temp, t_msg = _cardinal_thermal_suitability(temp, 16.0, 25.0, 30.0, 36.0)
    t_contrib = "unfavorable" if s_temp >= 0.8 else "favorable" if s_temp == 0.0 else "neutral"
    factors.append(_factor("Temperature", temp, "°C", t_contrib, t_msg, t_src))

    if rh is not None:
        if rh >= 65:
            s_moist = 0.75
            factors.append(_factor("Relative Humidity", rh, "%", "unfavorable", f"RH {rh:.0f}% ≥ 65% facilitates teliospore germination and promycelium formation", "open-meteo"))
        else:
            s_moist = 0.30
            factors.append(_factor("Relative Humidity", rh, "%", "favorable", f"RH {rh:.0f}% is dry; smut spore germination reduced", "open-meteo"))
    else:
        s_moist = 0.35
        limitations.append("Humidity unavailable.")

    s_wind = 1.0
    if wind is not None and wind >= 12.0:
        s_wind = 1.2
        factors.append(_factor("Wind Speed", wind, "km/h", "unfavorable", f"Wind ({wind:.1f} km/h) aids aerial dispersal of black whip teliospores across fields", "open-meteo"))

    suitability = min(100.0, s_temp * s_moist * s_wind * 100.0)
    confidence = "low" if rh is None else "medium"
    risk_level = _suitability_to_risk(suitability)
    rec = _generate_disease_recommendation(
        "Sugarcane Smut", "Sugarcane", risk_level, suitability, temp, rh, None,
        temp_suppressed=(s_temp == 0.0), crop_heat_stress=crop_heat_stress
    )
    return _build_disease_out("Sugarcane Smut (Sporisorium scitamineum)", crop, suitability, confidence, factors, limitations, rec, inputs.assessment_time)


def _assess_sugarcane_rust(inputs: InputBundle, crop: CropId, crop_heat_stress: str = "optimal") -> DiseaseRiskOut:
    """Sugarcane Rust (Puccinia melanocephala) risk [Jiang2020]."""
    factors: list[RiskFactor] = []
    limitations: list[str] = []
    temp = inputs.best_temperature
    rh = inputs.humidity
    rain = inputs.rain_detected

    if temp is None:
        return _build_disease_out(
            "Sugarcane Rust (Puccinia melanocephala)", crop, 0.0, "insufficient_data",
            [], ["Temperature data unavailable"], "Insufficient environmental observations: temperature data unavailable for assessment.",
            inputs.assessment_time, is_missing_critical=True
        )

    t_src = "BMP280 (microclimate)" if inputs.air_temperature_c is not None else "open-meteo (regional)"
    s_temp, t_msg = _cardinal_thermal_suitability(temp, 15.0, 20.0, 26.0, 32.0)
    t_contrib = "unfavorable" if s_temp >= 0.8 else "favorable" if s_temp == 0.0 else "neutral"
    factors.append(_factor("Temperature", temp, "°C", t_contrib, t_msg, t_src))

    if rh is not None:
        if rh >= 80:
            s_moist = 0.85
            factors.append(_factor("Relative Humidity", rh, "%", "unfavorable", f"RH {rh:.0f}% ≥ 80% required for rust spore germination [Jiang2020]", "open-meteo"))
        else:
            s_moist = 0.25
            factors.append(_factor("Relative Humidity", rh, "%", "favorable", f"RH {rh:.0f}% is below threshold", "open-meteo"))
    else:
        s_moist = 0.35
        limitations.append("Humidity unavailable.")

    if rain == 1:
        s_moist = min(1.0, s_moist + 0.15)
        factors.append(_factor("Dew / Surface Wetness", "Present", None, "unfavorable", "Extended surface dew promotes rapid urediniospore germ-tube growth", "HW-103"))

    suitability = s_temp * s_moist * 100.0
    confidence = "low" if rh is None else "medium"
    risk_level = _suitability_to_risk(suitability)
    rec = _generate_disease_recommendation(
        "Sugarcane Rust", "Sugarcane", risk_level, suitability, temp, rh, rain,
        temp_suppressed=(s_temp == 0.0), crop_heat_stress=crop_heat_stress
    )
    return _build_disease_out("Sugarcane Rust (Puccinia melanocephala)", crop, suitability, confidence, factors, limitations, rec, inputs.assessment_time)


def _assess_sugarcane_pokkah_boeng(inputs: InputBundle, crop: CropId, crop_heat_stress: str = "optimal") -> DiseaseRiskOut:
    """Sugarcane Pokkah Boeng (Fusarium moniliforme) risk [Jiang2020]."""
    factors: list[RiskFactor] = []
    limitations: list[str] = []
    temp = inputs.best_temperature
    rh = inputs.humidity
    rain = inputs.rain_detected

    if temp is None:
        return _build_disease_out(
            "Pokkah Boeng (Fusarium moniliforme)", crop, 0.0, "insufficient_data",
            [], ["Temperature data unavailable"], "Insufficient environmental observations: temperature data unavailable for assessment.",
            inputs.assessment_time, is_missing_critical=True
        )

    t_src = "BMP280 (microclimate)" if inputs.air_temperature_c is not None else "open-meteo (regional)"
    s_temp, t_msg = _cardinal_thermal_suitability(temp, 18.0, 24.0, 30.0, 36.0)
    t_contrib = "unfavorable" if s_temp >= 0.8 else "favorable" if s_temp == 0.0 else "neutral"
    factors.append(_factor("Temperature", temp, "°C", t_contrib, t_msg, t_src))

    if rh is not None:
        if rh >= 75:
            s_moist = 0.85
            factors.append(_factor("Relative Humidity", rh, "%", "unfavorable", f"RH {rh:.0f}% ≥ 75% warm humid condition favors Fusarium spindle infection", "open-meteo"))
        else:
            s_moist = 0.25
            factors.append(_factor("Relative Humidity", rh, "%", "favorable", f"RH {rh:.0f}% suppresses Fusarium vegetative growth", "open-meteo"))
    else:
        s_moist = 0.35
        limitations.append("Humidity unavailable.")

    if rain == 1:
        s_moist = min(1.0, s_moist + 0.15)
        factors.append(_factor("Rainy Showers", "Yes", None, "unfavorable", "Showers wash conidia down into the tender cane spindle whorl", "HW-103"))

    suitability = s_temp * s_moist * 100.0
    confidence = "low" if rh is None else "medium"
    risk_level = _suitability_to_risk(suitability)
    rec = _generate_disease_recommendation(
        "Pokkah Boeng", "Sugarcane", risk_level, suitability, temp, rh, rain,
        temp_suppressed=(s_temp == 0.0), crop_heat_stress=crop_heat_stress
    )
    return _build_disease_out("Pokkah Boeng (Fusarium moniliforme)", crop, suitability, confidence, factors, limitations, rec, inputs.assessment_time)


# ---------------------------------------------------------------------------
# Irrigation / water-stress assessment
# ---------------------------------------------------------------------------


def assess_irrigation(inputs: InputBundle, crop_id: str) -> tuple[str, str]:
    """Assess irrigation need and water stress based on capacitive probe.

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
            "Soil moisture data unavailable — connect capacitive soil sensor for field soil-water assessment.",
            "none",
        )

    if sm < sm_min * 0.7:
        stress = "severe"
        advice = (
            f"Severe root-zone moisture deficit ({sm:.0f}%). Irrigation advised to restore soil moisture to target band ({sm_min:.0f}–{sm_max:.0f}%)."
        )
    elif sm < sm_min:
        stress = "moderate"
        advice = (
            f"Soil moisture ({sm:.0f}%) is below optimal minimum ({sm_min:.0f}%). Plan scheduled irrigation."
        )
    elif sm > sm_max * 1.1:
        stress = "mild"
        advice = (
            f"Soil is over-saturated ({sm:.0f}%). Delay irrigation and ensure furrow/field drainage."
        )
    elif rain == 1:
        stress = "none"
        advice = "Surface rain/wetness detected. Delay irrigation and reassess after water infiltration."
    else:
        stress = "none"
        advice = f"Soil moisture ({sm:.0f}%) is within optimal target range. No irrigation required."

    # Water-level advisory
    if wl is not None:
        if wl < 15:
            advice += f" Tank supply warning: Storage level is low ({wl:.0f}%)."
        elif wl < 30:
            advice += f" Storage level is moderate ({wl:.0f}%)."

    return advice, stress


# ---------------------------------------------------------------------------
# Primary external entry point
# ---------------------------------------------------------------------------


DISEASE_ASSESSORS: dict[str, list] = {
    "rice": [
        _assess_rice_blast,
        _assess_rice_brown_spot,
        _assess_rice_sheath_blight,
        _assess_rice_bacterial_blight,
    ],
    "wheat": [
        _assess_wheat_yellow_rust,
        _assess_wheat_leaf_rust,
        _assess_wheat_powdery_mildew,
        _assess_wheat_karnal_bunt,
    ],
    "maize": [
        _assess_maize_northern_blight,
        _assess_maize_common_rust,
        _assess_maize_downy_mildew,
        _assess_maize_gray_leaf_spot,
    ],
    "sugarcane": [
        _assess_sugarcane_red_rot,
        _assess_sugarcane_smut,
        _assess_sugarcane_rust,
        _assess_sugarcane_pokkah_boeng,
    ],
}


def assess_crop(
    crop_id: str,
    inputs: InputBundle,
    growth_stage: str | None = None,
    include_management: bool = True,
) -> dict[str, Any]:
    """Run all disease rules and physiological stress assessments for a crop."""
    profile = CROP_PROFILES.get(crop_id)
    if profile is None:
        raise ValueError(f"Unknown crop_id: {crop_id!r}")

    # 1. Physiological heat & atmospheric stress
    eff_temp = inputs.best_temperature
    heat_stress, heat_detail, heat_uncertainty = assess_crop_thermal_stress(eff_temp, crop_id, growth_stage)

    # 2. VPD calculation with explicit provenance
    temp_src = "BMP280 (microclimate)" if inputs.air_temperature_c is not None else "open-meteo (regional)"
    rh_src = "open-meteo (regional)" if inputs.ext_relative_humidity_2m is not None else "unavailable"
    vpd_val, vpd_status, vpd_detail, vpd_src_attr = calculate_vpd(
        eff_temp, inputs.humidity, temp_source=temp_src, rh_source=rh_src
    )

    # 3. Pathogen disease assessments (pass heat stress context)
    assessors = DISEASE_ASSESSORS.get(crop_id, [])
    disease_results: list[DiseaseRiskOut] = []
    for fn in assessors:
        d_out = fn(inputs, crop_id, crop_heat_stress=heat_stress)
        if include_management:
            mgmt_dict = get_disease_management(d_out.disease)
            if mgmt_dict is not None:
                d_out = d_out.model_copy(
                    update={"management": DiseaseManagementOut.model_validate(mgmt_dict)}
                )
        disease_results.append(d_out)

    # Overall disease risk = maximum risk level across diseases
    risk_order = ["insufficient_data", "low", "moderate", "high", "very_high"]
    valid_risks = [d.risk_level for d in disease_results if d.risk_level != "insufficient_data"]
    if valid_risks:
        overall: RiskLevel = max(valid_risks, key=lambda r: risk_order.index(r))
    else:
        overall = "insufficient_data"

    # 4. Root-zone water stress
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

    # Data freshness summary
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
        "heat_stress": heat_stress,
        "heat_stress_detail": heat_detail,
        "vpd_kpa": vpd_val,
        "vpd_status": vpd_status,
        "vpd_detail": vpd_detail,
        "vpd_source": vpd_src_attr,
        "vpd_temp_c": eff_temp,
        "vpd_temp_source": temp_src,
        "vpd_rh_pct": inputs.humidity,
        "vpd_rh_source": rh_src,
        "microclimate_delta_c": inputs.microclimate_delta,
        "data_freshness": freshness,
        "missing_inputs": missing,
        "data_provenance": [p.model_dump() if hasattr(p, "model_dump") else p for p in inputs.data_provenance],
        "provenance_summary": prov_summary,
        "historical_trends": [t.model_dump() if hasattr(t, "model_dump") else t for t in inputs.historical_trends],
        "scenario_assumptions": inputs.scenario_assumptions,
    }
