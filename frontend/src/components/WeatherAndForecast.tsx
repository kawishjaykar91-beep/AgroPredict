import { useQuery } from "@tanstack/react-query";
import { api } from "../api/endpoints";
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { parseUtcDate } from "./LiveReadings";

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

export function WeatherAndForecast() {
  const { data: config, isLoading: configLoading } = useQuery({
    queryKey: ["cropConfig", "default"],
    queryFn: ({ signal }) => api.getCropConfig("default", signal),
  });

  const { data: current, isLoading: currentLoading, isError: currentError } = useQuery({
    queryKey: ["weather", "current", config?.latitude, config?.longitude],
    queryFn: ({ signal }) => api.getWeatherCurrent(config!.latitude, config!.longitude, signal),
    enabled: !!config,
    refetchInterval: 60000,
  });

  const { data: forecast, isLoading: forecastLoading } = useQuery({
    queryKey: ["weather", "forecast", config?.latitude, config?.longitude],
    queryFn: ({ signal }) => api.getWeatherForecast(config!.latitude, config!.longitude, 3, signal),
    enabled: !!config,
  });

  const chartData = forecast?.map((f) => {
    const d = parseUtcDate(f.time);
    return {
      time: `${d.getMonth() + 1}/${d.getDate()} ${d.getHours().toString().padStart(2, "0")}:00`,
      temp: f.temperature_2m,
      humidity: f.relative_humidity_2m,
      rain: f.precipitation,
    };
  }) || [];

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
      {/* Current Synoptic Weather Observations (4 of 12 cols) */}
      <div className="lg:col-span-4 rounded-lg border border-warm-300 dark:border-[#27322a] bg-white dark:bg-[#151c18] p-4 sm:p-5 shadow-xs flex flex-col justify-between">
        <div>
          {/* Header */}
          <div className="flex items-center justify-between border-b border-warm-200 dark:border-[#242d27] pb-2.5 mb-3.5">
            <div className="flex items-center gap-2">
              <span className="material-symbols-outlined text-forest-700 dark:text-forest-400 text-[18px]">
                cloud_sync
              </span>
              <h2 className="font-headline text-xs font-semibold uppercase tracking-wider text-forest-700 dark:text-sage-200">
                Synoptic Climatology
              </h2>
            </div>
            <span className="font-mono text-[9px] px-2 py-0.5 rounded bg-warm-100 dark:bg-[#1c2520] text-on-surface-variant uppercase border border-warm-300 dark:border-[#2b3930]">
              Open-Meteo
            </span>
          </div>

          {configLoading || currentLoading ? (
            <div className="flex h-48 items-center justify-center font-mono text-xs text-on-surface-variant">
              <span className="inline-flex items-center gap-2">
                <span className="w-2 h-2 rounded-full bg-forest-600 animate-pulse"></span>
                Loading weather...
              </span>
            </div>
          ) : currentError || !current ? (
            <div className="flex h-48 items-center justify-center font-mono text-xs text-amber-700 dark:text-amber-400">
              Weather data unavailable.
            </div>
          ) : (
            <div className="flex flex-col gap-3">
              {/* Metric grid */}
              <div className="grid grid-cols-2 gap-3 mt-1">
                <div className="rounded-md bg-warm-50 dark:bg-[#121914] p-3 border border-warm-300 dark:border-[#242d27]">
                  <div className="flex items-center justify-between text-on-surface-variant font-mono text-[10px] uppercase">
                    <span>Air Temp</span>
                    <span className="material-symbols-outlined text-[14px] text-forest-600 dark:text-forest-400">
                      thermostat
                    </span>
                  </div>
                  <div className="font-mono text-xl sm:text-2xl font-semibold text-forest-900 dark:text-warm-100 mt-1">
                    {current.temperature_2m !== null && current.temperature_2m !== undefined ? (
                      <>{current.temperature_2m}°C</>
                    ) : (
                      <span className="text-on-surface-variant">--°C</span>
                    )}
                  </div>
                </div>

                <div className="rounded-md bg-warm-50 dark:bg-[#121914] p-3 border border-warm-300 dark:border-[#242d27]">
                  <div className="flex items-center justify-between text-on-surface-variant font-mono text-[10px] uppercase">
                    <span>Humidity</span>
                    <span className="material-symbols-outlined text-[14px] text-forest-600 dark:text-forest-400">
                      humidity_percentage
                    </span>
                  </div>
                  <div className="font-mono text-xl sm:text-2xl font-semibold text-forest-900 dark:text-warm-100 mt-1">
                    {current.relative_humidity_2m !== null && current.relative_humidity_2m !== undefined ? (
                      <>{current.relative_humidity_2m}%</>
                    ) : (
                      <span className="text-on-surface-variant">--%</span>
                    )}
                  </div>
                </div>

                <div className="rounded-md bg-warm-50 dark:bg-[#121914] p-3 border border-warm-300 dark:border-[#242d27]">
                  <div className="flex items-center justify-between text-on-surface-variant font-mono text-[10px] uppercase">
                    <span>Rain (Precip)</span>
                    <span className="material-symbols-outlined text-[14px] text-sky-600 dark:text-sky-400">
                      rainy
                    </span>
                  </div>
                  <div className="font-mono text-xl sm:text-2xl font-semibold text-forest-900 dark:text-warm-100 mt-1">
                    {current.precipitation !== null && current.precipitation !== undefined ? (
                      <>{current.precipitation} mm</>
                    ) : (
                      <span className="text-on-surface-variant">-- mm</span>
                    )}
                  </div>
                </div>

                <div className="rounded-md bg-warm-50 dark:bg-[#121914] p-3 border border-warm-300 dark:border-[#242d27]">
                  <div className="flex items-center justify-between text-on-surface-variant font-mono text-[10px] uppercase">
                    <span>Wind Velocity</span>
                    <span className="material-symbols-outlined text-[14px] text-forest-600 dark:text-forest-400">
                      air
                    </span>
                  </div>
                  <div className="font-mono text-xl sm:text-2xl font-semibold text-forest-900 dark:text-warm-100 mt-1">
                    {current.wind_speed_10m !== null && current.wind_speed_10m !== undefined ? (
                      <>{current.wind_speed_10m} km/h</>
                    ) : (
                      <span className="text-on-surface-variant">-- km/h</span>
                    )}
                  </div>
                </div>
              </div>

              {/* Status footer with provenance and staleness */}
              <div className="border-t border-warm-200 dark:border-[#242d27] pt-3 flex flex-col gap-1.5 text-[11px] font-mono text-on-surface-variant">
                <div className="flex items-center justify-between">
                  <span>Provider: {current.provider || "Open-Meteo"}</span>
                  {current.age_seconds && current.age_seconds > 3600 ? (
                    <span className="text-amber-700 dark:text-amber-400 font-semibold bg-amber-50 dark:bg-amber-950/40 px-1.5 py-0.5 rounded border border-amber-200 dark:border-amber-800/60">
                      Stale Data
                    </span>
                  ) : (
                    <span className="text-forest-700 dark:text-forest-400">Synced</span>
                  )}
                </div>
                <div>Fetched: {formatRelative(current.retrieved_at)}</div>
              </div>
            </div>
          )}
        </div>

        {/* Coords & disclaimer */}
        <div className="mt-4 pt-3 border-t border-warm-200 dark:border-[#242d27] text-[10px] font-mono text-on-surface-variant">
          <span>Target Field: {config?.location_name || "Greenhouse Sector Alpha"}</span>
          <span className="block mt-0.5 opacity-80">
            Coordinates: {config?.latitude.toFixed(4)}°N, {config?.longitude.toFixed(4)}°E
          </span>
        </div>
      </div>

      {/* 72-Hour Synoptic Forecast Graph (8 of 12 cols) */}
      <div className="lg:col-span-8 rounded-lg border border-warm-300 dark:border-[#27322a] bg-white dark:bg-[#151c18] p-4 sm:p-5 shadow-xs flex flex-col justify-between">
        <div>
          {/* Header */}
          <div className="flex flex-wrap items-center justify-between border-b border-warm-200 dark:border-[#242d27] pb-2.5 mb-3.5 gap-2">
            <div className="flex items-center gap-2">
              <span className="material-symbols-outlined text-forest-700 dark:text-forest-400 text-[18px]">
                show_chart
              </span>
              <h2 className="font-headline text-xs font-semibold uppercase tracking-wider text-forest-700 dark:text-sage-200">
                72-Hour Synoptic Forecast Horizon
              </h2>
            </div>
            <div className="flex items-center gap-2 font-mono text-[10px] text-on-surface-variant">
              <span className="inline-flex items-center gap-1">
                <span className="w-2.5 h-0.5 bg-forest-600 inline-block"></span> Temp (°C)
              </span>
              <span className="inline-flex items-center gap-1">
                <span className="w-2.5 h-0.5 bg-secondary inline-block"></span> Hum (%)
              </span>
              <span className="inline-flex items-center gap-1">
                <span className="w-2.5 h-0.5 bg-sky-600 inline-block"></span> Rain (mm)
              </span>
            </div>
          </div>

          {forecastLoading ? (
            <div className="flex h-56 items-center justify-center font-mono text-xs text-on-surface-variant">
              <span className="inline-flex items-center gap-2">
                <span className="w-2 h-2 rounded-full bg-forest-600 animate-pulse"></span>
                Generating synoptic forecast graph...
              </span>
            </div>
          ) : chartData.length === 0 ? (
            <div className="flex h-56 items-center justify-center font-mono text-xs text-on-surface-variant">
              No forecast predictions available for this sector.
            </div>
          ) : (
            <div className="h-56 w-full pt-1">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={chartData} margin={{ top: 8, right: 12, left: -16, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e8ece5" />
                  <XAxis
                    dataKey="time"
                    stroke="#718076"
                    fontSize={10}
                    tickLine={false}
                    interval="preserveStartEnd"
                  />
                  <YAxis stroke="#718076" fontSize={10} tickLine={false} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "#ffffff",
                      borderColor: "#d8dcd3",
                      borderRadius: "6px",
                      fontSize: "11px",
                      fontFamily: "JetBrains Mono",
                      color: "#19221d",
                      boxShadow: "0 2px 4px rgba(0,0,0,0.06)",
                    }}
                  />
                  <Legend wrapperStyle={{ display: "none" }} />
                  <Line
                    type="monotone"
                    dataKey="temp"
                    name="Temperature (°C)"
                    stroke="#1b4332"
                    strokeWidth={2}
                    dot={false}
                  />
                  <Line
                    type="monotone"
                    dataKey="humidity"
                    name="Humidity (%)"
                    stroke="#52796f"
                    strokeWidth={1.5}
                    dot={false}
                  />
                  <Line
                    type="monotone"
                    dataKey="rain"
                    name="Precipitation (mm)"
                    stroke="#0284c7"
                    strokeWidth={1.5}
                    dot={false}
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        {/* Model Disclaimer */}
        <div className="mt-4 pt-3 border-t border-warm-200 dark:border-[#242d27] text-[10px] font-mono text-on-surface-variant leading-relaxed">
          <strong className="text-on-surface">Agronomic Model Note:</strong> Soil moisture and local sensors are held constant and not predicted by the weather model. Disease risk forecasts assimilate predicted ambient vapor pressure deficit and surface temperatures.
        </div>
      </div>
    </div>
  );
}
