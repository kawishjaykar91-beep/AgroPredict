"""Weather, crop, and risk-assessment API routes."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import desc, or_, select
from sqlalchemy.orm import Session

from greenhouse import disease_management, irrigation, risk_engine, weather
from greenhouse.config import Settings
from greenhouse.deps import get_current_user_model, get_db, get_settings, require_role
from greenhouse.models import CropConfig, Reading, RiskAssessmentRecord, User, WeatherObservation
from greenhouse.risk_engine import InputBundle, assess_crop
from greenhouse.schemas import (
    CropProfileOut,
    CropRiskSummaryOut,
    DiseaseManagementOut,
    IrrigationAdvisoryOut,
    WeatherCurrentOut,
    WeatherForecastHourOut,
)

log = logging.getLogger(__name__)

router = APIRouter(tags=["agriculture"])


# ---------------------------------------------------------------------------
# Weather endpoints
# ---------------------------------------------------------------------------


@router.get(
    "/api/weather/current",
    response_model=WeatherCurrentOut | None,
    dependencies=[Depends(require_role("viewer"))],
)
async def get_current_weather(
    lat: float = Query(default=20.5937, description="Latitude"),
    lon: float = Query(default=78.9629, description="Longitude"),
) -> WeatherCurrentOut | None:
    """Fetch current conditions from Open-Meteo.

    Returns None (204) when the external API is unavailable.
    All data is clearly labelled with provider and retrieval time.
    """
    data = weather.get_current(lat, lon)
    if data is None:
        return None

    retrieved = datetime.fromisoformat(data["retrieved_at"].replace("Z", "+00:00"))
    obs_raw = data.get("observed_at")
    observed_dt = datetime.fromisoformat(obs_raw.replace("Z", "+00:00")) if obs_raw else None

    # Calculate age from observation time if available, otherwise from retrieval time
    ref_time = observed_dt if observed_dt is not None else retrieved
    age = (datetime.now(UTC) - ref_time).total_seconds()

    return WeatherCurrentOut(
        provider="open-meteo",
        observed_at=observed_dt,
        retrieved_at=retrieved,
        latitude=lat,
        longitude=lon,
        temperature_2m=data.get("temperature_2m"),
        relative_humidity_2m=data.get("relative_humidity_2m"),
        precipitation=data.get("precipitation"),
        wind_speed_10m=data.get("wind_speed_10m"),
        cloud_cover=data.get("cloud_cover"),
        weather_code=data.get("weather_code"),
        age_seconds=age,
    )


@router.get(
    "/api/weather/forecast",
    response_model=list[WeatherForecastHourOut],
    dependencies=[Depends(require_role("viewer"))],
)
async def get_forecast(
    lat: float = Query(default=20.5937),
    lon: float = Query(default=78.9629),
    days: int = Query(default=7, ge=1, le=16),
) -> list[WeatherForecastHourOut]:
    """Fetch hourly forecast (up to 16 days) from Open-Meteo.

    Source: Open-Meteo API (open-meteo.com). Forecast horizon uncertainty
    increases with time — beyond 72 h treat as indicative only.
    """
    data = weather.get_forecast(lat, lon, days=days)
    if data is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Weather forecast temporarily unavailable. Check network connectivity.",
        )

    result: list[WeatherForecastHourOut] = []
    for row in data:
        try:
            t = datetime.fromisoformat(row["time"])
            result.append(
                WeatherForecastHourOut(
                    time=t,
                    temperature_2m=row.get("temperature_2m"),
                    relative_humidity_2m=row.get("relative_humidity_2m"),
                    precipitation=row.get("precipitation"),
                    wind_speed_10m=row.get("wind_speed_10m"),
                    cloud_cover=row.get("cloud_cover"),
                    weather_code=row.get("weather_code"),
                )
            )
        except Exception as exc:
            log.warning("skipping malformed forecast row: %s", exc)
    return result


# ---------------------------------------------------------------------------
# Crop configuration endpoints
# ---------------------------------------------------------------------------


@router.get(
    "/api/crops",
    response_model=list[CropProfileOut],
    dependencies=[Depends(require_role("viewer"))],
)
async def list_crop_profiles() -> list[CropProfileOut]:
    """Return all supported crop profiles."""
    profiles = []
    for crop_id, profile in risk_engine.CROP_PROFILES.items():
        profiles.append(
            CropProfileOut(
                id=crop_id,  # type: ignore[arg-type]
                name=profile["name"],
                scientific_name=profile["scientific_name"],
                description=profile["description"],
                growth_stages=profile["growth_stages"],
                optimal_temp_min=profile["optimal_temp_min"],
                optimal_temp_max=profile["optimal_temp_max"],
                optimal_soil_moisture_min=profile["optimal_soil_moisture_min"],
                optimal_soil_moisture_max=profile["optimal_soil_moisture_max"],
                water_sensitive=profile["water_sensitive"],
                diseases_monitored=profile["diseases_monitored"],
            )
        )
    return profiles


@router.get(
    "/api/crops/config",
    dependencies=[Depends(require_role("viewer"))],
)
async def get_crop_config(
    field_id: str = Query(default="default"),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Return the active crop configuration for a field."""
    cfg = db.query(CropConfig).filter_by(field_id=field_id).first()
    if cfg is None:
        raise HTTPException(status_code=404, detail=f"Field '{field_id}' not found")
    return {
        "field_id": cfg.field_id,
        "crop_id": cfg.crop_id,
        "latitude": cfg.latitude,
        "longitude": cfg.longitude,
        "location_name": cfg.location_name,
        "growth_stage": cfg.growth_stage,
        "updated_at": cfg.updated_at.isoformat(),
    }


@router.put(
    "/api/crops/config",
    dependencies=[Depends(require_role("viewer"))],
)
async def update_crop_config(
    field_id: str = Query(default="default"),
    crop_id: str = Query(pattern="^(rice|wheat|maize|sugarcane)$"),
    latitude: float = Query(default=20.5937),
    longitude: float = Query(default=78.9629),
    location_name: str = Query(default=""),
    growth_stage: str = Query(default="vegetative"),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Update crop selection and field location."""
    cfg = db.query(CropConfig).filter_by(field_id=field_id).first()
    if cfg is None:
        cfg = CropConfig(field_id=field_id)
        db.add(cfg)

    cfg.crop_id = crop_id
    cfg.latitude = latitude
    cfg.longitude = longitude
    cfg.location_name = location_name or f"({latitude:.4f}, {longitude:.4f})"
    cfg.growth_stage = growth_stage
    db.commit()
    db.refresh(cfg)

    return {
        "status": "updated",
        "field_id": cfg.field_id,
        "crop_id": cfg.crop_id,
        "latitude": cfg.latitude,
        "longitude": cfg.longitude,
        "location_name": cfg.location_name,
        "growth_stage": cfg.growth_stage,
        "updated_at": cfg.updated_at.isoformat(),
    }


# ---------------------------------------------------------------------------
# Risk assessment endpoints
# ---------------------------------------------------------------------------


def _build_input_bundle(
    db: Session,
    cfg: CropConfig,
    user_id: int | None = None,
    settings: Settings | None = None,
) -> InputBundle:
    """Build an InputBundle from the latest local sensor readings + weather."""
    from datetime import timedelta
    from greenhouse.config import Settings
    from greenhouse.ingestion_service import resolve_station_owner_id
    from greenhouse.schemas import SensorType, DataProvenance, HistoricalTrend
    from typing import get_args

    app_settings = settings or Settings()
    station_owner_id = resolve_station_owner_id(db, app_settings)
    stale_threshold = datetime.now(UTC).replace(tzinfo=None) - timedelta(minutes=30)
    provenance: list[DataProvenance] = []
    trends: list[HistoricalTrend] = []

    def _calculate_trend(sensor_type: str, history: list[Reading], threshold: float = 2.0) -> HistoricalTrend:
        if len(history) < 3:
            return HistoricalTrend(
                sensor_type=sensor_type,
                trend="insufficient_evidence",
                delta=None,
                unit=None,
                detail="Not enough valid historical data (<3 readings) in the last 24 hours.",
            )
        latest = history[0]
        oldest = history[-1]
        delta = latest.value - oldest.value
        
        # Using percentage points for thresholds if unit is %.
        if abs(delta) >= threshold:
            trend_dir = "rising" if delta > 0 else "falling"
        else:
            trend_dir = "stable"
            
        return HistoricalTrend(
            sensor_type=sensor_type,
            trend=trend_dir,
            delta=delta,
            unit=latest.unit,
            detail=f"Changed by {delta:+.1f} {latest.unit} over {len(history)} readings in the last 24h.",
        )

    def _process_sensor(sensor_type: str) -> float | None:
        start_24h = datetime.now(UTC).replace(tzinfo=None) - timedelta(hours=24)
        history = []
        if user_id is not None:
            history = db.execute(
                select(Reading)
                .where(Reading.type == sensor_type)
                .where(Reading.owner_id == user_id)
                .where(Reading.timestamp >= start_24h)
                .where(Reading.quality == "good")
                .order_by(desc(Reading.timestamp))
            ).scalars().all()

        if not history and station_owner_id is not None:
            history = db.execute(
                select(Reading)
                .where(Reading.type == sensor_type)
                .where(Reading.owner_id == station_owner_id)
                .where(Reading.timestamp >= start_24h)
                .where(Reading.quality == "good")
                .order_by(desc(Reading.timestamp))
            ).scalars().all()

        if not history and sensor_type != "soil_moisture_pct":
            # Fall back to explicitly designated public reference data (owner_id is None AND is_simulated is True)
            history = db.execute(
                select(Reading)
                .where(Reading.type == sensor_type)
                .where(Reading.owner_id.is_(None))
                .where(or_(Reading.is_simulated.is_(True), Reading.source.in_(("simulator", "open-meteo", "nasa-power"))))
                .where(Reading.timestamp >= start_24h)
                .where(Reading.quality == "good")
                .order_by(desc(Reading.timestamp))
            ).scalars().all()

        latest = next((r for r in history if r.timestamp >= stale_threshold), None)
        if latest:
            age = (datetime.now(UTC).replace(tzinfo=None) - latest.timestamp).total_seconds()
            provenance.append(DataProvenance(
                sensor_type=sensor_type,
                source=latest.source,
                is_simulated=latest.is_simulated,
                quality=latest.quality,
                timestamp=latest.timestamp,
                age_seconds=age
            ))
        elif sensor_type == "soil_moisture_pct":
            provenance.append(DataProvenance(
                sensor_type=sensor_type,
                source="unavailable",
                is_simulated=False,
                quality="missing",
                timestamp=None,
                age_seconds=None,
            ))
            
        trends.append(_calculate_trend(sensor_type, history))
        return latest.value if latest else None

    air_temp = _process_sensor("air_temperature_c")
    pressure = _process_sensor("pressure_hpa")
    illuminance = _process_sensor("illuminance_lux")
    soil_moisture = _process_sensor("soil_moisture_pct")
    rain_raw = _process_sensor("rain_detected")
    water_level = _process_sensor("water_level_pct")

    def _get_current_weather_with_fallback(db: Session, cfg: CropConfig) -> dict[str, Any] | None:
        from greenhouse.models import WeatherObservation
        from datetime import timedelta
        import math
        
        wx = weather.get_current(cfg.latitude, cfg.longitude)
        if wx:
            try:
                retrieved_at = datetime.fromisoformat(wx["retrieved_at"].replace("Z", "+00:00")).replace(tzinfo=None)
                obs_raw = wx.get("observed_at")
                observed_at = (
                    datetime.fromisoformat(obs_raw.replace("Z", "+00:00")).replace(tzinfo=None)
                    if obs_raw
                    else retrieved_at
                )
                # Store in DB for fallback and historical tracking
                for obs_type in ["temperature_2m", "relative_humidity_2m", "precipitation", "wind_speed_10m", "cloud_cover", "weather_code"]:
                    val = wx.get(obs_type)
                    if val is not None:
                        # Map some basic units
                        unit = "C" if obs_type == "temperature_2m" else "%" if "humidity" in obs_type or "cloud" in obs_type else "mm" if "precip" in obs_type else "km/h" if "wind" in obs_type else ""
                        obs = WeatherObservation(
                            provider="open-meteo",
                            obs_type=obs_type,
                            value=float(val),
                            unit=unit,
                            observed_at=observed_at,
                            retrieved_at=retrieved_at,
                            kind="observed",
                            latitude=cfg.latitude,
                            longitude=cfg.longitude
                        )
                        db.add(obs)
                db.commit()
            except Exception as e:
                log.warning(f"Failed to persist weather observation: {e}")
                db.rollback()
            return wx

        # API failed; fallback to DB if data is recent (< 3 hours) and location matches
        log.warning("Weather API failed, attempting DB fallback.")
        cutoff = datetime.now(UTC).replace(tzinfo=None) - timedelta(hours=3)
        rows = db.execute(
            select(WeatherObservation)
            .where(
                WeatherObservation.latitude >= cfg.latitude - 0.05,
                WeatherObservation.latitude <= cfg.latitude + 0.05,
                WeatherObservation.longitude >= cfg.longitude - 0.05,
                WeatherObservation.longitude <= cfg.longitude + 0.05,
                WeatherObservation.kind == "observed",
                WeatherObservation.observed_at >= cutoff
            )
            .order_by(desc(WeatherObservation.observed_at))
        ).scalars().all()

        if not rows:
            return None

        latest_time = rows[0].observed_at
        recent_rows = [r for r in rows if r.observed_at == latest_time]
        fallback_wx: dict[str, Any] = {
            "observed_at": latest_time.isoformat() + "Z",
            "retrieved_at": recent_rows[0].retrieved_at.isoformat() + "Z",
            "provider": recent_rows[0].provider,
            "is_fallback": True
        }
        for r in recent_rows:
            fallback_wx[r.obs_type] = r.value
            
        return fallback_wx

    # Fetch external weather with db fallback
    current_wx = _get_current_weather_with_fallback(db, cfg)
    ext_temp = ext_rh = ext_precip = ext_wind = ext_cloud = None
    wx_age = None

    if current_wx:
        ext_temp = current_wx.get("temperature_2m")
        ext_rh = current_wx.get("relative_humidity_2m")
        ext_precip = current_wx.get("precipitation")
        ext_wind = current_wx.get("wind_speed_10m")
        ext_cloud = current_wx.get("cloud_cover")
        try:
            ref_raw = current_wx.get("observed_at") or current_wx["retrieved_at"]
            ref_dt = datetime.fromisoformat(ref_raw.replace("Z", "+00:00"))
            wx_age = (datetime.now(UTC) - ref_dt).total_seconds()
            provenance.append(DataProvenance(
                sensor_type="external_weather",
                source=current_wx.get("provider", "open-meteo") + (" (cached)" if current_wx.get("is_fallback") else ""),
                is_simulated=False,
                quality="good" if wx_age < 3600 else "stale",
                timestamp=ref_dt,
                age_seconds=wx_age
            ))
        except Exception:
            wx_age = None

    return InputBundle(
        air_temperature_c=air_temp,
        pressure_hpa=pressure,
        illuminance_lux=illuminance,
        soil_moisture_pct=soil_moisture,
        rain_detected=int(rain_raw) if rain_raw is not None else None,
        water_level_pct=water_level,
        ext_temperature_2m=ext_temp,
        ext_relative_humidity_2m=ext_rh,
        ext_precipitation=ext_precip,
        ext_wind_speed_10m=ext_wind,
        ext_cloud_cover=ext_cloud,
        weather_provider="open-meteo" if current_wx else "unavailable",
        weather_age_seconds=wx_age,
        data_provenance=provenance,
        historical_trends=trends,
    )


@router.get(
    "/api/risk/{crop_id}",
)
async def get_crop_risk(
    crop_id: str,
    field_id: str = Query(default="default"),
    growth_stage: str | None = Query(default=None),
    current_user: User = Depends(get_current_user_model),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    """Compute and return environmental disease risk for a crop.

    Risk is computed from:
    1. Latest local sensor readings (≤ 30 min old)
    2. Current external weather from Open-Meteo (≤ 15 min cache)

    All results clearly label their source, confidence, and limitations.
    This is ENVIRONMENTAL SUITABILITY RISK, not confirmed disease.
    """
    if crop_id not in risk_engine.CROP_PROFILES:
        raise HTTPException(status_code=404, detail=f"Unknown crop: {crop_id}")

    cfg = db.query(CropConfig).filter_by(field_id=field_id).first()
    if cfg is None:
        raise HTTPException(status_code=404, detail=f"Field '{field_id}' not configured")

    inputs = _build_input_bundle(db, cfg, user_id=current_user.id, settings=settings)
    stage = growth_stage or (cfg.growth_stage if cfg else None)
    result = assess_crop(crop_id, inputs, growth_stage=stage)
    return result


@router.get(
    "/api/risk/{crop_id}/forecast",
)
async def get_crop_risk_forecast(
    crop_id: str,
    field_id: str = Query(default="default"),
    hours: int = Query(default=72, ge=1, le=168),
    growth_stage: str | None = Query(default=None),
    current_user: User = Depends(get_current_user_model),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> list[dict[str, Any]]:
    """Estimate forward risk using weather forecast.

    Applies the same rule engine to each forecast hour.
    Clearly labeled with 'horizon' (hours ahead) and
    'kind=forecast' to indicate this is forecast-based, not current observation.

    Uncertainty increases with horizon — beyond 48 h treat as indicative.
    """
    if crop_id not in risk_engine.CROP_PROFILES:
        raise HTTPException(status_code=404, detail=f"Unknown crop: {crop_id}")

    cfg = db.query(CropConfig).filter_by(field_id=field_id).first()
    if cfg is None:
        raise HTTPException(status_code=404, detail=f"Field '{field_id}' not configured")

    forecast = weather.get_forecast(cfg.latitude, cfg.longitude, days=max(1, hours // 24 + 1))
    if forecast is None:
        raise HTTPException(
            status_code=503,
            detail="Forecast data unavailable. Cannot compute forward risk.",
        )

    # Get latest local sensor readings (use as static context for forecast)
    stale = datetime.now(UTC).replace(tzinfo=None)
    from greenhouse.ingestion_service import resolve_station_owner_id
    station_owner_id = resolve_station_owner_id(db, settings)

    def _get_latest(sensor_type: str) -> float | None:
        user_row = None
        if current_user.id is not None:
            user_row = db.execute(
                select(Reading)
                .where(Reading.type == sensor_type, Reading.owner_id == current_user.id)
                .order_by(desc(Reading.timestamp))
                .limit(1)
            ).scalar_one_or_none()
        if user_row is not None:
            return user_row.value
        if station_owner_id is not None:
            station_row = db.execute(
                select(Reading)
                .where(Reading.type == sensor_type, Reading.owner_id == station_owner_id)
                .order_by(desc(Reading.timestamp))
                .limit(1)
            ).scalar_one_or_none()
            if station_row is not None:
                return station_row.value
        if sensor_type == "soil_moisture_pct":
            return None
        fallback_row = db.execute(
            select(Reading)
            .where(
                Reading.type == sensor_type,
                Reading.owner_id.is_(None),
                or_(Reading.is_simulated.is_(True), Reading.source.in_(("simulator", "open-meteo", "nasa-power"))),
            )
            .order_by(desc(Reading.timestamp))
            .limit(1)
        ).scalar_one_or_none()
        return fallback_row.value if fallback_row is not None else None

    soil_moisture = _get_latest("soil_moisture_pct")
    rain_raw = _get_latest("rain_detected")
    water_level = _get_latest("water_level_pct")

    results: list[dict[str, Any]] = []
    now_utc = datetime.now(UTC)

    for row in forecast:
        try:
            row_time = datetime.fromisoformat(row["time"])
            if row_time.tzinfo is None:
                row_time_utc = row_time.replace(tzinfo=UTC)
            else:
                row_time_utc = row_time.astimezone(UTC)
        except Exception:
            continue
            
        horizon_h = max(0, int((row_time_utc - now_utc).total_seconds() / 3600))
        if horizon_h > hours:
            continue

        assumptions = []
        if soil_moisture is not None:
            assumptions.append(f"Local soil moisture held constant at {soil_moisture:.1f}%")
        else:
            assumptions.append("Local soil moisture missing")
            
        if rain_raw is not None:
            assumptions.append(f"Local rain state held constant at {rain_raw}")
        else:
            assumptions.append("Local rain state missing")
            
        if water_level is not None:
            assumptions.append(f"Local water level held constant at {water_level:.1f}%")
        else:
            assumptions.append("Local water level missing")

        fcast_inputs = InputBundle(
            soil_moisture_pct=soil_moisture,
            rain_detected=int(rain_raw) if rain_raw is not None else None,
            water_level_pct=water_level,
            ext_temperature_2m=row.get("temperature_2m"),
            ext_relative_humidity_2m=row.get("relative_humidity_2m"),
            ext_precipitation=row.get("precipitation"),
            ext_wind_speed_10m=row.get("wind_speed_10m"),
            ext_cloud_cover=row.get("cloud_cover"),
            weather_provider="open-meteo",
            assessment_time=row_time.replace(tzinfo=UTC),
            scenario_assumptions=assumptions,
        )

        stage = growth_stage or (cfg.growth_stage if cfg else None)
        risk_result = assess_crop(crop_id, fcast_inputs, growth_stage=stage, include_management=False)
        risk_result["horizon_hours"] = horizon_h
        risk_result["forecast_time"] = row_time_utc.isoformat()
        risk_result["kind"] = "forecast"
        risk_result["uncertainty_note"] = (
            "indicative only — uncertainty increases beyond 48h" if horizon_h > 48
            else "forecast-based estimate"
        )
        results.append(risk_result)

    return results


# ---------------------------------------------------------------------------
# Irrigation & Evapotranspiration endpoints
# ---------------------------------------------------------------------------


@router.get(
    "/api/diseases/{crop_id}/management",
    response_model=list[DiseaseManagementOut],
    dependencies=[Depends(require_role("viewer"))],
)
async def get_crop_disease_management(crop_id: str) -> list[DiseaseManagementOut]:
    """Return structured disease management & solution guides for a crop's monitored diseases."""
    if crop_id not in risk_engine.CROP_PROFILES:
        raise HTTPException(status_code=404, detail=f"Unknown crop: {crop_id}")
    items = disease_management.list_crop_disease_management(crop_id)
    return [DiseaseManagementOut.model_validate(item) for item in items]


@router.get(
    "/api/irrigation/advisory",
    response_model=IrrigationAdvisoryOut,
    dependencies=[Depends(require_role("viewer"))],
)
async def get_irrigation_advisory(
    field_id: str = Query(default="default"),
    crop_id: str | None = Query(default=None, pattern="^(rice|wheat|maize|sugarcane)$"),
    growth_stage: str | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_model),
) -> IrrigationAdvisoryOut:
    """Return actionable irrigation intelligence combining FAO-56 ET0 and local soil moisture.

    Calculates:
      - Reference evapotranspiration ET0 (FAO-56 Penman-Monteith)
      - Crop evapotranspiration ETc (Kc * ET0) based on crop and growth stage
      - Soil moisture status from local capacitive probe
      - Actionable irrigation recommendation and urgency
    """
    cfg = db.query(CropConfig).filter_by(field_id=field_id).first()
    selected_crop = crop_id or (cfg.crop_id if cfg else "rice")
    selected_stage = growth_stage or (cfg.growth_stage if cfg else "vegetative")
    lat = cfg.latitude if cfg else 20.5937
    lon = cfg.longitude if cfg else 78.9629

    advisory_data = irrigation.generate_irrigation_advisory(
        db=db,
        crop_id=selected_crop,
        growth_stage=selected_stage,
        field_id=field_id,
        lat=lat,
        lon=lon,
        user_id=current_user.id,
    )
    return IrrigationAdvisoryOut(**advisory_data)

