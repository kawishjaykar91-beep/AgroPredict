"""Application configuration loaded from environment variables."""

from __future__ import annotations

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings; populated from environment with safe lab defaults."""

    # Network
    backend_host: str = Field(default="0.0.0.0", validation_alias=AliasChoices("backend_host", "host"))
    backend_port: int = Field(default=8000, validation_alias=AliasChoices("backend_port", "port"))

    # Persistence
    database_url: str = "sqlite:///./data/greenhouse.db"

    # Environment
    environment: str = Field(default="development", validation_alias=AliasChoices("environment", "env", "app_env"))

    # Optional API key for the device/simulator ingest endpoint
    greenhouse_api_key: str = ""

    # CORS — comma-separated origin list (wildcards allowed if credentials=False)
    cors_allowed_origins: str = Field(
        default="http://localhost:5173,http://127.0.0.1:5173",
        validation_alias=AliasChoices("cors_allowed_origins", "cors_origins"),
    )

    # Rate limiting on ingest endpoint
    ingest_rate_limit_per_second: int = 50

    # User auth (JWT). The default secret is fine for local dev only —
    # any real deployment must override it via the environment.
    jwt_secret_key: str = "insecure-dev-secret-change-me-before-deploying"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60
    login_rate_limit_per_second: int = 5

    # Demo accounts seeded on first start (change these for anything but a lab demo)
    seed_operator_username: str = "operator"
    seed_operator_password: str = "operator123"
    seed_viewer_username: str = "viewer"
    seed_viewer_password: str = "viewer123"

    # WebSocket
    max_ws_connections: int = 100

    # Logging
    log_level: str = "INFO"
    log_format: str = "json"  # "json" or "text"

    # USB Serial Telemetry Bridge (ESP32)
    serial_enabled: bool = Field(default=True, validation_alias=AliasChoices("serial_enabled", "esp32_serial_enabled"))
    serial_port: str = Field(default="COM9", validation_alias=AliasChoices("serial_port", "esp32_serial_port", "com_port"))
    serial_baud_rate: int = Field(default=115200, validation_alias=AliasChoices("serial_baud_rate", "baud_rate"))
    serial_station_owner_username: str = Field(
        default="operator",
        validation_alias=AliasChoices("serial_station_owner_username", "serial_owner_username"),
    )
    serial_station_owner_id: int | None = Field(
        default=None,
        validation_alias=AliasChoices("serial_station_owner_id", "serial_owner_id"),
    )

    # Hardware Calibration & Sensor Conversion Thresholds
    # HW-103 Surface Wetness: Dry ~4095 ADC, Wet ~3000 ADC. Threshold <= 3500 indicates wet.
    surface_wetness_adc_threshold: float = Field(
        default=3500.0,
        validation_alias=AliasChoices("surface_wetness_adc_threshold", "rain_adc_threshold"),
    )
    # Water Level Sensor: ADC calibration points for percentage conversion
    water_level_adc_min: float = Field(
        default=0.0,
        validation_alias=AliasChoices("water_level_adc_min", "water_min_adc"),
    )
    water_level_adc_max: float = Field(
        default=3500.0,
        validation_alias=AliasChoices("water_level_adc_max", "water_max_adc"),
    )
    water_level_calibrated: bool = Field(
        default=False,
        validation_alias=AliasChoices("water_level_calibrated"),
    )

    # Background Services
    background_workers_enabled: bool = Field(
        default=True,
        validation_alias=AliasChoices("background_workers_enabled"),
    )
    simulate_faulty_sensors: bool = Field(
        default=True,
        validation_alias=AliasChoices("simulate_faulty_sensors", "soil_simulation_enabled"),
    )
    weather_refresh_interval_seconds: int = Field(
        default=900,
        validation_alias=AliasChoices("weather_refresh_interval_seconds"),
    )

    # AI Intelligence & Chatbot Layer (Optional; backend-only secrets)
    ai_provider: str = Field(
        default="none",
        validation_alias=AliasChoices("ai_provider", "llm_provider"),
    )
    ai_api_key: str = Field(
        default="",
        validation_alias=AliasChoices("ai_api_key", "llm_api_key"),
    )
    ai_model: str = Field(
        default="",
        validation_alias=AliasChoices("ai_model", "llm_model"),
    )
    ai_base_url: str = Field(
        default="",
        validation_alias=AliasChoices("ai_base_url", "llm_base_url", "ollama_base_url"),
    )
    ai_timeout_seconds: float = Field(
        default=60.0,
        validation_alias=AliasChoices("ai_timeout_seconds", "llm_timeout_seconds"),
    )
    ai_max_tokens: int = Field(
        default=2048,
        validation_alias=AliasChoices("ai_max_tokens", "llm_max_tokens"),
    )
    ai_rate_limit_per_minute: int = Field(
        default=20,
        validation_alias=AliasChoices("ai_rate_limit_per_minute"),
    )

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    @property
    def cors_origins_list(self) -> list[str]:
        """Return CORS origins as a clean list with trailing slashes stripped."""
        return [o.strip().rstrip("/") for o in self.cors_allowed_origins.split(",") if o.strip()]

    @property
    def is_production(self) -> bool:
        """True if running in production mode (explicitly configured or on cloud PaaS)."""
        import os

        env = self.environment.strip().lower()
        return env in ("production", "prod") or bool(os.getenv("RENDER"))


def get_settings() -> Settings:
    """Build a Settings instance from the current environment."""
    return Settings()
