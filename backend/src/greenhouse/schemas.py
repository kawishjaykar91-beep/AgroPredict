"""Pydantic v2 request/response schemas.

Keep in sync with:
  - backend/src/greenhouse/models.py  (ORM models)
  - frontend/src/types/api.ts         (TypeScript mirror)

Sensor taxonomy matches the actual ESP32 DevKit V1 hardware:
  BMP280 (temperature + pressure), BH1750 (light),
  capacitive soil-moisture, rain sensor, water-level sensor.

IMPORTANT: There is NO local humidity sensor. Humidity is external only.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_serializer, field_validator, model_validator

# ---------------------------------------------------------------------------
# Sensor taxonomy — matches the physical sensors on the ESP32 DevKit V1.
# NO humidity type: the hardware has NO local humidity sensor.
# External humidity comes from the weather service (different table/endpoint).
# ---------------------------------------------------------------------------

SensorType = Literal[
    "air_temperature_c",    # BMP280 — board-level temp (may read warm vs. ambient)
    "pressure_hpa",         # BMP280 — atmospheric pressure
    "illuminance_lux",      # BH1750 — light intensity
    "soil_moisture_pct",    # Capacitive sensor — calibrated 0-100 %
    "rain_detected",        # Rain sensor — binary 0/1 (0=dry, 1=rain)
    "water_level_pct",      # Water-level sensor — calibrated 0-100 %
    "rainfall_mm",          # Simulated rainfall in mm
    "rain_raw",             # Rain sensor — raw ADC reading
    "water_level_raw",      # Water-level sensor — raw ADC reading
]

# Source of a reading — determines provenance
ReadingSource = Literal["esp32", "simulator", "open-meteo", "nasa-power", "manual"]

# Kind of a reading — what it represents
ReadingKind = Literal["measured", "simulated", "observed", "forecast", "estimated"]

# Data-quality indicator
ReadingQuality = Literal["good", "uncertain", "stale", "missing"]

# Sensor measurement provenance status
SensorMeasurementStatus = Literal["available", "unrecorded_mcu_clock", "clock_skew_detected", "not_applicable"]

ActuatorId = Literal["fan", "pump", "light"]
Severity = Literal["warning", "critical"]
ActuatorStateLiteral = Literal["on", "off"]

CropId = Literal["rice", "wheat", "maize", "sugarcane"]

RiskLevel = Literal["low", "moderate", "high", "very_high", "insufficient_data"]


def _normalize_to_naive_utc(value: datetime) -> datetime:
    """Convert any datetime to naive UTC (the project's storage convention)."""
    if value.tzinfo is not None:
        value = value.astimezone(UTC).replace(tzinfo=None)
    return value


# ---------------------------------------------------------------------------
# Readings — ingest + history
# ---------------------------------------------------------------------------


class ReadingIn(BaseModel):
    """Payload accepted by POST /api/readings (from ESP32 or simulator)."""

    sensor_id: str = Field(min_length=1, max_length=64)
    type: SensorType
    value: float
    unit: str = Field(min_length=0, max_length=16)
    timestamp: datetime | None = None
    retrieved_at: datetime | None = None
    source: ReadingSource = "esp32"
    kind: ReadingKind = "measured"
    quality: ReadingQuality = "good"
    is_simulated: bool = False
    owner_id: int | None = None
    ingested_at: datetime | None = None
    sensor_measurement_time: datetime | None = None
    sensor_measurement_status: SensorMeasurementStatus | None = None

    @field_validator("timestamp", "retrieved_at")
    @classmethod
    def _normalize_and_validate_timestamp(cls, value: datetime | None) -> datetime | None:
        if value is None:
            return value
        value = _normalize_to_naive_utc(value)
        now_utc_naive = datetime.now(UTC).replace(tzinfo=None)
        if value > now_utc_naive + timedelta(minutes=5):
            raise ValueError("timestamp must not be more than 5 minutes in the future")
        return value

    @field_validator("ingested_at", "sensor_measurement_time")
    @classmethod
    def _validate_provenance_timestamps(cls, value: datetime | None) -> datetime | None:
        if value is None:
            return value
        if value.tzinfo is None:
            value = value.replace(tzinfo=UTC)
        return value


class ReadingOut(BaseModel):
    """Reading returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    sensor_id: str
    type: SensorType
    value: float
    unit: str
    timestamp: datetime
    created_at: datetime
    retrieved_at: datetime | None = None
    source: ReadingSource
    kind: ReadingKind
    quality: ReadingQuality
    is_simulated: bool
    owner_id: int | None = None
    ingested_at: datetime | None = None
    sensor_measurement_time: datetime | None = None
    sensor_measurement_status: SensorMeasurementStatus | None = None

    @field_serializer("timestamp", "created_at", "retrieved_at", "ingested_at", "sensor_measurement_time")
    def _serialize_datetime(self, dt: datetime | None) -> str | None:
        if dt is None:
            return None
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=UTC)
        return dt.isoformat().replace("+00:00", "Z")


# ---------------------------------------------------------------------------
# Weather observations (external) — stored separately from local readings
# ---------------------------------------------------------------------------


class WeatherObservationOut(BaseModel):
    """A single external weather data point."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    provider: str           # "open-meteo", "nasa-power"
    obs_type: str           # "temperature_2m", "relative_humidity_2m", etc.
    value: float
    unit: str
    observed_at: datetime   # when the weather event occurred
    retrieved_at: datetime  # when we fetched it
    kind: ReadingKind       # "observed" or "forecast"
    latitude: float
    longitude: float

    @field_serializer("observed_at", "retrieved_at")
    def _serialize_datetime(self, dt: datetime) -> str:
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=UTC)
        return dt.isoformat().replace("+00:00", "Z")


class WeatherForecastHourOut(BaseModel):
    """One hour of forecast data returned to the UI."""

    time: datetime
    temperature_2m: float | None = None
    relative_humidity_2m: float | None = None
    precipitation: float | None = None
    wind_speed_10m: float | None = None
    cloud_cover: float | None = None
    weather_code: int | None = None

    @field_serializer("time")
    def _serialize_datetime(self, dt: datetime) -> str:
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=UTC)
        return dt.isoformat().replace("+00:00", "Z")


class WeatherCurrentOut(BaseModel):
    """Current conditions from external provider."""

    provider: str
    observed_at: datetime | None = None
    retrieved_at: datetime
    latitude: float
    longitude: float
    temperature_2m: float | None = None
    relative_humidity_2m: float | None = None
    precipitation: float | None = None
    wind_speed_10m: float | None = None
    cloud_cover: float | None = None
    weather_code: int | None = None
    age_seconds: float | None = None

    @field_serializer("observed_at", "retrieved_at")
    def _serialize_datetime(self, dt: datetime | None) -> str | None:
        if dt is None:
            return None
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=UTC)
        return dt.isoformat().replace("+00:00", "Z")


# ---------------------------------------------------------------------------
# Thresholds
# ---------------------------------------------------------------------------


class ThresholdIn(BaseModel):
    """Payload accepted by PUT /api/thresholds/{type}."""

    min_value: float
    max_value: float

    @model_validator(mode="after")
    def _check_bounds(self) -> ThresholdIn:
        if self.min_value >= self.max_value:
            raise ValueError("min_value must be strictly less than max_value")
        return self


class ThresholdOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    type: SensorType
    min_value: float
    max_value: float
    updated_at: datetime


# ---------------------------------------------------------------------------
# Alerts
# ---------------------------------------------------------------------------


class AlertOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    type: str
    value: float
    threshold_min: float
    threshold_max: float
    severity: Severity
    message: str
    created_at: datetime
    owner_id: int | None = None
    is_demo: bool = False


# ---------------------------------------------------------------------------
# Actuators
# ---------------------------------------------------------------------------


class ActuatorIn(BaseModel):
    state: ActuatorStateLiteral


class ActuatorOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: ActuatorId
    name: str
    state: ActuatorStateLiteral
    updated_at: datetime


# ---------------------------------------------------------------------------
# Crop profiles
# ---------------------------------------------------------------------------


class CropProfileOut(BaseModel):
    """Static crop profile information."""

    id: CropId
    name: str
    scientific_name: str
    description: str
    growth_stages: list[str]
    optimal_temp_min: float
    optimal_temp_max: float
    optimal_soil_moisture_min: float
    optimal_soil_moisture_max: float
    water_sensitive: bool
    diseases_monitored: list[str]


# ---------------------------------------------------------------------------
# Risk assessment
# ---------------------------------------------------------------------------


class RiskFactor(BaseModel):
    """A single contributing factor in a risk assessment."""

    name: str
    value: float | str | None
    unit: str | None = None
    contribution: str   # "favorable" | "unfavorable" | "neutral" | "missing"
    detail: str
    source: str | None = None


class DiseaseSolutionItemOut(BaseModel):
    """One documented management practice or solution option."""

    title: str
    description: str
    cost_category: Literal["low", "moderate", "high"]
    expected_benefit: str
    limitations: str
    timing: Literal["preventive", "scouting_and_intervention", "curative_support"]
    suitable_stages: list[str]
    reference_source: str


class DiseaseSolutionCategoriesOut(BaseModel):
    """Four solution tiers for disease management."""

    low_cost: list[DiseaseSolutionItemOut]
    organic_biological: list[DiseaseSolutionItemOut]
    chemical: list[DiseaseSolutionItemOut]
    advanced_professional: list[DiseaseSolutionItemOut]


class DiseaseManagementOut(BaseModel):
    """Structured disease management guide and solution tiers."""

    disease: str
    crop: CropId
    pathogen: str
    overview: str
    favorable_conditions: str
    scouting_symptoms: list[str]
    preventive_management: str
    recommended_approaches: str
    when_to_investigate: str
    solutions: DiseaseSolutionCategoriesOut
    uncertainty_disclosure: str


class DiseaseRiskOut(BaseModel):
    """Risk assessment for one disease."""

    disease: str
    crop: CropId
    risk_level: RiskLevel
    confidence: str  # "high" | "medium" | "low" | "insufficient_data"
    factors: list[RiskFactor]
    limitations: list[str]
    recommendation: str
    assessed_at: datetime
    engine: str = "rules_v1"
    horizon: str = "current"  # "current" | "24h" | "48h" | "72h"
    suitability_score: float | None = None  # 0.0 to 100.0% suitability
    management: DiseaseManagementOut | None = None


class DataProvenance(BaseModel):
    sensor_type: str
    source: str
    is_simulated: bool
    quality: str
    timestamp: datetime | None
    age_seconds: float | None


class HistoricalTrend(BaseModel):
    sensor_type: str
    trend: Literal["rising", "falling", "stable", "insufficient_evidence"]
    delta: float | None
    unit: str | None
    detail: str


class CropRiskSummaryOut(BaseModel):
    """Full risk summary for one crop."""

    crop: CropId
    crop_name: str
    assessed_at: datetime
    overall_risk: RiskLevel
    diseases: list[DiseaseRiskOut]
    irrigation_advice: str
    water_stress: str  # "none" | "mild" | "moderate" | "severe"
    heat_stress: str = "optimal"  # "optimal" | "mild_heat_stress" | "severe_heat_stress" | "lethal_heat_shock" | "cold_stress" | "frost_risk"
    heat_stress_detail: str | None = None
    vpd_kpa: float | None = None
    vpd_status: str | None = None
    vpd_detail: str | None = None
    vpd_source: str | None = None
    vpd_temp_c: float | None = None
    vpd_temp_source: str | None = None
    vpd_rh_pct: float | None = None
    vpd_rh_source: str | None = None
    microclimate_delta_c: float | None = None
    data_freshness: str
    missing_inputs: list[str]
    data_provenance: list[DataProvenance] = []
    provenance_summary: str = "unknown"
    historical_trends: list[HistoricalTrend] = []
    scenario_assumptions: list[str] = []


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------


class LoginIn(BaseModel):
    """Payload accepted by POST /api/auth/login."""

    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=255)


class TokenOut(BaseModel):
    """Access token returned on successful login."""

    access_token: str
    token_type: Literal["bearer"] = "bearer"
    role: Literal["viewer", "operator"]
    username: str
    api_key: str | None = None


class RegisterIn(BaseModel):
    """Payload accepted by POST /api/auth/register."""

    username: str = Field(min_length=3, max_length=64)
    password: str = Field(min_length=8, max_length=128)
    full_name: str | None = Field(default=None, max_length=128)
    email: str | None = Field(default=None, max_length=128)
    # Role is strictly ignored/prevented from being set by client
    role: str | None = None

    @field_validator("username")
    @classmethod
    def _validate_username(cls, value: str) -> str:
        val = value.strip()
        if len(val) < 3:
            raise ValueError("username must be at least 3 characters long")
        if not re.match(r"^[a-zA-Z0-9_\-]+$", val):
            raise ValueError("username must contain only letters, numbers, underscores, and hyphens")
        return val

    @field_validator("email")
    @classmethod
    def _validate_email(cls, value: str | None) -> str | None:
        if value is None:
            return None
        val = value.strip().lower()
        if not val:
            return None
        if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", val):
            raise ValueError("invalid email address format")
        return val

    @field_validator("full_name")
    @classmethod
    def _validate_full_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        val = value.strip()
        return val if val else None


class RegisterOut(BaseModel):
    """Response returned on successful user registration."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    role: Literal["viewer", "operator"]
    full_name: str | None = None
    email: str | None = None
    api_key: str | None = None
    created_at: datetime
    message: str = "User account created successfully"

    @field_serializer("created_at")
    def _serialize_datetime(self, dt: datetime) -> str:
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=UTC)
        return dt.isoformat().replace("+00:00", "Z")


class UserOut(BaseModel):
    """User profile information including device pairing key."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    role: Literal["viewer", "operator"]
    full_name: str | None = None
    email: str | None = None
    api_key: str | None = None
    created_at: datetime

    @field_serializer("created_at")
    def _serialize_datetime(self, dt: datetime) -> str:
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=UTC)
        return dt.isoformat().replace("+00:00", "Z")


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------


class HealthOut(BaseModel):
    status: Literal["ok"]
    version: str
    uptime_seconds: float
    demo_mode: bool = False
    simulator_active: bool = False
    serial: SerialStatusOut | None = None


# ---------------------------------------------------------------------------
# Serial Bridge Status
# ---------------------------------------------------------------------------


class SerialStatusOut(BaseModel):
    """Runtime status of the ESP32 USB serial bridge."""

    enabled: bool
    port: str
    baud_rate: int
    connected: bool
    status: Literal["connected", "disconnected", "port_busy", "reconnecting", "disabled"]
    error: str | None = None
    last_reading_time: datetime | None = None
    readings_count: int = 0

    @field_serializer("last_reading_time")
    def _serialize_datetime(self, dt: datetime | None) -> str | None:
        if dt is None:
            return None
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=UTC)
        return dt.isoformat().replace("+00:00", "Z")


# ---------------------------------------------------------------------------
# Irrigation & Evapotranspiration
# ---------------------------------------------------------------------------


class DailyIrrigationForecast(BaseModel):
    date: str
    et0_mm: float
    kc: float
    etc_mm: float
    precipitation_mm: float
    effective_precip_mm: float
    net_water_demand_mm: float


class IrrigationAdvisoryOut(BaseModel):
    """Actionable irrigation intelligence combining FAO-56 ETc and local sensor data."""

    crop_id: str
    crop_name: str
    growth_stage: str
    kc: float
    et0_today_mm: float
    etc_today_mm: float
    precipitation_today_mm: float
    net_water_demand_today_mm: float
    forecast_et0_3day_mm: float
    forecast_etc_3day_mm: float
    forecast_net_water_demand_3day_mm: float
    et0_source: str = "open-meteo-fao56"
    soil_moisture_pct: float | None = None
    soil_moisture_timestamp: str | None = None
    soil_moisture_source: str = "unavailable"
    optimal_soil_moisture_min: float
    optimal_soil_moisture_max: float
    moisture_status: Literal["optimal", "mild_deficit", "severe_deficit", "saturated", "unavailable"]
    moisture_detail: str
    irrigation_recommended: bool
    urgency: Literal["none", "low", "medium", "high"]
    advisory_message: str
    forecast_days: list[DailyIrrigationForecast] = []
    citations: str
    scientific_notes: str


# ---------------------------------------------------------------------------
# AI Insights & Chatbot (Phases 2 & 3)
# ---------------------------------------------------------------------------

ApprovedGeminiModel = Literal["gemini-3.8-flash", "gemini-3.5-flash-lite"]


class AiModelUsageInfoOut(BaseModel):
    id: str
    display_name: str
    badge: str
    intended_for: str
    usage_today: int
    quota_errors_today: int
    last_quota_error_at: str | None = None
    usage_note: str


class AiProviderStatusOut(BaseModel):
    provider: str
    model: str
    available: bool
    reason: str | None = None
    approved_models: list[AiModelUsageInfoOut] = []
    quota_disclaimer: str = (
        "Counts reflect application-tracked requests sent today (UTC). "
        "Official Google Gemini quota limits vary by account/API key and are not queried directly."
    )


class AiInsightsRequestIn(BaseModel):
    crop_id: CropId | None = None
    growth_stage: str | None = Field(default=None, max_length=64)
    field_id: str = Field(default="default", max_length=64)
    focus: Literal["all", "environment", "crop_health", "forecast", "water_management"] = "all"
    model: ApprovedGeminiModel | None = None


class AiInsightsOut(BaseModel):
    status: Literal["generated", "unavailable", "error"]
    ai_available: bool
    provider: str
    model: str
    error: str | None = None
    error_code: str | None = None
    crop_id: str
    growth_stage: str
    focus: str
    generated_at: str
    environmental_insight: str | None = None
    crop_health_insight: str | None = None
    forecast_insight: str | None = None
    water_management_insight: str | None = None
    key_takeaways: list[str] = []
    deterministic_facts: list[str] = []
    data_provenance_notes: list[str] = []
    missing_or_stale_warnings: list[str] = []


class AiConversationCreateIn(BaseModel):
    title: str | None = Field(default=None, max_length=200)
    crop_id: CropId = "wheat"
    growth_stage: str = Field(default="vegetative", max_length=64)
    field_id: str = Field(default="default", max_length=64)


class AiConversationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    crop_id: str
    growth_stage: str
    field_id: str
    created_at: datetime
    updated_at: datetime

    @field_serializer("created_at", "updated_at")
    def _serialize_datetime(self, dt: datetime) -> str:
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=UTC)
        return dt.isoformat().replace("+00:00", "Z")


class AiChatTransparencyOut(BaseModel):
    sources_used: list[str] = []
    time_period: str = ""
    data_classifications: list[str] = []
    assumptions_and_missing: list[str] = []
    ai_available: bool = False
    ai_status: str = "unavailable"
    provider: str = "none"
    model: str = ""
    model_display_name: str = ""
    error: str | None = None
    error_code: str | None = None


class AiMessageOut(BaseModel):
    id: int
    conversation_id: int
    role: Literal["user", "assistant"]
    content: str
    transparency: AiChatTransparencyOut | None = None
    created_at: datetime

    @field_serializer("created_at")
    def _serialize_datetime(self, dt: datetime) -> str:
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=UTC)
        return dt.isoformat().replace("+00:00", "Z")


class AiConversationDetailOut(BaseModel):
    conversation: AiConversationOut
    messages: list[AiMessageOut]


class AiChatMessageIn(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    model: ApprovedGeminiModel | None = None
    crop_id: CropId | None = None
    growth_stage: str | None = Field(default=None, max_length=64)
    from_date: datetime | None = None
    to_date: datetime | None = None


class AiChatTurnOut(BaseModel):
    conversation: AiConversationOut
    user_message: AiMessageOut
    assistant_message: AiMessageOut
