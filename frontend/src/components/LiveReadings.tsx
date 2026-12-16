import { useQuery } from "@tanstack/react-query";
import { useEffect, useRef } from "react";
import { api } from "../api/endpoints";
import {
  type Reading,
  type SensorType,
  SENSOR_LABELS,
  SENSOR_UNITS,
} from "../types/api";
import { formatRelativeTime, parseUtcDate } from "../utils/time";

const SENSOR_ICONS: Record<SensorType, string> = {
  air_temperature_c: "thermostat",
  pressure_hpa: "compress",
  illuminance_lux: "wb_sunny",
  soil_moisture_pct: "water_drop",
  rain_detected: "rainy",
  water_level_pct: "waves",
  rainfall_mm: "cloud",
  rain_raw: "rainy",
  water_level_raw: "waves",
};

const SENSOR_SUBTITLES: Record<SensorType, string> = {
  air_temperature_c: "ESP32 DevKit V1 · BMP280 I2C",
  pressure_hpa: "ESP32 DevKit V1 · BMP280 I2C",
  illuminance_lux: "ESP32 DevKit V1 · BH1750 I2C",
  soil_moisture_pct: "Physical probe offline",
  rain_detected: "ESP32 · HW-103 threshold check",
  water_level_pct: "Reservoir probe · Provisional",
  rainfall_mm: "Open-Meteo API · External hourly",
  rain_raw: "ESP32 Analog · Surface conductance",
  water_level_raw: "ESP32 Analog · Reservoir ADC",
};

const SENSOR_NOTES: Partial<Record<SensorType, string>> = {
  soil_moisture_pct: "Simulated estimate while physical soil probe is offline.",
  rain_detected: "Surface wetness detector only (not a validated LWD instrument).",
  rain_raw: "Raw ADC conductance; inverse polarity (~4095 dry, lower when wet).",
  water_level_pct: "Provisional percentage pending field calibration.",
};

function formatValue(value: number, type: SensorType): string {
  if (type === "illuminance_lux") return Math.round(value).toString();
  if (type === "rain_detected") return value >= 0.5 ? "Yes" : "No";
  if (type === "pressure_hpa") return Math.round(value).toString();
  if (type === "rain_raw" || type === "water_level_raw") return Math.round(value).toString();
  return value.toFixed(1);
}

function Trend({ direction }: { direction: "up" | "down" | "flat" }) {
  if (direction === "up") {
    return (
      <span className="text-success font-mono text-mono-sm" aria-label="trending up">
        ▲
      </span>
    );
  }
  if (direction === "down") {
    return (
      <span className="text-warning font-mono text-mono-sm" aria-label="trending down">
        ▼
      </span>
    );
  }
  return (
    <span className="text-light-outline dark:text-dark-outline font-mono text-mono-sm" aria-label="stable">
      —
    </span>
  );
}

function ReadingTile({ type, reading }: { type: SensorType; reading?: Reading }) {
  const previous = useRef<number | undefined>(undefined);
  useEffect(() => {
    if (reading) previous.current = reading.value;
  }, [reading]);

  let direction: "up" | "down" | "flat" = "flat";
  if (reading && previous.current !== undefined) {
    if (reading.value > previous.current) direction = "up";
    else if (reading.value < previous.current) direction = "down";
  }

  const isWeather = type === "rainfall_mm" || reading?.source === "open-meteo";

  let quality = reading?.quality;
  if (reading && (!quality || quality === "good")) {
    const ageMs = Date.now() - parseUtcDate(reading.timestamp).getTime();
    const thresholdMs = isWeather ? 60 * 60 * 1000 : 15 * 60 * 1000;
    if (!isNaN(ageMs) && ageMs > thresholdMs) {
      quality = "stale";
    }
  }

  const note = SENSOR_NOTES[type];

  return (
    <article
      data-testid={`reading-tile-${type}`}
      className="rounded-lg border border-light-border dark:border-dark-border bg-light-surface dark:bg-dark-surface p-gutter-lg flex flex-col justify-between gap-gutter-sm hover:border-light-primary/40 dark:hover:border-dark-primary/40 transition-colors duration-state-change"
    >
      {/* Header Row */}
      <header className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <div className="flex items-center gap-2">
            <span
              className="material-symbols-outlined text-[18px] text-light-primary dark:text-dark-primary shrink-0"
              aria-hidden="true"
            >
              {SENSOR_ICONS[type]}
            </span>
            <h3 className="font-headline text-headline-sm text-light-on-surface dark:text-dark-on-surface truncate">
              {SENSOR_LABELS[type]}
            </h3>
          </div>
          <p className="font-body text-body-sm text-light-text-secondary dark:text-dark-text-secondary mt-0.5 truncate">
            {SENSOR_SUBTITLES[type]}
            {reading?.sensor_id ? ` · #${reading.sensor_id}` : ""}
          </p>
        </div>

        <div className="flex items-center gap-1.5 shrink-0">
          {reading && <Trend direction={direction} />}
          {reading?.source === "open-meteo" ? (
            <span className="font-mono text-mono-sm px-2 py-0.5 rounded-xs bg-info-container text-on-info-container">
              API (OPEN-METEO)
            </span>
          ) : reading?.is_simulated || type === "soil_moisture_pct" ? (
            <span className="font-mono text-mono-sm px-2 py-0.5 rounded-xs bg-warning-container text-on-warning-container">
              SIMULATED
            </span>
          ) : reading ? (
            <span className="font-mono text-mono-sm px-2 py-0.5 rounded-xs bg-success-container text-on-success-container">
              LIVE
            </span>
          ) : type === "rain_detected" || type === "water_level_pct" ? (
            <span className="font-mono text-mono-sm px-2 py-0.5 rounded-xs bg-light-surface-section dark:bg-dark-surface-section text-light-text-secondary dark:text-dark-text-secondary">
              LIVE DERIVED
            </span>
          ) : null}
        </div>
      </header>

      {/* Primary Metric Value */}
      <div className="my-1">
        {reading ? (
          quality === "missing" ? (
            <span className="inline-flex items-center font-mono text-mono-md font-semibold text-on-critical-container bg-critical-container px-2.5 py-1 rounded">
              Unavailable
            </span>
          ) : (
            <div className="flex items-baseline flex-wrap gap-1.5">
              <span className="font-display text-[32px] leading-[38px] font-bold tracking-tight text-light-on-surface dark:text-dark-on-surface tabular-nums">
                {formatValue(reading.value, type)}
              </span>
              {SENSOR_UNITS[type] && (
                <span className="font-body text-body-md font-medium text-light-text-secondary dark:text-dark-text-secondary">
                  {SENSOR_UNITS[type]}
                </span>
              )}
              {quality === "stale" && (
                <span className="ml-1 font-label text-label-sm px-2 py-0.5 rounded bg-warning-container text-on-warning-container">
                  Stale Data
                </span>
              )}
            </div>
          )
        ) : (
          <div className="py-1.5 font-body text-body-sm text-light-text-secondary dark:text-dark-text-secondary">
            {type === "soil_moisture_pct" ? (
              <span className="inline-flex items-center gap-1.5 font-label text-label-sm bg-warning-container text-on-warning-container px-2.5 py-1 rounded">
                Initializing Simulation...
              </span>
            ) : (
              "Waiting for data..."
            )}
          </div>
        )}

        {note && (
          <p className="font-body text-body-sm text-light-text-secondary dark:text-dark-text-secondary mt-1.5 text-pretty">
            {note}
          </p>
        )}
      </div>

      {/* Footer Timestamp */}
      <footer className="pt-2.5 border-t border-light-border dark:border-dark-border flex items-center justify-between gap-2 font-mono text-mono-sm text-light-text-secondary dark:text-dark-text-secondary tabular-nums">
        {reading ? (
          <>
            <span
              className="truncate"
              title={
                isWeather && reading.retrieved_at
                  ? `Observed: ${formatRelativeTime(reading.timestamp)}, Fetched: ${formatRelativeTime(reading.retrieved_at)}`
                  : formatRelativeTime(reading.timestamp)
              }
            >
              {isWeather && reading.retrieved_at
                ? `Obs: ${formatRelativeTime(reading.timestamp)}`
                : `Updated ${formatRelativeTime(reading.timestamp)}`}
            </span>
            <span className="shrink-0">
              {quality === "missing"
                ? "Missing"
                : quality === "stale"
                  ? "Stale"
                  : reading.is_simulated
                    ? "Simulated"
                    : "Active"}
            </span>
          </>
        ) : (
          <>
            <span>
              {type === "soil_moisture_pct"
                ? "Simulation Active"
                : type === "rain_detected" || type === "water_level_pct"
                  ? "Awaiting Serial Stream"
                  : "Channel Ready"}
            </span>
            <span>Pending</span>
          </>
        )}
      </footer>
    </article>
  );
}

const DISPLAY_SENSOR_TYPES: readonly SensorType[] = [
  "air_temperature_c",
  "pressure_hpa",
  "illuminance_lux",
  "rain_detected",
  "rain_raw",
  "water_level_pct",
  "water_level_raw",
  "soil_moisture_pct",
  "rainfall_mm",
];

export function LiveReadings() {
  const { data, isLoading, isError } = useQuery({
    queryKey: ["readings", "latest"],
    queryFn: ({ signal }) => api.latestReadings(signal),
    refetchInterval: 3_000,
    staleTime: 1_000,
  });

  const readingsByType = new Map<SensorType, Reading>();
  for (const r of data ?? []) {
    readingsByType.set(r.type, r);
  }

  return (
    <section aria-label="Live sensor readings">
      {isLoading && (
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-gutter-md">
          {DISPLAY_SENSOR_TYPES.map((type) => (
            <div
              key={type}
              className="h-40 rounded-lg border border-light-border dark:border-dark-border bg-light-surface dark:bg-dark-surface p-gutter-lg flex items-center justify-center font-mono text-mono-sm text-light-text-secondary dark:text-dark-text-secondary animate-pulse"
            >
              Loading {SENSOR_LABELS[type]}...
            </div>
          ))}
        </div>
      )}

      {isError && (
        <div
          role="alert"
          className="rounded-lg border border-critical/30 bg-critical-container text-on-critical-container p-4 text-body-sm font-body flex items-center gap-2"
        >
          <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
            error
          </span>
          <span>Failed to connect to sensor network. Retrying telemetry stream...</span>
        </div>
      )}

      {!isLoading && !isError && (
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-gutter-md items-stretch">
          {DISPLAY_SENSOR_TYPES.map((type) => (
            <ReadingTile key={type} type={type} reading={readingsByType.get(type)} />
          ))}
        </div>
      )}
    </section>
  );
}
