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
import { formatRelativeTime, parseUtcDate } from "../utils/time";
import { ChartTooltip } from "./ui/ChartTooltip";

export function WeatherAndForecast() {
  const { data: config, isLoading: configLoading } = useQuery({
    queryKey: ["cropConfig", "default"],
    queryFn: ({ signal }) => api.getCropConfig("default", signal),
  });

  const {
    data: current,
    isLoading: currentLoading,
    isError: currentError,
  } = useQuery({
    queryKey: ["weather", "current", config?.latitude, config?.longitude],
    queryFn: ({ signal }) => api.getWeatherCurrent(config!.latitude, config!.longitude, signal),
    enabled: !!config,
    refetchInterval: 60_000,
  });

  const { data: forecast, isLoading: forecastLoading } = useQuery({
    queryKey: ["weather", "forecast", config?.latitude, config?.longitude],
    queryFn: ({ signal }) =>
      api.getWeatherForecast(config!.latitude, config!.longitude, 3, signal),
    enabled: !!config,
  });

  const chartData =
    forecast?.map((f) => {
      const d = parseUtcDate(f.time);
      return {
        time: `${d.getMonth() + 1}/${d.getDate()} ${d.getHours().toString().padStart(2, "0")}:00`,
        temp: f.temperature_2m,
        humidity: f.relative_humidity_2m,
        rain: f.precipitation,
      };
    }) || [];

  const upcomingRows = (forecast ?? []).slice(0, 5);

  return (
    <div className="space-y-gutter-md">
      {/* External Data Provenance Callout */}
      <div
        role="note"
        className="flex items-start gap-2.5 p-3.5 rounded-lg bg-info-container text-on-info-container border border-information/25 dark:bg-information/15 dark:text-sky-200 dark:border-information/35"
      >
        <span className="material-symbols-outlined text-[20px] shrink-0 mt-0.5" aria-hidden="true">
          cloud
        </span>
        <p className="font-body text-body-sm text-pretty">
          <strong>External Data Provenance:</strong> Readings below originate from Open-Meteo meteorological models and remain strictly separate from physical ESP32 hardware sensors. Humidity and rainfall are regional weather API observations, not local rain-gauge or hygrometer measurements.
        </p>
      </div>

      {/* 4 Current External Observation Tiles */}
      {configLoading || currentLoading ? (
        <div className="flex h-36 items-center justify-center rounded-lg border border-light-border dark:border-dark-border bg-light-surface dark:bg-dark-surface font-mono text-mono-sm text-light-text-secondary dark:text-dark-text-secondary">
          Loading weather...
        </div>
      ) : currentError || !current ? (
        <div className="flex h-36 items-center justify-center rounded-lg border border-light-border dark:border-dark-border bg-light-surface dark:bg-dark-surface font-mono text-mono-sm text-warning">
          Weather data unavailable.
        </div>
      ) : (
        <div className="space-y-gutter-md">
          <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-gutter-md">
            <article className="rounded-lg border border-light-border dark:border-dark-border bg-light-surface dark:bg-dark-surface p-gutter-lg flex flex-col gap-2">
              <div className="flex items-center justify-between gap-2">
                <span className="font-label text-label-md text-light-text-secondary dark:text-dark-text-secondary">
                  External Temperature
                </span>
                <span className="font-mono text-mono-sm px-2 py-0.5 rounded-xs bg-info-container text-on-info-container">
                  EXTERNAL DATA
                </span>
              </div>
              <span className="font-display text-[30px] leading-[36px] font-bold text-light-on-surface dark:text-dark-on-surface tabular-nums">
                {current.temperature_2m !== null && current.temperature_2m !== undefined
                  ? `${current.temperature_2m}°C`
                  : "--°C"}
              </span>
              <span className="font-mono text-mono-sm text-light-text-secondary dark:text-dark-text-secondary tabular-nums">
                Fetched {formatRelativeTime(current.retrieved_at)}
              </span>
            </article>

            <article className="rounded-lg border border-light-border dark:border-dark-border bg-light-surface dark:bg-dark-surface p-gutter-lg flex flex-col gap-2">
              <div className="flex items-center justify-between gap-2">
                <span className="font-label text-label-md text-light-text-secondary dark:text-dark-text-secondary">
                  Relative Humidity
                </span>
                <span className="font-mono text-mono-sm px-2 py-0.5 rounded-xs bg-info-container text-on-info-container">
                  EXTERNAL DATA
                </span>
              </div>
              <span className="font-display text-[30px] leading-[36px] font-bold text-light-on-surface dark:text-dark-on-surface tabular-nums">
                {current.relative_humidity_2m !== null && current.relative_humidity_2m !== undefined
                  ? `${current.relative_humidity_2m}%`
                  : "--%"}
              </span>
              <span className="font-mono text-mono-sm text-light-text-secondary dark:text-dark-text-secondary tabular-nums">
                Used in mixed-source VPD
              </span>
            </article>

            <article className="rounded-lg border border-light-border dark:border-dark-border bg-light-surface dark:bg-dark-surface p-gutter-lg flex flex-col gap-2">
              <div className="flex items-center justify-between gap-2">
                <span className="font-label text-label-md text-light-text-secondary dark:text-dark-text-secondary">
                  Precipitation
                </span>
                <span className="font-mono text-mono-sm px-2 py-0.5 rounded-xs bg-info-container text-on-info-container">
                  EXTERNAL DATA
                </span>
              </div>
              <span className="font-display text-[30px] leading-[36px] font-bold text-light-on-surface dark:text-dark-on-surface tabular-nums">
                {current.precipitation !== null && current.precipitation !== undefined
                  ? `${current.precipitation} mm`
                  : "-- mm"}
              </span>
              <span className="font-mono text-mono-sm text-light-text-secondary dark:text-dark-text-secondary">
                API grid observation
              </span>
            </article>

            <article className="rounded-lg border border-light-border dark:border-dark-border bg-light-surface dark:bg-dark-surface p-gutter-lg flex flex-col gap-2">
              <div className="flex items-center justify-between gap-2">
                <span className="font-label text-label-md text-light-text-secondary dark:text-dark-text-secondary">
                  Wind Velocity (10m)
                </span>
                {current.age_seconds && current.age_seconds > 3600 ? (
                  <span className="font-label text-label-sm px-2 py-0.5 rounded-xs bg-warning-container text-on-warning-container">
                    Stale Data
                  </span>
                ) : (
                  <span className="font-mono text-mono-sm px-2 py-0.5 rounded-xs bg-success-container text-on-success-container">
                    Synced
                  </span>
                )}
              </div>
              <span className="font-display text-[30px] leading-[36px] font-bold text-light-on-surface dark:text-dark-on-surface tabular-nums">
                {current.wind_speed_10m !== null && current.wind_speed_10m !== undefined
                  ? `${current.wind_speed_10m} km/h`
                  : "-- km/h"}
              </span>
              <span className="font-mono text-mono-sm text-light-text-secondary dark:text-dark-text-secondary truncate">
                {current.provider || "Open-Meteo"} · {config?.latitude.toFixed(2)}°N,{" "}
                {config?.longitude.toFixed(2)}°E
              </span>
            </article>
          </div>
        </div>
      )}

      {/* 72-Hour Chart + Next Hourly Slots Table */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-gutter-lg items-stretch">
        <div className="lg:col-span-8 rounded-lg border border-light-border dark:border-dark-border bg-light-surface dark:bg-dark-surface p-gutter-lg flex flex-col justify-between gap-gutter-md">
          <div>
            <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
              <div>
                <h3 className="font-headline text-headline-sm text-light-on-surface dark:text-dark-on-surface">
                  72-Hour External Temperature, Humidity &amp; Precipitation
                </h3>
                <p className="font-body text-body-sm text-light-text-secondary dark:text-dark-text-secondary">
                  Source: Open-Meteo Forecast Model · Sector: {config?.location_name || "Default Field"}
                </p>
              </div>
              <span className="font-mono text-mono-sm px-2 py-0.5 rounded-xs bg-info-container text-on-info-container">
                EXTERNAL DATA
              </span>
            </div>

            {forecastLoading ? (
              <div className="flex h-56 items-center justify-center font-mono text-mono-sm text-light-text-secondary">
                Loading synoptic forecast chart...
              </div>
            ) : chartData.length === 0 ? (
              <div className="flex h-56 items-center justify-center font-body text-body-sm text-light-text-secondary">
                No forecast predictions available for this sector.
              </div>
            ) : (
              <div className="h-56 w-full rounded bg-light-surface-section/60 dark:bg-dark-surface-section/60 p-2 border border-light-border dark:border-dark-border">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={chartData} margin={{ top: 8, right: 12, left: -12, bottom: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E7E2" opacity={0.65} />
                    <XAxis
                      dataKey="time"
                      stroke="#89928C"
                      fontSize={11}
                      tickLine={false}
                      interval="preserveStartEnd"
                    />
                    <YAxis stroke="#89928C" fontSize={11} tickLine={false} />
                    <Tooltip content={<ChartTooltip />} />
                    <Legend
                      wrapperStyle={{
                        paddingTop: "8px",
                        fontSize: "11px",
                        fontFamily: "Source Code Pro, monospace",
                      }}
                    />
                    <Line
                      type="monotone"
                      dataKey="temp"
                      name="Temperature (°C)"
                      stroke="#245C42"
                      strokeWidth={2}
                      dot={false}
                    />
                    <Line
                      type="monotone"
                      dataKey="humidity"
                      name="Humidity (%)"
                      stroke="#287A50"
                      strokeWidth={1.75}
                      dot={false}
                    />
                    <Line
                      type="monotone"
                      dataKey="rain"
                      name="Precipitation (mm)"
                      stroke="#477A91"
                      strokeWidth={1.75}
                      dot={false}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            )}
          </div>

          <p className="font-mono text-mono-sm text-light-text-secondary dark:text-dark-text-secondary pt-2 border-t border-light-border dark:border-dark-border">
            <strong>Agronomic Note:</strong> Soil moisture and local sensors are held constant and not predicted by the weather model.
          </p>
        </div>

        {/* Upcoming Hourly Snapshot Table */}
        <div className="lg:col-span-4 rounded-lg border border-light-border dark:border-dark-border bg-light-surface dark:bg-dark-surface p-gutter-lg flex flex-col gap-3">
          <div className="flex items-center justify-between gap-2">
            <h3 className="font-headline text-headline-sm text-light-on-surface dark:text-dark-on-surface">
              Upcoming Hourly Slots
            </h3>
            <span className="font-mono text-mono-sm text-light-text-secondary dark:text-dark-text-secondary">
              {upcomingRows.length} hrs
            </span>
          </div>

          {upcomingRows.length === 0 ? (
            <div className="flex-1 flex items-center justify-center text-body-sm text-light-text-secondary dark:text-dark-text-secondary py-8">
              Waiting for forecast hourly table entries.
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="border-b border-light-border dark:border-dark-border">
                    <th className="py-2 pr-2 font-label text-label-sm text-light-text-secondary dark:text-dark-text-secondary">
                      Time
                    </th>
                    <th className="py-2 pr-2 font-label text-label-sm text-light-text-secondary dark:text-dark-text-secondary">
                      Temp
                    </th>
                    <th className="py-2 pr-2 font-label text-label-sm text-light-text-secondary dark:text-dark-text-secondary">
                      RH
                    </th>
                    <th className="py-2 font-label text-label-sm text-light-text-secondary dark:text-dark-text-secondary text-right">
                      Rain
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-light-border dark:divide-dark-border">
                  {upcomingRows.map((row, idx) => {
                    const d = parseUtcDate(row.time);
                    const timeStr = isNaN(d.getTime())
                      ? row.time
                      : d.toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" });
                    return (
                      <tr key={idx}>
                        <td className="py-2.5 pr-2 font-mono text-mono-sm tabular-nums text-light-text-secondary dark:text-dark-text-secondary">
                          {timeStr}
                        </td>
                        <td className="py-2.5 pr-2 font-body text-body-sm tabular-nums text-light-on-surface dark:text-dark-on-surface">
                          {row.temperature_2m != null ? `${row.temperature_2m.toFixed(1)}°C` : "--"}
                        </td>
                        <td className="py-2.5 pr-2 font-body text-body-sm tabular-nums text-light-on-surface dark:text-dark-on-surface">
                          {row.relative_humidity_2m != null ? `${row.relative_humidity_2m}%` : "--"}
                        </td>
                        <td className="py-2.5 font-body text-body-sm tabular-nums text-light-on-surface dark:text-dark-on-surface text-right">
                          {row.precipitation != null ? `${row.precipitation.toFixed(1)} mm` : "--"}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
