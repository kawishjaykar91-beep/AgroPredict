import { useQuery } from "@tanstack/react-query";
import { useEffect, useRef } from "react";
import { api } from "../api/endpoints";
import {
  type Reading,
  type SensorType,
  SENSOR_LABELS,
  SENSOR_TYPES,
  SENSOR_UNITS,
} from "../types/api";

const SENSOR_ICONS: Record<SensorType, string> = {
  air_temperature_c: "thermostat",
  pressure_hpa: "compress",
  illuminance_lux: "wb_sunny",
  soil_moisture_pct: "water_drop",
  rain_detected: "rainy",
  water_level_pct: "waves",
  rainfall_mm: "water",
};

const SENSOR_SUBTITLES: Record<SensorType, string> = {
  air_temperature_c: "Canopy Temperature · BMP280",
  pressure_hpa: "Barometric Pressure · BMP280",
  illuminance_lux: "Ambient Light · LDR Sensor",
  soil_moisture_pct: "Soil Hydrology · Capacitive",
  rain_detected: "Precipitation Detector · Binary",
  water_level_pct: "Basin Storage Stage · Float",
  rainfall_mm: "Hourly Precipitation · Open-Meteo",
};

function formatValue(value: number, type: SensorType): string {
  if (type === "illuminance_lux") return Math.round(value).toString();
  if (type === "rain_detected") return value === 1 ? "Yes" : "No";
  if (type === "pressure_hpa") return Math.round(value).toString();
  return value.toFixed(1);
}

export function parseUtcDate(timestamp: string): Date {
  if (!timestamp) return new Date(NaN);
  const normalized = timestamp.replace(" ", "T");
  const withTz = normalized.endsWith("Z") || /[+-]\d{2}(:\d{2})?$/.test(normalized)
    ? normalized
    : `${normalized}Z`;
  return new Date(withTz);
}

function formatRelative(timestamp: string): string {
  const d = parseUtcDate(timestamp);
  const ms = Date.now() - d.getTime();
  if (isNaN(ms)) return "unknown";
  if (ms < 0) return "just now";
  const seconds = Math.floor(ms / 1000);
  if (seconds < 5) return "just now";
  if (seconds < 60) return `${seconds}s ago`;
  const minutes = Math.floor(seconds / 60);
  if (minutes < 60) return `${minutes}m ago`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `${hours}h ago`;
  return d.toLocaleString();
}

function Trend({ direction }: { direction: "up" | "down" | "flat" }) {
  if (direction === "up")
    return (
      <span className="text-forest-600 dark:text-forest-400 font-mono text-xs" aria-label="trending up">
        ▲
      </span>
    );
  if (direction === "down")
    return (
      <span className="text-amber-600 dark:text-amber-400 font-mono text-xs" aria-label="trending down">
        ▼
      </span>
    );
  return (
    <span className="text-warm-500 font-mono text-xs" aria-label="stable">
      —
    </span>
  );
}

function ReadingTile({ type, reading }: { type: SensorType; reading?: Reading }) {
  const previous = useRef<number | undefined>(undefined);
  useEffect(() => {
    if (reading) previous.current = reading.value;
  }, [reading?.id, reading?.value]);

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

  return (
    <article
      data-testid={`reading-tile-${type}`}
      className="group relative rounded-lg border border-warm-300 dark:border-[#27322a] bg-white dark:bg-[#161e19] p-4 shadow-xs transition-all hover:border-forest-500/40 flex flex-col justify-between"
    >
      <div>
        <div className="flex items-center justify-between text-on-surface-variant font-mono text-[10px] tracking-wide mb-1">
          <span className="truncate pr-1">
            {SENSOR_SUBTITLES[type]}
          </span>
          {reading && (
            <div className="flex items-center gap-1 flex-shrink-0">
              <Trend direction={direction} />
            </div>
          )}
        </div>

        <div className="flex items-center justify-between gap-1 mb-2">
          <span className="flex items-center gap-1.5 font-headline text-xs font-semibold text-forest-900 dark:text-warm-100">
            <span className="material-symbols-outlined text-[17px] text-forest-700 dark:text-forest-400" aria-hidden="true">
              {SENSOR_ICONS[type]}
            </span>
            <span>{SENSOR_LABELS[type]}</span>
          </span>
          <span className="font-mono text-[10px] text-on-surface-variant">
            {reading?.sensor_id ? `#${reading.sensor_id}` : ""}
          </span>
        </div>
      </div>

      {/* Main Metric Value */}
      <div className="my-2.5">
        {reading ? (
          <div>
            <div className="flex items-baseline gap-1.5">
              {quality === "missing" ? (
                <span className="font-mono text-sm font-semibold text-red-700 dark:text-red-400 bg-red-50 dark:bg-red-950/40 px-2 py-0.5 rounded border border-red-200 dark:border-red-900/60">
                  Unavailable
                </span>
              ) : quality === "stale" ? (
                <span className="font-mono text-sm font-semibold text-amber-700 dark:text-amber-400 bg-amber-50 dark:bg-amber-950/40 px-2 py-0.5 rounded border border-amber-200 dark:border-amber-800/60">
                  Stale Data
                </span>
              ) : (
                <>
                  <span className="font-mono text-2xl font-semibold text-forest-900 dark:text-warm-100">
                    {formatValue(reading.value, type)}
                  </span>
                  <span className="font-mono text-xs font-semibold text-forest-700 dark:text-forest-400">
                    {SENSOR_UNITS[type]}
                  </span>
                </>
              )}
            </div>
          </div>
        ) : (
          <div className="py-2 font-mono text-xs text-on-surface-variant">
            Waiting for data...
          </div>
        )}
      </div>

      {/* Bottom Footer Info */}
      {reading && (
        <div className="mt-2 pt-2 border-t border-warm-200 dark:border-[#242d27] flex items-center justify-between gap-1 text-[11px] font-mono">
          <span
            className="text-on-surface-variant truncate text-[10px]"
            title={
              isWeather && reading.retrieved_at
                ? `Observed: ${formatRelative(reading.timestamp)}, Fetched: ${formatRelative(reading.retrieved_at)}`
                : formatRelative(reading.timestamp)
            }
          >
            {isWeather && reading.retrieved_at
              ? `Obs: ${formatRelative(reading.timestamp)}`
              : formatRelative(reading.timestamp)}
          </span>

          {reading.source === "open-meteo" ? (
            <span className="inline-flex items-center rounded px-2 py-0.5 text-[9px] font-semibold bg-sky-50 text-sky-800 border border-sky-200 dark:bg-sky-950/40 dark:text-sky-300 dark:border-sky-800/60 shrink-0 font-mono">
              API (OPEN-METEO)
            </span>
          ) : reading.is_simulated ? (
            <span className="inline-flex items-center rounded px-2 py-0.5 text-[9px] font-semibold bg-amber-50 text-amber-800 border border-amber-200 dark:bg-amber-950/40 dark:text-amber-300 dark:border-amber-800/60 shrink-0 font-mono">
              SIMULATED
            </span>
          ) : (
            <span className="inline-flex items-center rounded px-2 py-0.5 text-[9px] font-semibold bg-emerald-50 text-emerald-800 border border-emerald-200 dark:bg-emerald-950/40 dark:text-emerald-300 dark:border-emerald-800/60 shrink-0 font-mono">
              LIVE
            </span>
          )}
        </div>
      )}
    </article>
  );
}

export function LiveReadings() {
  const { data, isLoading, isError } = useQuery({
    queryKey: ["readings", "latest"],
    queryFn: ({ signal }) => api.latestReadings(signal),
    refetchInterval: 5_000,
    staleTime: 2_000,
  });

  const readingsByType = new Map<SensorType, Reading>();
  for (const r of data ?? []) {
    readingsByType.set(r.type, r);
  }

  return (
    <section aria-label="Live sensor readings">
      <div className="flex items-center justify-between mb-3">
        <div>
          <h2 className="font-headline text-xs font-semibold uppercase tracking-wider text-forest-700 dark:text-sage-200 flex items-center gap-2">
            <span className="w-1.5 h-1.5 rounded-xs bg-forest-600 dark:bg-forest-400 inline-block"></span>
            Real-Time Telemetry Stream
          </h2>
          <p className="font-mono text-[10px] text-on-surface-variant mt-0.5">
            Calibrated mesh sensor readings and external meteorological telemetry.
          </p>
        </div>
      </div>

      {isLoading && (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {SENSOR_TYPES.map((type) => (
            <div
              key={type}
              className="h-32 rounded-lg border border-warm-300 dark:border-[#27322a] bg-white dark:bg-[#161e19] p-4 flex items-center justify-center font-mono text-xs text-on-surface-variant animate-pulse"
            >
              Loading {SENSOR_LABELS[type]}...
            </div>
          ))}
        </div>
      )}

      {isError && (
        <div className="rounded-lg border border-red-200 bg-red-50 dark:bg-red-950/40 dark:border-red-900/60 p-4 text-xs font-mono text-red-700 dark:text-red-300 flex items-center gap-2">
          <span className="material-symbols-outlined text-[18px]">error</span>
          <span>Failed to connect to sensor network. Retrying telemetry stream...</span>
        </div>
      )}

      {!isLoading && !isError && (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {SENSOR_TYPES.map((type) => (
            <ReadingTile key={type} type={type} reading={readingsByType.get(type)} />
          ))}
        </div>
      )}
    </section>
  );
}
