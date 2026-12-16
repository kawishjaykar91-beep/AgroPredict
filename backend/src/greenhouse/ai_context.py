"""Controlled Agricultural Data Access & Historical Aggregation Layer for AI Services.

Security & Scientific Governance:
  - No unrestricted direct SQL or raw credential/PII access (never reads or forwards
    `users.password_hash`, `users.api_key`, `users.email`, or auth tokens).
  - Strictly enforces existing tenant isolation + station authorization
    (`resolve_station_owner_id`, `is_station_authorized_user`).
  - Reuses existing `risk_engine`, `irrigation`, and `weather` calculations rather
    than replacing or duplicating agronomic formulas.
  - Preserves complete data provenance: physical (`esp32`) vs `simulator`
    (`soil_moisture_pct`) vs external (`open-meteo`) vs mixed-source estimates
    (`vpd_kpa`), plus `water_level_calibrated` status.
  - Performs actual SQL date-range queries and daily bucket aggregations over stored
    telemetry, weather observations, alerts, and persisted risk records.
"""

from __future__ import annotations

import logging
import re
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import and_, desc, or_, select
from sqlalchemy.orm import Session

from greenhouse import disease_management, irrigation, risk_engine, weather
from greenhouse.config import Settings
from greenhouse.ingestion_service import is_station_authorized_user, resolve_station_owner_id
from greenhouse.models import (
    Alert,
    CropConfig,
    Reading,
    RiskAssessmentRecord,
    User,
    WeatherObservation,
)
from greenhouse.risk_engine import InputBundle, assess_crop

log = logging.getLogger(__name__)

ALL_MONITORED_TYPES: tuple[str, ...] = (
    "air_temperature_c",
    "pressure_hpa",
    "illuminance_lux",
    "rain_detected",
    "rain_raw",
    "water_level_pct",
    "water_level_raw",
    "soil_moisture_pct",
    "rainfall_mm",
)

TYPE_UNITS: dict[str, str] = {
    "air_temperature_c": "°C",
    "pressure_hpa": "hPa",
    "illuminance_lux": "lux",
    "rain_detected": "binary (0=dry, 1=wet)",
    "rain_raw": "adc",
    "water_level_pct": "%",
    "water_level_raw": "adc",
    "soil_moisture_pct": "%",
    "rainfall_mm": "mm",
}


def _to_naive_utc(dt: datetime) -> datetime:
    if dt.tzinfo is not None:
        return dt.astimezone(UTC).replace(tzinfo=None)
    return dt


def _iso_utc(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.isoformat().replace("+00:00", "Z")


def _authorized_reading_filter(db: Session, user: User, settings: Settings):
    """Return SQLAlchemy WHERE clause matching exact multi-tenant/station rules in routes/readings.py."""
    station_owner_id = resolve_station_owner_id(db, settings)
    is_station_auth = is_station_authorized_user(user, station_owner_id)

    allowed_owners = [user.id]
    if station_owner_id is not None and is_station_auth and station_owner_id not in allowed_owners:
        allowed_owners.append(station_owner_id)

    return or_(
        Reading.owner_id.in_(allowed_owners),
        and_(
            Reading.owner_id.is_(None),
            or_(
                Reading.is_simulated.is_(True),
                Reading.source.in_(("simulator", "open-meteo", "nasa-power")),
            ),
        ),
    )


def _authorized_alert_filter(db: Session, user: User, settings: Settings):
    station_owner_id = resolve_station_owner_id(db, settings)
    is_station_auth = is_station_authorized_user(user, station_owner_id)

    allowed_owners = [user.id]
    if station_owner_id is not None and is_station_auth and station_owner_id not in allowed_owners:
        allowed_owners.append(station_owner_id)

    return or_(Alert.owner_id.in_(allowed_owners), Alert.is_demo.is_(True))


def build_current_snapshot(
    db: Session,
    user: User,
    settings: Settings,
    *,
    crop_id: str | None = None,
    growth_stage: str | None = None,
    field_id: str = "default",
) -> dict[str, Any]:
    """Build sanitized, provenance-aware current farm snapshot using existing engines."""
    from greenhouse.routes.agriculture import _build_input_bundle

    cfg = db.query(CropConfig).filter_by(field_id=field_id).first()
    eff_crop = (crop_id or (cfg.crop_id if cfg else "wheat")).lower()
    if eff_crop not in risk_engine.CROP_PROFILES:
        eff_crop = "wheat"

    valid_stages = risk_engine.CROP_PROFILES[eff_crop]["growth_stages"]
    eff_stage = growth_stage or (cfg.growth_stage if cfg else valid_stages[0])
    lat = cfg.latitude if cfg else 20.5937
    lon = cfg.longitude if cfg else 78.9629
    loc_name = cfg.location_name if cfg else "Default Field"

    # Build temporary CropConfig view without mutating DB
    eval_cfg = CropConfig(
        field_id=field_id,
        crop_id=eff_crop,
        latitude=lat,
        longitude=lon,
        location_name=loc_name,
        growth_stage=eff_stage,
    )

    bundle = _build_input_bundle(db, eval_cfg, user_id=user.id, settings=settings)
    risk_data = assess_crop(eff_crop, bundle, growth_stage=eff_stage, include_management=False)
    irrig_data = irrigation.generate_irrigation_advisory(
        db=db,
        crop_id=eff_crop,
        growth_stage=eff_stage,
        field_id=field_id,
        lat=lat,
        lon=lon,
        user_id=user.id,
    )

    # Latest readings directly from authorized DB filter with exact timestamps & freshness
    now_naive = datetime.now(UTC).replace(tzinfo=None)
    auth_clause = _authorized_reading_filter(db, user, settings)
    latest_sensors: dict[str, dict[str, Any]] = {}
    for stype in ALL_MONITORED_TYPES:
        row = db.execute(
            select(Reading)
            .where(Reading.type == stype)
            .where(auth_clause)
            .order_by(desc(Reading.timestamp), desc(Reading.id))
            .limit(1)
        ).scalar_one_or_none()
        if row is not None:
            age_sec = max(0.0, (now_naive - row.timestamp).total_seconds())
            stale_limit = 3600.0 if stype == "rainfall_mm" else 1800.0
            entry: dict[str, Any] = {
                "value": round(row.value, 2),
                "unit": row.unit or TYPE_UNITS.get(stype, ""),
                "source": row.source,
                "kind": row.kind,
                "is_simulated": bool(row.is_simulated),
                "quality": row.quality,
                "timestamp_utc": _iso_utc(row.timestamp),
                "age_minutes": round(age_sec / 60.0, 1),
                "is_stale": age_sec > stale_limit,
            }
            if stype == "water_level_pct" and not settings.water_level_calibrated:
                entry["calibration_note"] = "UNCALIBRATED raw-to-percent mapping (field calibration incomplete)"
            if stype in ("rain_detected", "rain_raw"):
                entry["sensor_note"] = "HW-103 surface-wetness detector (NOT a validated leaf-wetness-duration instrument)"
            if stype == "soil_moisture_pct" and row.is_simulated:
                entry["sensor_note"] = "SIMULATED value (physical capacitive soil sensor isolated/faulty)"
            latest_sensors[stype] = entry

    # Forecast horizons summary (+24h, +48h, +72h)
    forecast_horizons: list[dict[str, Any]] = []
    hourly_wx = weather.get_forecast(lat, lon, days=4) or []
    if hourly_wx:
        now_utc = datetime.now(UTC)
        targets = [24, 48, 72]
        picked: dict[int, dict[str, Any]] = {}
        for row in hourly_wx:
            try:
                rt = datetime.fromisoformat(row["time"])
                if rt.tzinfo is None:
                    rt = rt.replace(tzinfo=UTC)
                h_ahead = (rt - now_utc).total_seconds() / 3600.0
                if h_ahead < 0:
                    continue
                for t in targets:
                    if abs(h_ahead - t) <= 3.0 and t not in picked:
                        picked[t] = (row, rt, round(h_ahead))
            except Exception:
                continue

        for target_h in targets:
            if target_h not in picked:
                continue
            row, rt, horizon_h = picked[target_h]
            f_bundle = InputBundle(
                air_temperature_c=None,
                pressure_hpa=bundle.pressure_hpa,
                illuminance_lux=None,
                soil_moisture_pct=bundle.soil_moisture_pct,
                rain_detected=1 if (row.get("precipitation") or 0) > 0.1 else 0,
                water_level_pct=bundle.water_level_pct,
                ext_temperature_2m=row.get("temperature_2m"),
                ext_relative_humidity_2m=row.get("relative_humidity_2m"),
                ext_precipitation=row.get("precipitation"),
                ext_wind_speed_10m=row.get("wind_speed_10m"),
                ext_cloud_cover=row.get("cloud_cover"),
                weather_provider="open-meteo",
                assessment_time=rt,
                scenario_assumptions=[
                    "Forecast uses Open-Meteo regional air temperature, RH, and precipitation; local ESP32 soil/water readings held constant."
                ],
            )
            f_risk = assess_crop(eff_crop, f_bundle, growth_stage=eff_stage, include_management=False)
            forecast_horizons.append(
                {
                    "horizon_hours": horizon_h,
                    "forecast_time_utc": _iso_utc(rt),
                    "uncertainty": "indicative only — uncertainty increases beyond 48h" if horizon_h > 48 else "forecast-based estimate",
                    "weather": {
                        "temperature_2m_c": row.get("temperature_2m"),
                        "relative_humidity_2m_pct": row.get("relative_humidity_2m"),
                        "precipitation_mm": row.get("precipitation"),
                        "wind_speed_10m_kmh": row.get("wind_speed_10m"),
                    },
                    "overall_risk": f_risk["overall_risk"],
                    "heat_stress": f_risk["heat_stress"],
                    "diseases": [
                        {
                            "disease": d["disease"],
                            "suitability_score": d["suitability_score"],
                            "risk_level": d["risk_level"],
                        }
                        for d in f_risk["diseases"]
                    ],
                }
            )

    # Active / recent alerts (last 3)
    recent_alerts = db.execute(
        select(Alert)
        .where(_authorized_alert_filter(db, user, settings))
        .order_by(desc(Alert.created_at))
        .limit(3)
    ).scalars().all()

    alerts_list = [
        {
            "type": a.type,
            "severity": a.severity,
            "value": round(a.value, 2),
            "threshold_min": a.threshold_min,
            "threshold_max": a.threshold_max,
            "message": a.message[:200],
            "created_at_utc": _iso_utc(a.created_at),
            "is_demo": bool(a.is_demo),
        }
        for a in recent_alerts
    ]

    # Compact suitability summary across all 16 monitored diseases using the same InputBundle (zero extra I/O)
    all_16_diseases_suitability: dict[str, list[dict[str, Any]]] = {}
    for cid in risk_engine.CROP_PROFILES:
        c_risk = risk_data if cid == eff_crop else assess_crop(cid, bundle, include_management=False)
        all_16_diseases_suitability[cid] = [
            {
                "disease": d["disease"],
                "suitability_score": d["suitability_score"],
                "risk_level": d["risk_level"],
            }
            for d in c_risk["diseases"]
        ]

    return {
        "captured_at_utc": _iso_utc(datetime.now(UTC)),
        "field": {
            "field_id": field_id,
            "location_name": loc_name,
            "latitude": lat,
            "longitude": lon,
            "crop_id": eff_crop,
            "crop_name": risk_data["crop_name"],
            "growth_stage": eff_stage,
        },
        "sensors_latest": latest_sensors,
        "weather_current": {
            "provider": "open-meteo",
            "temperature_c": bundle.ext_temperature_2m,
            "relative_humidity_pct": bundle.ext_relative_humidity_2m,
            "precipitation_mm": bundle.ext_precipitation,
            "wind_speed_kmh": bundle.ext_wind_speed_10m,
            "cloud_cover_pct": bundle.ext_cloud_cover,
            "age_minutes": round(bundle.weather_age_seconds / 60.0, 1) if bundle.weather_age_seconds is not None else None,
        },
        "crop_health": {
            "overall_risk": risk_data["overall_risk"],
            "heat_stress": risk_data["heat_stress"],
            "heat_stress_detail": risk_data["heat_stress_detail"],
            "vpd_kpa": risk_data["vpd_kpa"],
            "vpd_status": risk_data["vpd_status"],
            "vpd_source": risk_data["vpd_source"],
            "vpd_temp_c": risk_data["vpd_temp_c"],
            "vpd_temp_source": risk_data["vpd_temp_source"],
            "vpd_rh_pct": risk_data["vpd_rh_pct"],
            "vpd_rh_source": risk_data["vpd_rh_source"],
            "microclimate_delta_c": risk_data["microclimate_delta_c"],
            "water_stress": risk_data["water_stress"],
            "provenance_summary": risk_data["provenance_summary"],
            "data_freshness": risk_data["data_freshness"],
            "missing_inputs": risk_data["missing_inputs"],
            "historical_trends_24h": risk_data["historical_trends"],
            "diseases": [
                {
                    "disease": d["disease"],
                    "suitability_score": d["suitability_score"],
                    "risk_level": d["risk_level"],
                    "confidence": d["confidence"],
                    "recommendation": d["recommendation"],
                    "limitations": d["limitations"],
                    "factors": d["factors"],
                }
                for d in risk_data["diseases"]
            ],
        },
        "forecast_horizons": forecast_horizons,
        "all_16_diseases_suitability": all_16_diseases_suitability,
        "irrigation": {
            "crop_id": irrig_data["crop_id"],
            "growth_stage": irrig_data["growth_stage"],
            "kc": irrig_data["kc"],
            "et0_today_mm": irrig_data["et0_today_mm"],
            "etc_today_mm": irrig_data["etc_today_mm"],
            "precipitation_today_mm": irrig_data["precipitation_today_mm"],
            "net_water_demand_today_mm": irrig_data["net_water_demand_today_mm"],
            "forecast_et0_3day_mm": irrig_data["forecast_et0_3day_mm"],
            "forecast_etc_3day_mm": irrig_data["forecast_etc_3day_mm"],
            "forecast_precip_3day_mm": round(
                sum(float(d.get("precipitation_mm") or 0.0) for d in irrig_data.get("forecast_days", [])[:3]),
                2,
            ),
            "forecast_net_water_demand_3day_mm": irrig_data["forecast_net_water_demand_3day_mm"],
            "et0_source": irrig_data["et0_source"],
            "moisture_status": irrig_data["moisture_status"],
            "soil_moisture_pct": irrig_data["soil_moisture_pct"],
            "soil_moisture_source": irrig_data["soil_moisture_source"],
            "optimal_soil_moisture_min": irrig_data["optimal_soil_moisture_min"],
            "optimal_soil_moisture_max": irrig_data["optimal_soil_moisture_max"],
            "irrigation_recommended": irrig_data["irrigation_recommended"],
            "urgency": irrig_data["urgency"],
            "advisory_message": irrig_data["advisory_message"],
            "forecast_days": irrig_data.get("forecast_days", [])[:3],
        },
        "recent_alerts": alerts_list,
        "scientific_disclosures": [
            "BMP280 measures temperature and barometric pressure only — it has NO humidity sensor.",
            "Relative humidity and regional precipitation come from Open-Meteo external weather API.",
            "VPD is an ESTIMATE combining local BMP280 air temperature (when live) with external Open-Meteo relative humidity.",
            "Soil moisture is SIMULATED because the physical capacitive probe is isolated/faulty.",
            "HW-103 is a binary/raw surface-wetness detector, NOT a validated leaf-wetness-duration instrument.",
            "Environmental disease suitability scores are NOT confirmed disease diagnosis.",
        ],
    }


def query_historical_telemetry(
    db: Session,
    user: User,
    settings: Settings,
    start_dt: datetime,
    end_dt: datetime,
    sensor_types: list[str] | None = None,
) -> dict[str, Any]:
    """Aggregate all stored sensor readings in [start_dt, end_dt] with daily buckets & provenance."""
    s_naive = _to_naive_utc(start_dt)
    e_naive = _to_naive_utc(end_dt)
    types_to_query = sensor_types or [
        "air_temperature_c",
        "pressure_hpa",
        "illuminance_lux",
        "rain_detected",
        "water_level_pct",
        "soil_moisture_pct",
        "rainfall_mm",
    ]
    auth_clause = _authorized_reading_filter(db, user, settings)

    stmt = (
        select(
            Reading.type,
            Reading.value,
            Reading.unit,
            Reading.timestamp,
            Reading.source,
            Reading.is_simulated,
        )
        .where(auth_clause)
        .where(Reading.type.in_(types_to_query))
        .where(Reading.timestamp >= s_naive)
        .where(Reading.timestamp <= e_naive)
        .order_by(Reading.timestamp.asc())
    )

    per_type: dict[str, list[tuple[datetime, float, str, str, bool]]] = defaultdict(list)
    for r_type, val, unit, ts, src, is_sim in db.execute(stmt):
        per_type[r_type].append((ts, float(val), unit or TYPE_UNITS.get(r_type, ""), src, bool(is_sim)))

    summary: dict[str, Any] = {}
    for stype in types_to_query:
        rows = per_type.get(stype, [])
        if not rows:
            summary[stype] = {
                "count": 0,
                "status": "no_records_in_period",
                "unit": TYPE_UNITS.get(stype, ""),
            }
            continue

        vals = [r[1] for r in rows]
        sources = sorted({r[3] for r in rows})
        is_sim = any(r[4] for r in rows)
        first_ts, first_val = rows[0][0], rows[0][1]
        last_ts, last_val = rows[-1][0], rows[-1][1]

        daily_buckets: dict[str, list[float]] = defaultdict(list)
        for ts, val, _, _, _ in rows:
            daily_buckets[ts.strftime("%Y-%m-%d")].append(val)

        daily_series = []
        for day_key in sorted(daily_buckets.keys()):
            dvals = daily_buckets[day_key]
            daily_series.append(
                {
                    "date": day_key,
                    "count": len(dvals),
                    "min": round(min(dvals), 2),
                    "avg": round(sum(dvals) / len(dvals), 2),
                    "max": round(max(dvals), 2),
                }
            )

        summary[stype] = {
            "count": len(vals),
            "unit": rows[-1][2],
            "sources": sources,
            "is_simulated": is_sim,
            "data_classification": (
                "simulated"
                if is_sim
                else "external_weather"
                if all(s in ("open-meteo", "nasa-power") for s in sources)
                else "measured_physical"
            ),
            "period_start_utc": _iso_utc(first_ts),
            "period_end_utc": _iso_utc(last_ts),
            "min": round(min(vals), 2),
            "avg": round(sum(vals) / len(vals), 2),
            "max": round(max(vals), 2),
            "first_value": round(first_val, 2),
            "last_value": round(last_val, 2),
            "net_change": round(last_val - first_val, 2),
            "daily_summary": daily_series[-14:],  # up to 14 daily summaries compactly
        }

    return {
        "from_utc": _iso_utc(s_naive),
        "to_utc": _iso_utc(e_naive),
        "sensors": summary,
    }


def compare_periods(
    db: Session,
    user: User,
    settings: Settings,
    *,
    current_start: datetime,
    current_end: datetime,
    previous_start: datetime,
    previous_end: datetime,
    label_current: str = "current_period",
    label_previous: str = "previous_period",
) -> dict[str, Any]:
    """Compare two chronological windows across all core sensors."""
    curr = query_historical_telemetry(db, user, settings, current_start, current_end)
    prev = query_historical_telemetry(db, user, settings, previous_start, previous_end)

    comparisons: dict[str, Any] = {}
    for stype, c_info in curr["sensors"].items():
        p_info = prev["sensors"].get(stype, {})
        if c_info.get("count", 0) > 0 and p_info.get("count", 0) > 0:
            delta_avg = round(c_info["avg"] - p_info["avg"], 2)
            comparisons[stype] = {
                "unit": c_info["unit"],
                "data_classification": c_info["data_classification"],
                label_current: {
                    "count": c_info["count"],
                    "avg": c_info["avg"],
                    "min": c_info["min"],
                    "max": c_info["max"],
                },
                label_previous: {
                    "count": p_info["count"],
                    "avg": p_info["avg"],
                    "min": p_info["min"],
                    "max": p_info["max"],
                },
                "avg_delta": delta_avg,
            }
        else:
            comparisons[stype] = {
                "status": "insufficient_overlap",
                f"{label_current}_count": c_info.get("count", 0),
                f"{label_previous}_count": p_info.get("count", 0),
            }

    return {
        label_current: {"from_utc": curr["from_utc"], "to_utc": curr["to_utc"]},
        label_previous: {"from_utc": prev["from_utc"], "to_utc": prev["to_utc"]},
        "comparisons": comparisons,
    }


def query_historical_weather(
    db: Session,
    start_dt: datetime,
    end_dt: datetime,
) -> dict[str, Any]:
    """Aggregate external WeatherObservation records stored in [start_dt, end_dt]."""
    s_naive = _to_naive_utc(start_dt)
    e_naive = _to_naive_utc(end_dt)

    rows = db.execute(
        select(WeatherObservation)
        .where(WeatherObservation.kind == "observed")
        .where(WeatherObservation.observed_at >= s_naive)
        .where(WeatherObservation.observed_at <= e_naive)
        .order_by(WeatherObservation.observed_at.asc())
    ).scalars().all()

    if not rows:
        return {
            "from_utc": _iso_utc(s_naive),
            "to_utc": _iso_utc(e_naive),
            "count": 0,
            "status": "no_stored_weather_observations_in_period",
        }

    by_type: dict[str, list[tuple[datetime, float, str]]] = defaultdict(list)
    for r in rows:
        by_type[r.obs_type].append((r.observed_at, float(r.value), r.unit))

    obs_summary: dict[str, Any] = {}
    for otype, items in by_type.items():
        vals = [i[1] for i in items]
        daily: dict[str, list[float]] = defaultdict(list)
        for ts, v, _ in items:
            daily[ts.strftime("%Y-%m-%d")].append(v)

        entry: dict[str, Any] = {
            "count": len(vals),
            "unit": items[-1][2],
            "min": round(min(vals), 2),
            "avg": round(sum(vals) / len(vals), 2),
            "max": round(max(vals), 2),
        }
        if otype == "precipitation":
            entry["daily_max_hourly_mm"] = {d: round(max(vs), 2) for d, vs in sorted(daily.items())}
            entry["rainy_observations"] = sum(1 for v in vals if v > 0)
        obs_summary[otype] = entry

    return {
        "from_utc": _iso_utc(s_naive),
        "to_utc": _iso_utc(e_naive),
        "provider": "open-meteo",
        "total_records": len(rows),
        "variables": obs_summary,
    }


def query_historical_alerts(
    db: Session,
    user: User,
    settings: Settings,
    start_dt: datetime,
    end_dt: datetime,
    limit: int = 25,
) -> dict[str, Any]:
    """Summarize stored alerts inside [start_dt, end_dt] strictly honoring user ownership."""
    s_naive = _to_naive_utc(start_dt)
    e_naive = _to_naive_utc(end_dt)
    rows = db.execute(
        select(Alert)
        .where(_authorized_alert_filter(db, user, settings))
        .where(Alert.created_at >= s_naive)
        .where(Alert.created_at <= e_naive)
        .order_by(desc(Alert.created_at))
        .limit(limit)
    ).scalars().all()

    counts_by_type: dict[str, int] = defaultdict(int)
    counts_by_severity: dict[str, int] = defaultdict(int)
    for r in rows:
        counts_by_type[r.type] += 1
        counts_by_severity[r.severity] += 1

    return {
        "from_utc": _iso_utc(s_naive),
        "to_utc": _iso_utc(e_naive),
        "returned_count": len(rows),
        "by_type": dict(counts_by_type),
        "by_severity": dict(counts_by_severity),
        "latest_samples": [
            {
                "type": r.type,
                "severity": r.severity,
                "value": round(r.value, 2),
                "message": r.message[:200],
                "created_at_utc": _iso_utc(r.created_at),
            }
            for r in rows[:3]
        ],
    }


def query_historical_risk_and_stage_context(
    db: Session,
    user: User,
    settings: Settings,
    *,
    crop_id: str,
    field_id: str,
    start_dt: datetime,
    end_dt: datetime,
) -> dict[str, Any]:
    """Inspect persisted RiskAssessmentRecord rows; reconstruct daily archive context only if absent."""
    s_naive = _to_naive_utc(start_dt)
    e_naive = _to_naive_utc(end_dt)

    persisted = db.execute(
        select(RiskAssessmentRecord)
        .where(RiskAssessmentRecord.crop_id == crop_id)
        .where(RiskAssessmentRecord.field_id == field_id)
        .where(RiskAssessmentRecord.assessed_at >= s_naive)
        .where(RiskAssessmentRecord.assessed_at <= e_naive)
        .order_by(desc(RiskAssessmentRecord.assessed_at))
        .limit(100)
    ).scalars().all()

    if persisted:
        by_disease: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for rec in persisted:
            by_disease[rec.disease].append(
                {
                    "risk_level": rec.risk_level,
                    "confidence": rec.confidence,
                    "horizon": rec.horizon,
                    "assessed_at_utc": _iso_utc(rec.assessed_at),
                }
            )
        return {
            "source_type": "persisted_risk_assessment_records",
            "persisted_record_count": len(persisted),
            "by_disease": {k: v[:10] for k, v in by_disease.items()},
        }

    # No persisted snapshots exist -> reconstruct daily mean suitability from stored telemetry + weather
    telemetry = query_historical_telemetry(
        db,
        user,
        settings,
        s_naive,
        e_naive,
        sensor_types=["air_temperature_c", "illuminance_lux", "rain_detected", "soil_moisture_pct"],
    )
    wx = query_historical_weather(db, s_naive, e_naive)

    return {
        "source_type": "no_persisted_risk_snapshots",
        "persisted_record_count": 0,
        "note": (
            "The risk_assessments archive currently contains 0 pre-saved historical snapshots for this period; "
            "daily environmental telemetry and weather observations below show the actual measured drivers."
        ),
        "daily_telemetry_drivers": telemetry["sensors"],
        "weather_drivers": wx,
    }


def _parse_time_window(
    question: str,
    explicit_from: datetime | None,
    explicit_to: datetime | None,
) -> tuple[datetime, datetime, str, bool]:
    """Determine [start_dt, end_dt] from explicit query params or natural language phrases."""
    now = datetime.now(UTC)
    if explicit_from is not None:
        start = explicit_from if explicit_from.tzinfo else explicit_from.replace(tzinfo=UTC)
        end = (explicit_to if explicit_to.tzinfo else explicit_to.replace(tzinfo=UTC)) if explicit_to else now
        return start, end, "explicit_date_range", "compare" in question.lower() or "vs" in question.lower()

    q = question.lower()
    # Look for explicit YYYY-MM-DD dates in text
    dates = re.findall(r"\b(\d{4}-\d{2}-\d{2})\b", q)
    if len(dates) >= 2:
        try:
            d1 = datetime.fromisoformat(dates[0]).replace(tzinfo=UTC)
            d2 = datetime.fromisoformat(dates[1]).replace(hour=23, minute=59, second=59, tzinfo=UTC)
            return min(d1, d2), max(d1, d2), "parsed_iso_date_range", True
        except ValueError:
            pass
    elif len(dates) == 1:
        try:
            d1 = datetime.fromisoformat(dates[0]).replace(tzinfo=UTC)
            return d1, d1 + timedelta(days=1), "parsed_single_date", True
        except ValueError:
            pass

    if any(k in q for k in ("30 day", "last month", "past month", "30-day")):
        return now - timedelta(days=30), now, "last_30_days", True
    if any(k in q for k in ("14 day", "two week", "2 week", "14-day")):
        return now - timedelta(days=14), now, "last_14_days", True
    if any(k in q for k in ("7 day", "seven day", "last week", "past week", "7-day", "weekly")):
        return now - timedelta(days=7), now, "last_7_days", True
    if "yesterday" in q or "compare today" in q or "today vs" in q:
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        yesterday_start = today_start - timedelta(days=1)
        return yesterday_start, now, "today_and_yesterday", True
    if any(k in q for k in ("48 hour", "two days", "2 days")):
        return now - timedelta(hours=48), now, "last_48_hours", True

    # Default analytical history window: 24 hours
    wants_compare = any(k in q for k in ("compare", "change", "changed", "trend", "increase", "decrease", "history", "historical"))
    return now - timedelta(hours=24), now, "last_24_hours", wants_compare


def build_chat_context_bundle(
    db: Session,
    user: User,
    settings: Settings,
    *,
    question: str,
    crop_id: str | None = None,
    growth_stage: str | None = None,
    field_id: str = "default",
    from_date: datetime | None = None,
    to_date: datetime | None = None,
) -> dict[str, Any]:
    """Assemble controlled, question-scoped agricultural intelligence + historical analytics."""
    snapshot = build_current_snapshot(
        db,
        user,
        settings,
        crop_id=crop_id,
        growth_stage=growth_stage,
        field_id=field_id,
    )
    eff_crop = snapshot["field"]["crop_id"]
    eff_stage = snapshot["field"]["growth_stage"]

    start_dt, end_dt, window_label, include_comparison = _parse_time_window(
        question, from_date, to_date
    )

    historical_telemetry = query_historical_telemetry(db, user, settings, start_dt, end_dt)
    historical_weather = query_historical_weather(db, start_dt, end_dt)
    historical_alerts = query_historical_alerts(db, user, settings, start_dt, end_dt)

    q_lower = question.lower()
    period_comparison: dict[str, Any] | None = None
    if include_comparison:
        if window_label == "today_and_yesterday":
            now = datetime.now(UTC)
            today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
            yest_start = today_start - timedelta(days=1)
            period_comparison = compare_periods(
                db,
                user,
                settings,
                current_start=today_start,
                current_end=now,
                previous_start=yest_start,
                previous_end=today_start,
                label_current="today",
                label_previous="yesterday",
            )
        else:
            span = end_dt - start_dt
            prev_end = start_dt
            prev_start = prev_end - span
            period_comparison = compare_periods(
                db,
                user,
                settings,
                current_start=start_dt,
                current_end=end_dt,
                previous_start=prev_start,
                previous_end=prev_end,
                label_current=window_label,
                label_previous=f"prior_{window_label}",
            )

    historical_risk: dict[str, Any] | None = None
    if any(
        w in q_lower
        for w in (
            "disease",
            "suitability",
            "rust",
            "blast",
            "blight",
            "smut",
            "rot",
            "mildew",
            "bunt",
            "spot",
            "pokkah",
            "stage",
            "risk",
            "trend",
            "history",
        )
    ):
        historical_risk = query_historical_risk_and_stage_context(
            db,
            user,
            settings,
            crop_id=eff_crop,
            field_id=field_id,
            start_dt=start_dt,
            end_dt=end_dt,
        )

    # Also build alternative-stage Kc comparison if user asks about growth stages
    stage_kc_table: dict[str, float] | None = None
    if "stage" in q_lower or "kc" in q_lower or "irrigation" in q_lower:
        valid_stages = risk_engine.CROP_PROFILES[eff_crop]["growth_stages"]
        stage_kc_table = {stg: irrigation.get_crop_kc(eff_crop, stg) for stg in valid_stages}

    # Include structured disease management summaries for active crop (+ any other crop named in question).
    # Send full narrative fields when the question touches diseases/management, and compact summaries otherwise
    # to keep Gemini prompt token usage fast and responsive.
    _mgmt_keywords = (
        "disease", "pathogen", "fung", "bact", "blast", "spot", "rust",
        "blight", "smut", "rot", "mildew", "bunt", "scald", "pokkah",
        "manage", "management", "treat", "treatment", "spray", "control",
        "prevent", "symptom", "scout", "chemical", "organic", "remedy",
        "solution", "infect", "suitability",
    )
    wants_full_mgmt = any(kw in q_lower for kw in _mgmt_keywords)
    mgmt_crops = {eff_crop}
    for cid in risk_engine.CROP_PROFILES:
        if cid in q_lower:
            mgmt_crops.add(cid)
    disease_management_guides: dict[str, list[dict[str, Any]]] = {}
    for cid in sorted(mgmt_crops):
        entries = []
        for m in disease_management.list_crop_disease_management(cid):
            entry: dict[str, Any] = {
                "disease": m["disease"],
                "pathogen": m["pathogen"],
            }
            if wants_full_mgmt:
                entry["favorable_conditions"] = m["favorable_conditions"]
                entry["scouting_symptoms"] = m["scouting_symptoms"]
                entry["preventive_management"] = m["preventive_management"]
                entry["when_to_investigate"] = m["when_to_investigate"]
                entry["solution_tiers"] = {
                    tier: [s["title"] for s in items]
                    for tier, items in m["solutions"].items()
                }
            entries.append(entry)
        disease_management_guides[cid] = entries

    sources_used = [
        "SQLite Telemetry Archive (ESP32 + Simulator)",
        "Risk Engine (rules_v1 — 16 Disease Profiles)",
        "Disease Management Knowledge Base",
        "FAO-56 Irrigation Module",
    ]
    if snapshot["weather_current"]["temperature_c"] is not None or historical_weather.get("total_records", 0) > 0:
        sources_used.append("Open-Meteo Weather & Forecast API")
    if historical_alerts["returned_count"] > 0 or snapshot["recent_alerts"]:
        sources_used.append("Persisted Threshold Alerts")

    data_classifications = [
        "measured (ESP32 BMP280/BH1750/HW-103/water_level)",
        "simulated (soil_moisture_pct)",
        "external_weather (Open-Meteo)",
        "calculated (VPD estimate, ET0/ETc, disease suitability scores)",
    ]

    assumptions_and_missing = list(snapshot["crop_health"]["missing_inputs"])
    if not settings.water_level_calibrated:
        assumptions_and_missing.append("Water-level % is uncalibrated (raw ADC ratio).")
    if historical_risk and historical_risk.get("persisted_record_count", 0) == 0:
        assumptions_and_missing.append(
            "No persisted historical risk_assessments snapshots exist in the requested window; "
            "only actual stored telemetry and weather archives are summarized for past dates."
        )
    if all(v.get("count", 0) == 0 for v in historical_telemetry["sensors"].values()):
        assumptions_and_missing.append(
            f"No sensor readings were found in the database for window {window_label} ({_iso_utc(start_dt)} to {_iso_utc(end_dt)})."
        )

    return {
        "snapshot": snapshot,
        "analysis_window": {
            "label": window_label,
            "from_utc": _iso_utc(start_dt),
            "to_utc": _iso_utc(end_dt),
        },
        "historical_telemetry": historical_telemetry,
        "period_comparison": period_comparison,
        "historical_weather": historical_weather,
        "historical_alerts": historical_alerts,
        "historical_risk": historical_risk,
        "disease_management_guides": disease_management_guides,
        "stage_kc_reference": stage_kc_table,
        "transparency": {
            "sources_used": sources_used,
            "time_period": f"{_iso_utc(start_dt)} to {_iso_utc(end_dt)} ({window_label})",
            "data_classifications": data_classifications,
            "assumptions_and_missing": assumptions_and_missing,
        },
    }
