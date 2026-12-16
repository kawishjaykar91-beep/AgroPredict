"""Open-Meteo weather provider — independent implementation.

Open-Meteo API is used under their free, non-commercial terms.
See: https://open-meteo.com/en/terms

This module provides:
  - Current weather conditions (latest hourly observation)
  - 7-day hourly forecast
  - Historical weather (archive API, up to 5 years)

No API key required for Open-Meteo free tier.

Data freshness: updated hourly. Cache TTL: 15 minutes for forecasts,
1 hour for historical data.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx

log = logging.getLogger(__name__)

OPEN_METEO_BASE = "https://api.open-meteo.com/v1"
OPEN_METEO_ARCHIVE_BASE = "https://archive-api.open-meteo.com/v1"

# Variables we request from Open-Meteo
FORECAST_HOURLY_VARS = [
    "temperature_2m",
    "relative_humidity_2m",
    "precipitation",
    "wind_speed_10m",
    "cloud_cover",
    "weather_code",
]

FORECAST_DAILY_VARS = [
    "et0_fao_evapotranspiration",
    "precipitation_sum",
    "temperature_2m_max",
    "temperature_2m_min",
    "wind_speed_10m_max",
    "shortwave_radiation_sum",
]

CURRENT_VARS = [
    "temperature_2m",
    "relative_humidity_2m",
    "precipitation",
    "wind_speed_10m",
    "cloud_cover",
    "weather_code",
]

# WMO Weather interpretation codes (subset)
WMO_DESCRIPTIONS: dict[int, str] = {
    0: "Clear sky",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Fog",
    51: "Light drizzle",
    53: "Moderate drizzle",
    61: "Slight rain",
    63: "Moderate rain",
    65: "Heavy rain",
    80: "Slight rain showers",
    81: "Moderate rain showers",
    82: "Violent rain showers",
    95: "Thunderstorm",
    96: "Thunderstorm with slight hail",
    99: "Thunderstorm with heavy hail",
}


@dataclass
class WeatherCache:
    """Simple in-memory TTL cache for weather API responses."""

    _entries: dict[str, tuple[datetime, Any]] = field(default_factory=dict)

    def get(self, key: str, ttl_seconds: float) -> Any | None:
        if key not in self._entries:
            return None
        ts, val = self._entries[key]
        if (datetime.now(UTC) - ts).total_seconds() > ttl_seconds:
            del self._entries[key]
            return None
        return val

    def set(self, key: str, value: Any) -> None:
        self._entries[key] = (datetime.now(UTC), value)

    def clear(self) -> None:
        self._entries.clear()


# Module-level cache — shared across all requests in one process
_cache = WeatherCache()

# Current conditions TTL: 15 minutes
CURRENT_TTL = 900
# Forecast TTL: 15 minutes
FORECAST_TTL = 900


def _request(url: str, params: dict[str, Any], timeout: float = 15.0) -> dict[str, Any]:
    """Make an HTTP GET request and return parsed JSON.

    Raises httpx.HTTPError on network failure, ValueError on bad response.
    """
    try:
        with httpx.Client(timeout=timeout) as client:
            resp = client.get(url, params=params)
            resp.raise_for_status()
            return resp.json()
    except httpx.HTTPStatusError as exc:
        log.warning("open-meteo HTTP error status=%d url=%s", exc.response.status_code, url)
        raise
    except httpx.HTTPError as exc:
        log.warning("open-meteo network error url=%s err=%s", url, exc)
        raise


def get_current(
    latitude: float, longitude: float, *, bypass_cache: bool = False
) -> dict[str, Any] | None:
    """Fetch current weather conditions.

    Returns a dict with keys matching CURRENT_VARS plus:
      - provider: "open-meteo"
      - observed_at: ISO datetime string (UTC) representing observation time
      - retrieved_at: ISO datetime string (UTC) representing fetch time
      - age_seconds: float age of the observation in seconds (or None)
      - latitude, longitude
      - weather_description: human-readable WMO string

    Returns None on network/API failure — callers should handle gracefully.
    """
    cache_key = f"current:{latitude:.4f}:{longitude:.4f}"
    if not bypass_cache:
        cached = _cache.get(cache_key, CURRENT_TTL)
        if cached is not None:
            log.debug("weather cache hit key=%s", cache_key)
            return cached

    params = {
        "latitude": latitude,
        "longitude": longitude,
        "current": ",".join(CURRENT_VARS),
        "timezone": "UTC",
    }
    try:
        data = _request(f"{OPEN_METEO_BASE}/forecast", params, timeout=5.0)
    except Exception as exc:
        log.warning("open-meteo get_current failed lat=%.3f lon=%.3f: %s", latitude, longitude, exc)
        return None

    current = data.get("current", {}) if isinstance(data, dict) else {}
    obs_time_raw = current.get("time") if isinstance(current, dict) else None
    observed_at_str: str | None = None
    observed_at_dt: datetime | None = None
    if obs_time_raw:
        try:
            dt = datetime.fromisoformat(str(obs_time_raw))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=UTC)
            else:
                dt = dt.astimezone(UTC)
            observed_at_dt = dt
            observed_at_str = dt.isoformat().replace("+00:00", "Z")
        except Exception as exc:
            log.warning("failed to parse open-meteo observation time '%s': %s", obs_time_raw, exc)

    retrieved_dt = datetime.now(UTC)
    retrieved_at_str = retrieved_dt.isoformat().replace("+00:00", "Z")
    age_seconds = (retrieved_dt - observed_at_dt).total_seconds() if observed_at_dt else None

    result: dict[str, Any] = {
        "provider": "open-meteo",
        "observed_at": observed_at_str,
        "retrieved_at": retrieved_at_str,
        "latitude": latitude,
        "longitude": longitude,
        "age_seconds": age_seconds,
    }
    # Extract each variable
    for var in CURRENT_VARS:
        val = current.get(var)
        if var == "precipitation":
            result[var] = float(val) if val is not None else None
        else:
            result[var] = val

    # Human-readable weather description
    wcode = result.get("weather_code")
    if wcode is not None:
        result["weather_description"] = WMO_DESCRIPTIONS.get(int(wcode), f"Code {wcode}")
    else:
        result["weather_description"] = "Unknown"

    _cache.set(cache_key, result)
    log.info(
        "open-meteo current fetched lat=%.3f lon=%.3f temp=%s precip=%s obs=%s",
        latitude,
        longitude,
        result.get("temperature_2m"),
        result.get("precipitation"),
        observed_at_str,
    )
    return result


def get_forecast(
    latitude: float, longitude: float, days: int = 7, *, bypass_cache: bool = False
) -> list[dict[str, Any]] | None:
    """Fetch hourly forecast for the next ``days`` days (max 16).

    Returns a list of hourly dicts, each with keys:
      - time: ISO datetime string (UTC)
      - temperature_2m, relative_humidity_2m, precipitation, wind_speed_10m,
        cloud_cover, weather_code
      - provider: "open-meteo"
      - kind: "forecast"

    Returns None on failure.
    """
    cache_key = f"forecast:{latitude:.4f}:{longitude:.4f}:{days}"
    if not bypass_cache:
        cached = _cache.get(cache_key, FORECAST_TTL)
        if cached is not None:
            return cached

    params = {
        "latitude": latitude,
        "longitude": longitude,
        "hourly": ",".join(FORECAST_HOURLY_VARS),
        "forecast_days": min(days, 16),
        "timezone": "UTC",
    }
    try:
        data = _request(f"{OPEN_METEO_BASE}/forecast", params)
    except Exception:
        return None

    hourly = data.get("hourly", {})
    times = hourly.get("time", [])
    if not times:
        return None

    result: list[dict[str, Any]] = []
    for i, t in enumerate(times):
        row: dict[str, Any] = {
            "time": t,
            "provider": "open-meteo",
            "kind": "forecast",
        }
        for var in FORECAST_HOURLY_VARS:
            vals = hourly.get(var, [])
            row[var] = vals[i] if i < len(vals) else None
        result.append(row)

    _cache.set(cache_key, result)
    log.info(
        "open-meteo forecast fetched lat=%.3f lon=%.3f hours=%d",
        latitude,
        longitude,
        len(result),
    )
    return result


def get_daily_forecast(
    latitude: float, longitude: float, days: int = 7, *, bypass_cache: bool = False
) -> list[dict[str, Any]] | None:
    """Fetch daily agrometeorological forecast for the next ``days`` days (max 16).

    Variables returned per day:
      - date: ISO date string (YYYY-MM-DD)
      - et0_fao_evapotranspiration: FAO-56 Penman-Monteith ET0 (mm/day)
      - precipitation_sum: Daily precipitation sum (mm)
      - temperature_2m_max: Maximum 2m temperature (°C)
      - temperature_2m_min: Minimum 2m temperature (°C)
      - wind_speed_10m_max: Maximum 10m wind speed (km/h)
      - shortwave_radiation_sum: Daily global horizontal solar irradiation (MJ/m²)
      - provider: "open-meteo"

    Returns None on failure.
    """
    cache_key = f"daily_forecast:{latitude:.4f}:{longitude:.4f}:{days}"
    if not bypass_cache:
        cached = _cache.get(cache_key, FORECAST_TTL)
        if cached is not None:
            return cached

    params = {
        "latitude": latitude,
        "longitude": longitude,
        "daily": ",".join(FORECAST_DAILY_VARS),
        "forecast_days": min(days, 16),
        "timezone": "UTC",
    }
    try:
        data = _request(f"{OPEN_METEO_BASE}/forecast", params)
    except Exception as exc:
        log.warning("open-meteo get_daily_forecast failed lat=%.3f lon=%.3f: %s", latitude, longitude, exc)
        return None

    daily = data.get("daily", {}) if isinstance(data, dict) else {}
    times = daily.get("time", [])
    if not times:
        return None

    result: list[dict[str, Any]] = []
    for i, t in enumerate(times):
        row: dict[str, Any] = {
            "date": t,
            "provider": "open-meteo",
            "kind": "forecast_daily",
        }
        for var in FORECAST_DAILY_VARS:
            vals = daily.get(var, [])
            row[var] = vals[i] if i < len(vals) else None
        result.append(row)

    _cache.set(cache_key, result)
    log.info(
        "open-meteo daily forecast fetched lat=%.3f lon=%.3f days=%d",
        latitude,
        longitude,
        len(result),
    )
    return result


def get_historical(
    latitude: float,
    longitude: float,
    start_date: str,  # YYYY-MM-DD
    end_date: str,    # YYYY-MM-DD
) -> list[dict[str, Any]] | None:
    """Fetch historical hourly data from Open-Meteo Archive API.

    Note: Archive data is available from 1940 onwards, updated daily.
    Returns None on failure.
    """
    params = {
        "latitude": latitude,
        "longitude": longitude,
        "hourly": ",".join(FORECAST_HOURLY_VARS),
        "start_date": start_date,
        "end_date": end_date,
        "timezone": "UTC",
    }
    try:
        data = _request(f"{OPEN_METEO_ARCHIVE_BASE}/archive", params)
    except Exception:
        return None

    hourly = data.get("hourly", {})
    times = hourly.get("time", [])
    if not times:
        return None

    result: list[dict[str, Any]] = []
    for i, t in enumerate(times):
        row: dict[str, Any] = {
            "time": t,
            "provider": "open-meteo",
            "kind": "observed",
        }
        for var in FORECAST_HOURLY_VARS:
            vals = hourly.get(var, [])
            row[var] = vals[i] if i < len(vals) else None
        result.append(row)

    return result


def describe_weather_code(code: int | None) -> str:
    """Return a human-readable description for a WMO weather code."""
    if code is None:
        return "Unknown"
    return WMO_DESCRIPTIONS.get(code, f"Weather code {code}")
