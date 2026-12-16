"""Irrigation Intelligence & Evapotranspiration Service (FAO-56 Penman-Monteith).

This module provides scientifically defensible irrigation calculations:
  1. FAO-56 Reference Evapotranspiration (ET0) using:
     - Open-Meteo direct FAO-56 agrometeorological grid service
     - Deterministic local Python FAO-56 Penman-Monteith equation (Eq. 6) fallback
  2. Crop Evapotranspiration (ETc = Kc * ET0) based on standard FAO-56 Table 12
     and peer-reviewed agronomic literature (Tyagi et al., 2000 for Rice).
  3. Effective precipitation estimation via USDA Soil Conservation Service (SCS) method.
  4. Local soil moisture status evaluation based on capacitive sensor readings
     relative to documented crop threshold bands.

SCIENTIFIC DISCLAIMER & TRANSPARENCY NOTICE
============================================
- Calculated ET0 represents atmospheric evaporative demand for a standardized grass reference.
- Estimated ETc represents potential crop water consumption under non-stressed conditions.
- Soil moisture status evaluates capacitive probe readings (0-100%) against crop threshold bands.
- Actual soil-water depletion (in mm) and Readily Available Water (RAW) are NOT claimed
  here because accurate volumetric depletion requires laboratory-calibrated soil water
  retention curves (theta_FC, theta_PWP) and root-zone depth.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
import logging
import math
from typing import Any

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from greenhouse.models import CropConfig, Reading
from greenhouse.risk_engine import CROP_PROFILES
from greenhouse import weather

log = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Crop Coefficients (Kc) - FAO-56 Table 12 & Tyagi et al. (2000)
# ---------------------------------------------------------------------------

CROP_KC_TABLE: dict[str, dict[str, float]] = {
    "rice": {
        "germination": 1.05,
        "seedling": 1.05,
        "tillering": 1.15,
        "booting": 1.20,
        "heading": 1.20,
        "ripening": 0.90,
        "default": 1.15,
    },
    "wheat": {
        "germination": 0.40,
        "seedling": 0.40,
        "tillering": 0.70,
        "jointing": 1.15,
        "heading": 1.15,
        "grain-fill": 1.15,
        "harvest": 0.30,
        "default": 1.00,
    },
    "maize": {
        "germination": 0.40,
        "seedling": 0.40,
        "vegetative": 0.80,
        "tasselling": 1.20,
        "silking": 1.20,
        "grain-fill": 1.15,
        "maturity": 0.60,
        "default": 1.00,
    },
    "sugarcane": {
        "germination": 0.40,
        "tillering": 0.85,
        "grand_growth": 1.25,
        "grand-growth": 1.25,
        "maturation": 0.75,
        "ripening": 0.75,
        "default": 1.00,
    },
}

LITERATURE_CITATIONS = (
    "Allen, R.G., Pereira, L.S., Raes, D., Smith, M. (1998). "
    "Crop evapotranspiration: Guidelines for computing crop water requirements. "
    "FAO Irrigation and Drainage Paper 56. Rome: FAO. "
    "Tyagi, N.K., Sharma, D.K., Luthra, S.K. (2000). "
    "Evapotranspiration and crop coefficients of wheat and sorghum. "
    "Irrigation Science, 19(4), 199-206. "
    "Dastane, N.G. (1974). Effective rainfall in irrigated agriculture. "
    "FAO Irrigation and Drainage Paper 25. Rome: FAO. "
    "Brouwer, C., Heibloem, M. (1986). Irrigation Water Management: "
    "Training Manual No. 3. Rome: FAO."
)


def get_crop_kc(crop_id: str, growth_stage: str | None = None) -> float:
    """Return the single crop coefficient (Kc) for the given crop and growth stage."""
    stages = CROP_KC_TABLE.get(crop_id.lower())
    if not stages:
        return 1.0
    if not growth_stage:
        return stages.get("default", 1.0)
    stg = growth_stage.lower()
    if stg in stages:
        return stages[stg]
    stg_norm = stg.replace("-", "_")
    if stg_norm in stages:
        return stages[stg_norm]
    stg_hyphen = stg.replace("_", "-")
    if stg_hyphen in stages:
        return stages[stg_hyphen]
    return stages.get("default", 1.0)


def calculate_penman_monteith_daily(
    t_mean: float,
    t_min: float,
    t_max: float,
    rh_mean: float | None = None,
    u10_kmh: float = 10.0,
    rs_mj_m2: float | None = None,
    pressure_hpa: float = 1013.25,
    *,
    rh_min: float | None = None,
    rh_max: float | None = None,
    lat_deg: float = 20.59,
    day_of_year: int | None = None,
    elevation_m: float = 100.0,
) -> float:
    """Calculate daily FAO-56 Penman-Monteith reference evapotranspiration (ET0 in mm/day).

    Implements FAO-56 Eq. 6:
        ET0 = [0.408 * Delta * (Rn - G) + gamma * (900 / (T + 273)) * u2 * (es - ea)]
              / [Delta + gamma * (1 + 0.34 * u2)]

    Parameters:
      t_mean: Mean daily air temperature at 2m (°C)
      t_min: Minimum daily air temperature at 2m (°C)
      t_max: Maximum daily air temperature at 2m (°C)
      rh_mean: Mean relative humidity (0 - 100 %)
      u10_kmh: Wind speed at 10m height in km/h
      rs_mj_m2: Daily global solar radiation in MJ/(m²·day)
      pressure_hpa: Atmospheric pressure in hPa (default standard 1013.25 hPa)
      rh_min: Optional minimum relative humidity (for FAO-56 Eq. 17 vapor pressure)
      rh_max: Optional maximum relative humidity (for FAO-56 Eq. 17 vapor pressure)
      lat_deg: Latitude in decimal degrees (for extraterrestrial radiation Ra)
      day_of_year: Day of the year (1-366)
      elevation_m: Elevation above sea level in meters
    """
    # 1. Atmospheric pressure P in kPa
    p_kpa = pressure_hpa / 10.0

    # 2. Psychrometric constant gamma (kPa/°C) - FAO-56 Eq. 8
    gamma = 0.000665 * p_kpa

    # 3. Saturation vapor pressure es (kPa) - FAO-56 Eq. 11, 12
    es_tmax = 0.6108 * math.exp((17.27 * t_max) / (t_max + 237.3))
    es_tmin = 0.6108 * math.exp((17.27 * t_min) / (t_min + 237.3))
    es = (es_tmax + es_tmin) / 2.0

    # 4. Actual vapor pressure ea (kPa) - FAO-56 Eq. 17 / Eq. 19 / Eq. 48
    if rh_min is not None and rh_max is not None:
        ea = (es_tmin * (rh_max / 100.0) + es_tmax * (rh_min / 100.0)) / 2.0
    elif rh_mean is not None:
        ea = es * max(0.02, min(1.0, rh_mean / 100.0))
    else:
        # Dew point approximation from Tmin if humidity is missing (FAO-56 Eq. 48)
        ea = es_tmin

    # 5. Slope of vapor pressure curve Delta (kPa/°C) - FAO-56 Eq. 13
    es_tmean = 0.6108 * math.exp((17.27 * t_mean) / (t_mean + 237.3))
    delta = (4098.0 * es_tmean) / ((t_mean + 237.3) ** 2)

    # 6. Wind speed adjustment from 10m to 2m (m/s) - FAO-56 Eq. 47
    u10_ms = max(0.1, u10_kmh / 3.6)
    u2 = u10_ms * (4.87 / math.log(67.8 * 10.0 - 5.42))  # ~ u10 * 0.748

    # 7. Extraterrestrial radiation Ra (FAO-56 Eq. 21-28)
    J = day_of_year or datetime.now(UTC).timetuple().tm_yday
    lat_rad = (math.pi / 180.0) * lat_deg
    dr = 1.0 + 0.033 * math.cos(2.0 * math.pi * J / 365.0)
    sol_dec = 0.409 * math.sin((2.0 * math.pi * J / 365.0) - 1.39)
    cos_ws = -math.tan(lat_rad) * math.tan(sol_dec)
    cos_ws = max(-1.0, min(1.0, cos_ws))
    ws = math.acos(cos_ws)
    ra = (24.0 * 60.0 / math.pi) * 0.0820 * dr * (
        ws * math.sin(lat_rad) * math.sin(sol_dec) +
        math.cos(lat_rad) * math.cos(sol_dec) * math.sin(ws)
    )
    rso = (0.75 + 2e-5 * elevation_m) * ra

    # 8. Net radiation Rn (MJ/(m²·day)) - FAO-56 Eq. 37-39
    if rs_mj_m2 is not None and rs_mj_m2 > 0:
        rns = (1.0 - 0.23) * rs_mj_m2  # Grass albedo alpha = 0.23
        f_cloud = max(0.05, min(1.0, 1.35 * min(1.0, rs_mj_m2 / max(0.1, rso)) - 0.35))
        sigma = 4.903e-9
        t_max_k4 = (t_max + 273.16) ** 4
        t_min_k4 = (t_min + 273.16) ** 4
        rnl = sigma * ((t_max_k4 + t_min_k4) / 2.0) * (0.34 - 0.14 * math.sqrt(max(0.0, ea))) * f_cloud
        rn = max(0.0, rns - rnl)
    else:
        # Hargreaves-Samani proxy for solar radiation if radiation is unmeasured
        trange = max(1.0, t_max - t_min)
        rs_est = 0.16 * math.sqrt(trange) * ra
        rns = (1.0 - 0.23) * rs_est
        f_cloud = max(0.05, min(1.0, 1.35 * min(1.0, rs_est / max(0.1, rso)) - 0.35))
        sigma = 4.903e-9
        t_max_k4 = (t_max + 273.16) ** 4
        t_min_k4 = (t_min + 273.16) ** 4
        rnl = sigma * ((t_max_k4 + t_min_k4) / 2.0) * (0.34 - 0.14 * math.sqrt(max(0.0, ea))) * f_cloud
        rn = max(0.0, rns - rnl)

    g = 0.0  # Soil heat flux G is negligible for daily periods (FAO-56 Eq. 42)

    numerator = 0.408 * delta * (rn - g) + gamma * (900.0 / (t_mean + 273.0)) * u2 * (es - ea)
    denominator = delta + gamma * (1.0 + 0.34 * u2)

    et0 = numerator / denominator if denominator > 0 else 0.0
    return max(0.0, round(et0, 2))


def calculate_effective_precipitation(p_daily_mm: float) -> float:
    """Simplified daily effective precipitation estimate (Dastane 1974; Brouwer & Heibloem 1986).

    Daily rainfall <= 4 mm is assumed lost to canopy interception and direct topsoil evaporation (Peff = 0).
    Daily rainfall > 4 mm is estimated as max(0.0, 0.8 * P - 3.2) mm to approximate infiltration versus runoff.
    This is an operational rule-of-thumb, not a continuous hydrologic soil-water balance.
    """
    if p_daily_mm <= 4.0:
        return 0.0
    return round(max(0.0, 0.8 * p_daily_mm - 3.2), 2)


def evaluate_soil_moisture_status(
    soil_moisture_pct: float | None,
    opt_min: float,
    opt_max: float,
) -> tuple[str, str]:
    """Evaluate soil moisture relative to crop optimal band.

    Returns:
      (status_code, human_readable_description)
    """
    if soil_moisture_pct is None:
        return (
            "unavailable",
            "Local capacitive soil moisture sensor reading is unavailable or stale (>30 min).",
        )

    if soil_moisture_pct < (opt_min - 15.0):
        return (
            "severe_deficit",
            f"Soil moisture ({soil_moisture_pct:.1f}%) is severely below optimal minimum ({opt_min:.0f}%). Urgent irrigation required.",
        )
    elif soil_moisture_pct < opt_min:
        return (
            "mild_deficit",
            f"Soil moisture ({soil_moisture_pct:.1f}%) is below optimal minimum ({opt_min:.0f}%). Irrigation advised.",
        )
    elif soil_moisture_pct > opt_max:
        return (
            "saturated",
            f"Soil moisture ({soil_moisture_pct:.1f}%) exceeds optimal maximum ({opt_max:.0f}%). Root zone is saturated; suspend irrigation.",
        )
    else:
        return (
            "optimal",
            f"Soil moisture ({soil_moisture_pct:.1f}%) is within optimal agronomic band ({opt_min:.0f}% - {opt_max:.0f}%).",
        )


def get_latest_soil_moisture(db: Session, user_id: int | None = None) -> tuple[float | None, datetime | None, str]:
    """Fetch the latest reliable soil moisture reading from SQLite."""
    stale_cutoff = datetime.now(UTC).replace(tzinfo=None) - timedelta(minutes=45)

    query = (
        select(Reading)
        .where(Reading.type == "soil_moisture_pct")
        .where(Reading.quality == "good")
    )
    if user_id is not None:
        query = query.where(Reading.owner_id == user_id)

    reading = db.execute(query.order_by(desc(Reading.timestamp))).scalars().first()

    if not reading:
        # Check public/simulated reading
        reading = db.execute(
            select(Reading)
            .where(Reading.type == "soil_moisture_pct")
            .where(Reading.owner_id.is_(None))
            .where(Reading.quality == "good")
            .order_by(desc(Reading.timestamp))
        ).scalars().first()

    if reading:
        is_fresh = reading.timestamp >= stale_cutoff
        source = reading.source
        if reading.is_simulated:
            source = f"{source} (simulated)"
        if not is_fresh:
            source = f"{source} (stale)"
        return (reading.value, reading.timestamp, source)

    return (None, None, "unavailable")


def generate_irrigation_advisory(
    db: Session,
    crop_id: str,
    growth_stage: str | None = None,
    field_id: str = "default",
    lat: float = 20.5937,
    lon: float = 78.9629,
    user_id: int | None = None,
) -> dict[str, Any]:
    """Generate comprehensive irrigation intelligence and advisory.

    Distinguishes:
      - Calculated ET0 (atmospheric reference demand)
      - Estimated ETc (crop potential consumption)
      - Soil-moisture status (sensor-derived deficit)
      - Explicit note that site-specific soil water retention curves are needed for RAW.
    """
    crop_id_clean = crop_id.lower()
    profile = CROP_PROFILES.get(crop_id_clean, CROP_PROFILES["rice"])
    stage = growth_stage or "vegetative"
    kc = get_crop_kc(crop_id_clean, stage)

    opt_sm_min = profile.get("optimal_soil_moisture_min", 60.0)
    opt_sm_max = profile.get("optimal_soil_moisture_max", 85.0)

    # 1. Fetch agrometeorological daily forecast
    daily_wx = weather.get_daily_forecast(lat, lon, days=7)

    daily_forecasts: list[dict[str, Any]] = []
    et0_today = 4.0
    etc_today = round(kc * et0_today, 2)
    precip_today = 0.0
    net_demand_today = etc_today
    et0_3day_sum = 0.0
    etc_3day_sum = 0.0
    net_demand_3day_sum = 0.0
    et0_source = "open-meteo-fao56"

    if daily_wx and len(daily_wx) > 0:
        for i, day in enumerate(daily_wx[:7]):
            date_str = day.get("date", f"Day {i+1}")
            et0_val = day.get("et0_fao_evapotranspiration")
            p_val = float(day.get("precipitation_sum") or 0.0)

            # Fall back to Python calculation if Open-Meteo ET0 is missing
            if et0_val is None:
                et0_source = "fao56-penman-monteith-local"
                t_max = float(day.get("temperature_2m_max") or 28.0)
                t_min = float(day.get("temperature_2m_min") or 18.0)
                t_mean = (t_max + t_min) / 2.0
                wind_max = float(day.get("wind_speed_10m_max") or 10.0)
                rs = day.get("shortwave_radiation_sum")
                et0_val = calculate_penman_monteith_daily(
                    t_mean=t_mean,
                    t_min=t_min,
                    t_max=t_max,
                    rh_mean=60.0,
                    u10_kmh=wind_max * 0.7,
                    rs_mj_m2=rs,
                    lat_deg=lat,
                )
            else:
                et0_val = round(float(et0_val), 2)

            etc_val = round(kc * et0_val, 2)
            peff = calculate_effective_precipitation(p_val)
            net_demand = round(max(0.0, etc_val - peff), 2)

            if i == 0:
                et0_today = et0_val
                etc_today = etc_val
                precip_today = p_val
                net_demand_today = net_demand

            if i < 3:
                et0_3day_sum += et0_val
                etc_3day_sum += etc_val
                net_demand_3day_sum += net_demand

            daily_forecasts.append({
                "date": date_str,
                "et0_mm": et0_val,
                "kc": kc,
                "etc_mm": etc_val,
                "precipitation_mm": p_val,
                "effective_precip_mm": peff,
                "net_water_demand_mm": net_demand,
            })
    else:
        # Graceful fallback: attempt local calculation from current weather or DB observations
        cur_wx = weather.get_current(lat, lon)
        t_curr = cur_wx.get("temperature_2m") if cur_wx else None
        rh_curr = cur_wx.get("relative_humidity_2m") if cur_wx else None
        wind_curr = cur_wx.get("wind_speed_10m") if cur_wx else None

        if t_curr is not None:
            et0_source = "fao56-penman-monteith-local"
            et0_today = calculate_penman_monteith_daily(
                t_mean=float(t_curr),
                t_min=float(t_curr) - 5.0,
                t_max=float(t_curr) + 5.0,
                rh_mean=float(rh_curr) if rh_curr is not None else 60.0,
                u10_kmh=float(wind_curr) if wind_curr is not None else 10.0,
                lat_deg=lat,
            )
        else:
            # Check SQLite WeatherObservation for historical observations
            from greenhouse.models import WeatherObservation
            latest_t = db.execute(
                select(WeatherObservation)
                .where(WeatherObservation.obs_type == "temperature_2m")
                .order_by(desc(WeatherObservation.observed_at))
            ).scalars().first()

            if latest_t:
                et0_source = "fao56-penman-monteith-local (cached-observation)"
                et0_today = calculate_penman_monteith_daily(
                    t_mean=latest_t.value,
                    t_min=latest_t.value - 5.0,
                    t_max=latest_t.value + 5.0,
                    rh_mean=55.0,
                    u10_kmh=8.0,
                    lat_deg=lat,
                )
            else:
                et0_source = "climatological-fallback"
                et0_today = 4.0

        etc_today = round(kc * et0_today, 2)
        precip_today = float(cur_wx.get("precipitation") or 0.0) if cur_wx else 0.0
        net_demand_today = round(max(0.0, etc_today - calculate_effective_precipitation(precip_today)), 2)

        # Build 3-day projection from available demand
        today_dt = datetime.now(UTC)
        for day_offset in range(3):
            f_dt = today_dt + timedelta(days=day_offset)
            daily_forecasts.append({
                "date": f_dt.strftime("%Y-%m-%d"),
                "et0_mm": et0_today,
                "kc": kc,
                "etc_mm": etc_today,
                "precipitation_mm": precip_today if day_offset == 0 else 0.0,
                "effective_precip_mm": calculate_effective_precipitation(precip_today) if day_offset == 0 else 0.0,
                "net_water_demand_mm": net_demand_today if day_offset == 0 else etc_today,
            })
        et0_3day_sum = round(et0_today * 3.0, 2)
        etc_3day_sum = round(etc_today * 3.0, 2)
        net_demand_3day_sum = round(net_demand_today + (etc_today * 2.0), 2)

    # 2. Get local soil moisture reading
    sm_val, sm_time, sm_source = get_latest_soil_moisture(db, user_id=user_id)
    moisture_status, moisture_detail = evaluate_soil_moisture_status(sm_val, opt_sm_min, opt_sm_max)

    # 3. Determine actionable recommendation & urgency
    irrigation_recommended = False
    urgency = "none"

    if moisture_status == "severe_deficit":
        irrigation_recommended = True
        urgency = "high"
        advisory = (
            f"CRITICAL DEFICIT: Soil moisture is at {sm_val:.1f}% (below {opt_sm_min:.0f}% minimum). "
            f"Daily atmospheric crop demand (ETc) is {etc_today:.1f} mm/day. Immediate irrigation required to avert plant wilting."
        )
    elif moisture_status == "mild_deficit":
        if precip_today >= 5.0:
            irrigation_recommended = False
            urgency = "low"
            advisory = (
                f"MOISTURE DEFICIT MITIGATED BY RAIN: Soil moisture is {sm_val:.1f}%, but {precip_today:.1f} mm rainfall "
                f"is forecasted today. Hold irrigation and recheck moisture after precipitation."
            )
        else:
            irrigation_recommended = True
            urgency = "medium"
            advisory = (
                f"IRRIGATION RECOMMENDED: Soil moisture ({sm_val:.1f}%) is below optimal minimum ({opt_sm_min:.0f}%). "
                f"Net crop demand today is {net_demand_today:.1f} mm. Irrigate to restore root zone moisture."
            )
    elif moisture_status == "saturated":
        irrigation_recommended = False
        urgency = "none"
        advisory = (
            f"SURPLUS MOISTURE: Soil moisture is {sm_val:.1f}% (above {opt_sm_max:.0f}% max). "
            f"Suspend all irrigation to prevent root hypoxia and waterlogging diseases."
        )
    elif moisture_status == "optimal":
        irrigation_recommended = False
        urgency = "none"
        advisory = (
            f"OPTIMAL ROOT-ZONE MOISTURE: Soil moisture ({sm_val:.1f}%) is well within the {opt_sm_min:.0f}% - {opt_sm_max:.0f}% "
            f"agronomic comfort zone. ETc is {etc_today:.1f} mm/day. No irrigation required today."
        )
    else:  # unavailable
        if net_demand_today > 4.0 and precip_today < 2.0:
            irrigation_recommended = True
            urgency = "low"
            advisory = (
                f"ATTENTION: Local soil moisture sensor is offline/unavailable. High atmospheric crop demand "
                f"(ETc = {etc_today:.1f} mm/day) indicates drying conditions. Inspect field moisture manually."
            )
        else:
            irrigation_recommended = False
            urgency = "none"
            advisory = (
                f"Local soil moisture sensor is unavailable. Today's ETc is {etc_today:.1f} mm/day with {precip_today:.1f} mm rain. "
                "Manual field verification recommended."
            )

    return {
        "crop_id": crop_id_clean,
        "crop_name": profile["name"],
        "growth_stage": stage,
        "kc": kc,
        "et0_today_mm": et0_today,
        "etc_today_mm": etc_today,
        "precipitation_today_mm": precip_today,
        "net_water_demand_today_mm": net_demand_today,
        "forecast_et0_3day_mm": round(et0_3day_sum, 2),
        "forecast_etc_3day_mm": round(etc_3day_sum, 2),
        "forecast_net_water_demand_3day_mm": round(net_demand_3day_sum, 2),
        "et0_source": et0_source,
        "soil_moisture_pct": sm_val,
        "soil_moisture_timestamp": sm_time.isoformat() if sm_time else None,
        "soil_moisture_source": sm_source,
        "optimal_soil_moisture_min": opt_sm_min,
        "optimal_soil_moisture_max": opt_sm_max,
        "moisture_status": moisture_status,
        "moisture_detail": moisture_detail,
        "irrigation_recommended": irrigation_recommended,
        "urgency": urgency,
        "advisory_message": advisory,
        "forecast_days": daily_forecasts,
        "citations": LITERATURE_CITATIONS,
        "scientific_notes": (
            "ET0 is derived from the FAO-56 Penman-Monteith method using atmospheric radiation and vapor pressure. "
            "ETc = Kc * ET0 represents potential crop evapotranspiration under standard conditions. "
            "Effective precipitation is estimated using a simplified operational rule-of-thumb (Dastane 1974; Brouwer & Heibloem 1986). "
            "Soil moisture readings represent relative dielectric measurements (0-100%) from capacitive probes, evaluated against crop threshold bands. "
            "Volumetric soil water depletion (mm) and Readily Available Water (RAW) are deliberately NOT calculated "
            "as they require laboratory-calibrated soil water retention curves (theta_FC and theta_PWP) for the specific soil texture."
        ),
    }
