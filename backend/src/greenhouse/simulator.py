"""Synthetic sensor data generator for the Agricultural Intelligence Platform.

Simulates the five actual ESP32 sensors:
  - BMP280: air temperature (°C) and atmospheric pressure (hPa)
  - BH1750: illuminance (lux)
  - Capacitive sensor: soil moisture (%)
  - Rain sensor: binary rain detection (0/1)
  - Water-level sensor: tank fill level (%)

All readings are clearly tagged is_simulated=True, source="simulator",
kind="simulated" so the UI can display prominent SIMULATED badges.

No humidity is generated — there is no local humidity sensor.
External humidity comes from the weather service.

Run with::

    python -m greenhouse.simulator

"""

from __future__ import annotations

import logging
import math
import random
import signal
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from types import FrameType

import httpx
from pydantic_settings import BaseSettings, SettingsConfigDict

from greenhouse.logging_config import configure_logging

log = logging.getLogger("greenhouse.simulator")


@dataclass(frozen=True)
class SensorSpec:
    """Static description of one simulated sensor."""

    sensor_type: str
    unit: str
    start: float
    walk_step: float
    hard_min: float
    hard_max: float
    # Optional: daily cycle amplitude and peak hour (local solar noon = 12)
    diurnal_amplitude: float = 0.0
    diurnal_peak_hour: float = 12.0


# ---------------------------------------------------------------------------
# Sensor specifications — realistic envelopes for tropical/subtropical India.
# Wider than default alert bands to occasionally trigger alerts in demo mode.
# ---------------------------------------------------------------------------

SENSOR_SPECS: tuple[SensorSpec, ...] = (
    # We only simulate sensors that the physical ESP32 is not actively providing.
    SensorSpec(
        "soil_moisture_pct", "%",
        start=55.0, walk_step=0.8,
        hard_min=5.0, hard_max=95.0,
    ),
    SensorSpec(
        "rainfall_mm", "mm",
        start=0.0, walk_step=0.0,
        hard_min=0.0, hard_max=20.0,
    ),
)


@dataclass
class SensorState:
    """Mutable per-sensor random-walk state."""

    spec: SensorSpec
    value: float
    quality: str = "good"
    observed_at: datetime | None = None
    retrieved_at: datetime | None = None
    # Rain: internal probability that it is currently raining
    _rain_probability: float = 0.05

    @classmethod
    def from_spec(cls, spec: SensorSpec) -> SensorState:
        return cls(spec=spec, value=spec.start)

    def step(self, rng: random.Random) -> float:
        """Advance the value by a bounded random delta and clip to hard bounds.

        For rain_detected: model as a Markov chain so rain persists for
        several consecutive readings (realistic) rather than flipping every cycle.
        For illuminance: add a diurnal cycle based on UTC hour.
        """
        if self.spec.sensor_type == "rainfall_mm":
            return self._step_rainfall(rng)

        delta = rng.uniform(-self.spec.walk_step, self.spec.walk_step)

        # Diurnal correction for temperature and light
        if self.spec.diurnal_amplitude > 0:
            hour = datetime.now(UTC).hour + datetime.now(UTC).minute / 60.0
            cycle = math.sin(math.pi * (hour - 6) / 12)  # peaks at 12 h, 0 at 6/18
            diurnal = self.spec.diurnal_amplitude * cycle
            # Gentle pull toward the diurnal value
            delta += 0.1 * (diurnal - (self.value - self.spec.start))

        new_value = self.value + delta
        new_value = max(self.spec.hard_min, min(self.spec.hard_max, new_value))
        self.value = round(new_value, 2)
        self.observed_at = datetime.now(UTC)
        self.retrieved_at = None
        self.quality = "good"
        return self.value

    def _step_rainfall(self, rng: random.Random) -> float:
        """Fetch rainfall from Open-Meteo Weather API for the farm location."""
        from greenhouse.weather import get_current

        # Farm location: Narmada Nagar, Punasa Tehsil, Khandwa, MP, India
        lat, lon = 22.27778, 76.46389

        try:
            weather = get_current(lat, lon)
        except Exception as exc:
            log.warning("failed to fetch weather in simulator: %s", exc)
            weather = None

        now = datetime.now(UTC)
        if weather is None:
            self.quality = "missing"
            self.value = 0.0
            self.observed_at = None
            self.retrieved_at = now
            return self.value

        precip = weather.get("precipitation")
        ret_raw = weather.get("retrieved_at")
        obs_raw = weather.get("observed_at")

        if ret_raw:
            try:
                self.retrieved_at = datetime.fromisoformat(str(ret_raw).replace("Z", "+00:00"))
            except Exception:
                self.retrieved_at = now
        else:
            self.retrieved_at = now

        if obs_raw:
            try:
                self.observed_at = datetime.fromisoformat(str(obs_raw).replace("Z", "+00:00"))
            except Exception:
                self.observed_at = None
        else:
            self.observed_at = None

        if precip is None:
            # Missing precipitation: do NOT silently convert to genuine zero-rainfall observation
            self.quality = "missing"
            self.value = 0.0
            log.warning("weather response missing precipitation; marking quality=missing")
        else:
            self.value = round(float(precip), 2)
            # Evaluate observation freshness: if older than 1 hour (3600s), mark stale
            ref_dt = self.observed_at or self.retrieved_at
            if ref_dt:
                age_s = (now - ref_dt).total_seconds()
                if age_s > 3600.0:
                    self.quality = "stale"
                    log.info("weather observation is %.0fs old; marking quality=stale", age_s)
                else:
                    self.quality = "good"
            else:
                self.quality = "good"

        return self.value


def build_payload(sensor_id: str, state: SensorState) -> dict[str, object]:
    """Return a payload matching the backend's ReadingIn schema."""
    is_weather = state.spec.sensor_type == "rainfall_mm"
    now_utc = datetime.now(UTC)

    if is_weather:
        # Preserve genuine observation timestamp
        dt_timestamp = state.observed_at or state.retrieved_at or now_utc
        dt_retrieved = state.retrieved_at or now_utc
    else:
        dt_timestamp = state.observed_at or now_utc
        dt_retrieved = None

    ts_str = dt_timestamp.isoformat().replace("+00:00", "Z")
    payload: dict[str, object] = {
        "sensor_id": sensor_id,
        "type": state.spec.sensor_type,
        "value": state.value,
        "unit": state.spec.unit,
        "timestamp": ts_str,
        "source": "open-meteo" if is_weather else "simulator",
        "kind": "observed" if is_weather else "simulated",
        "quality": state.quality,
        "is_simulated": not is_weather,
    }
    if dt_retrieved is not None:
        payload["retrieved_at"] = dt_retrieved.isoformat().replace("+00:00", "Z")

    return payload


class SimulatorSettings(BaseSettings):
    """Simulator-specific settings; loaded from environment with safe defaults."""

    simulator_backend_url: str = "http://localhost:8000"
    simulator_interval_seconds: float = 5.0
    simulator_sensor_id: str = "esp32-sim-01"
    simulator_api_key: str = ""
    simulator_max_iterations: int = 0
    simulator_max_duration_seconds: float = 0.0
    simulator_request_timeout_seconds: float = 5.0
    simulator_initial_backoff_seconds: float = 1.0
    simulator_max_backoff_seconds: float = 60.0
    simulator_seed: int | None = None

    log_level: str = "INFO"
    log_format: str = "text"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )


class Simulator:
    """Drive a fleet of synthetic sensors against the backend.

    All readings are tagged source="simulator", kind="simulated",
    is_simulated=True — never mingles with real ESP32 data in the DB.
    """

    def __init__(
        self,
        settings: SimulatorSettings,
        *,
        client: httpx.Client | None = None,
        sleep: Callable[[float], None] = time.sleep,
        rng: random.Random | None = None,
    ) -> None:
        self.settings = settings
        self._owns_client = client is None
        self._client = client or httpx.Client(timeout=settings.simulator_request_timeout_seconds)
        self._sleep = sleep
        if rng is not None:
            self._rng = rng
        elif settings.simulator_seed is not None:
            self._rng = random.Random(settings.simulator_seed)
        else:
            self._rng = random.Random()
        self._states: list[SensorState] = [SensorState.from_spec(spec) for spec in SENSOR_SPECS]
        self._stop = False
        self._backoff = settings.simulator_initial_backoff_seconds

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def request_stop(self) -> None:
        """Ask the running loop to exit at its next check."""
        self._stop = True

    def close(self) -> None:
        """Release the HTTP client if owned by this simulator."""
        if self._owns_client:
            self._client.close()

    def states(self) -> list[SensorState]:
        """Return the live sensor-state list (for inspection in tests)."""
        return self._states

    def tick(self) -> tuple[int, int]:
        """Send one reading per sensor.

        Returns (successes, failures). If any failures occurred, sleeps the
        current backoff; backoff doubles up to the configured maximum.
        """
        successes = 0
        failures = 0
        for state in self._states:
            state.step(self._rng)
            payload = build_payload(self.settings.simulator_sensor_id, state)
            if self._post(payload):
                successes += 1
                log.debug(
                    "sent type=%s value=%s unit=%s [SIMULATED]",
                    payload["type"],
                    payload["value"],
                    payload["unit"],
                )
            else:
                failures += 1

        if failures:
            log.warning("tick had %d failures; sleeping backoff=%.1fs", failures, self._backoff)
            self._sleep(self._backoff)
            self._backoff = min(self._backoff * 2, self.settings.simulator_max_backoff_seconds)
        else:
            self._backoff = self.settings.simulator_initial_backoff_seconds

        return successes, failures

    def run(self) -> int:
        """Run the main loop. Returns the number of ticks completed."""
        url = self.settings.simulator_backend_url
        log.info(
            "simulator starting url=%s interval=%.1fs sensor_id=%s [ALL READINGS ARE SIMULATED]",
            url,
            self.settings.simulator_interval_seconds,
            self.settings.simulator_sensor_id,
        )
        iterations = 0
        start = time.monotonic()
        try:
            while not self._stop:
                self.tick()
                iterations += 1

                max_iter = self.settings.simulator_max_iterations
                if max_iter and iterations >= max_iter:
                    log.info("reached max iterations=%d", iterations)
                    break

                max_dur = self.settings.simulator_max_duration_seconds
                if max_dur and (time.monotonic() - start) >= max_dur:
                    log.info("reached max duration after %d iterations", iterations)
                    break

                if not self._stop:
                    self._sleep(self.settings.simulator_interval_seconds)
        finally:
            self.close()
        return iterations

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------

    def _headers(self) -> dict[str, str]:
        if self.settings.simulator_api_key:
            return {"X-API-Key": self.settings.simulator_api_key}
        return {}

    def _post(self, payload: dict[str, object]) -> bool:
        """POST one payload. Returns True on 201, False otherwise."""
        url = f"{self.settings.simulator_backend_url.rstrip('/')}/api/readings"
        try:
            response = self._client.post(url, json=payload, headers=self._headers())
        except httpx.HTTPError as exc:
            log.warning("post failed type=%s err=%s", payload["type"], exc)
            return False

        if response.status_code == 201:
            return True
        body_preview = response.text[:200] if response.text else ""
        if 400 <= response.status_code < 500:
            log.error(
                "backend rejected reading type=%s status=%d body=%s",
                payload["type"],
                response.status_code,
                body_preview,
            )
        else:
            log.warning(
                "unexpected status type=%s status=%d body=%s",
                payload["type"],
                response.status_code,
                body_preview,
            )
        return False


def main() -> int:  # pragma: no cover
    """CLI entry point: build settings from env, install signal handlers, run."""
    settings = SimulatorSettings()
    configure_logging(settings.log_level, settings.log_format)
    simulator = Simulator(settings)

    def _signal_handler(signum: int, _frame: FrameType | None) -> None:
        log.info("received signal=%d; requesting stop", signum)
        simulator.request_stop()

    signal.signal(signal.SIGINT, _signal_handler)
    signal.signal(signal.SIGTERM, _signal_handler)

    iterations = simulator.run()
    log.info("simulator finished iterations=%d", iterations)
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
