"""SQLAlchemy ORM models. All timestamps are naive UTC by convention.

New columns added over the original greenhouse schema:
  Reading: source, kind, quality, is_simulated  (provenance)
  WeatherObservation: external weather/forecast records
  CropConfig: active crop selection per field
  RiskAssessment: persisted risk engine outputs
"""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from greenhouse.db import Base


def utc_now() -> datetime:
    """Return current UTC time as a naive datetime (convention: all UTC)."""
    return datetime.now(UTC).replace(tzinfo=None)


class Reading(Base):
    """One sensor reading from any source (ESP32, simulator, manual)."""

    __tablename__ = "readings"

    id: Mapped[int] = mapped_column(primary_key=True)
    sensor_id: Mapped[str] = mapped_column(String(64), index=True)
    type: Mapped[str] = mapped_column(String(48), index=True)
    value: Mapped[float] = mapped_column(Float)
    unit: Mapped[str] = mapped_column(String(16))
    timestamp: Mapped[datetime] = mapped_column(DateTime, default=utc_now, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)
    retrieved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, default=None)

    # Provenance — every reading must carry these
    source: Mapped[str] = mapped_column(String(32), default="esp32")          # esp32 | simulator | …
    kind: Mapped[str] = mapped_column(String(16), default="measured")         # measured | simulated | …
    quality: Mapped[str] = mapped_column(String(16), default="good")          # good | uncertain | stale
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=False)
    owner_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True, default=None)

    __table_args__ = (Index("ix_readings_type_timestamp", "type", "timestamp"),)


class WeatherObservation(Base):
    """External weather data from Open-Meteo or NASA POWER.

    Kept separate from local sensor readings because:
    - Different source, provenance and uncertainty characteristics.
    - Includes humidity, precipitation etc. that are not locally measured.
    """

    __tablename__ = "weather_observations"

    id: Mapped[int] = mapped_column(primary_key=True)
    provider: Mapped[str] = mapped_column(String(32), index=True)   # "open-meteo" | "nasa-power"
    obs_type: Mapped[str] = mapped_column(String(64), index=True)   # "temperature_2m", "relative_humidity_2m", …
    value: Mapped[float] = mapped_column(Float)
    unit: Mapped[str] = mapped_column(String(16))
    observed_at: Mapped[datetime] = mapped_column(DateTime, index=True)  # when event occurred
    retrieved_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)
    kind: Mapped[str] = mapped_column(String(16))   # "observed" | "forecast"
    latitude: Mapped[float] = mapped_column(Float)
    longitude: Mapped[float] = mapped_column(Float)

    __table_args__ = (Index("ix_weather_type_observed", "obs_type", "observed_at"),)


class Threshold(Base):
    """Per-sensor min/max alerting band."""

    __tablename__ = "thresholds"

    type: Mapped[str] = mapped_column(String(48), primary_key=True)
    min_value: Mapped[float] = mapped_column(Float)
    max_value: Mapped[float] = mapped_column(Float)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now)


class Alert(Base):
    """A persisted threshold-breach event."""

    __tablename__ = "alerts"

    id: Mapped[int] = mapped_column(primary_key=True)
    type: Mapped[str] = mapped_column(String(48), index=True)
    value: Mapped[float] = mapped_column(Float)
    threshold_min: Mapped[float] = mapped_column(Float)
    threshold_max: Mapped[float] = mapped_column(Float)
    severity: Mapped[str] = mapped_column(String(16))   # "warning" | "critical"
    message: Mapped[str] = mapped_column(String(512))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, index=True)
    owner_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True, default=None, index=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0", index=True)


class ActuatorState(Base):
    """Current state of a controllable device (fan, pump, light)."""

    __tablename__ = "actuator_state"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(64))
    state: Mapped[str] = mapped_column(String(8))   # "on" | "off"
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now)


class User(Base):
    """A dashboard account. Role determines read/write access."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(16))   # "viewer" | "operator"
    full_name: Mapped[str | None] = mapped_column(String(128), nullable=True, default=None)
    email: Mapped[str | None] = mapped_column(String(128), unique=True, nullable=True, default=None, index=True)
    api_key: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True, default=None, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now)


class CropConfig(Base):
    """Active crop selection and location for a field."""

    __tablename__ = "crop_config"

    id: Mapped[int] = mapped_column(primary_key=True)
    field_id: Mapped[str] = mapped_column(String(64), unique=True, default="default")
    crop_id: Mapped[str] = mapped_column(String(32), default="rice")    # rice|wheat|maize|sugarcane
    latitude: Mapped[float] = mapped_column(Float, default=20.5937)     # Default: central India
    longitude: Mapped[float] = mapped_column(Float, default=78.9629)
    location_name: Mapped[str] = mapped_column(String(128), default="India (default)")
    growth_stage: Mapped[str] = mapped_column(String(64), default="vegetative")
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now)


class RiskAssessmentRecord(Base):
    """Persisted risk assessment output — one row per disease per run."""

    __tablename__ = "risk_assessments"

    id: Mapped[int] = mapped_column(primary_key=True)
    field_id: Mapped[str] = mapped_column(String(64), index=True, default="default")
    crop_id: Mapped[str] = mapped_column(String(32), index=True)
    disease: Mapped[str] = mapped_column(String(128))
    risk_level: Mapped[str] = mapped_column(String(24))   # low | moderate | high | very_high | insufficient_data
    confidence: Mapped[str] = mapped_column(String(24))
    engine: Mapped[str] = mapped_column(String(32), default="rules_v1")
    horizon: Mapped[str] = mapped_column(String(16), default="current")
    factors_json: Mapped[str] = mapped_column(String(4096), default="{}")
    limitations_json: Mapped[str] = mapped_column(String(1024), default="[]")
    recommendation: Mapped[str] = mapped_column(String(512))
    assessed_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, index=True)

    __table_args__ = (Index("ix_risk_crop_assessed", "crop_id", "assessed_at"),)
