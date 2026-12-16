import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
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
import { api } from "../api/endpoints";
import { type Reading, type SensorType, SENSOR_LABELS } from "../types/api";
import { ChartTooltip } from "./ui/ChartTooltip";

const SENSOR_SERIES_CONFIG: Record<
  string,
  { label: string; unit: string; color: string; yAxisId: "left" | "right" }
> = {
  air_temperature_c: {
    label: "Air Temp (BMP280)",
    unit: "°C",
    color: "#245C42",
    yAxisId: "left",
  },
  soil_moisture_pct: {
    label: "Soil Moisture (Sim.)",
    unit: "%",
    color: "#287A50",
    yAxisId: "left",
  },
  water_level_pct: {
    label: "Water Level",
    unit: "%",
    color: "#477A91",
    yAxisId: "left",
  },
  rain_raw: {
    label: "Surface Wetness (HW-103 ADC)",
    unit: "ADC",
    color: "#B7791F",
    yAxisId: "right",
  },
  illuminance_lux: {
    label: "Light (BH1750)",
    unit: "lx",
    color: "#C0443E",
    yAxisId: "right",
  },
  pressure_hpa: {
    label: "Pressure (BMP280)",
    unit: "hPa",
    color: "#68736D",
    yAxisId: "right",
  },
};

function bucketReadings(readings: Reading[]): Array<Record<string, number | string>> {
  const map = new Map<string, Record<string, number | string>>();
  for (const r of readings) {
    if (!r.timestamp) continue;
    const key = r.timestamp.slice(11, 16);
    const row = map.get(key) ?? { time: key };
    row[r.type] = r.value;
    map.set(key, row);
  }
  return Array.from(map.values()).sort((a, b) => String(a.time).localeCompare(String(b.time)));
}

export function LiveSensorHistoryGraph() {
  const [activeSensors, setActiveSensors] = useState<Record<string, boolean>>({
    air_temperature_c: true,
    soil_moisture_pct: true,
    water_level_pct: true,
    rain_raw: false,
    illuminance_lux: false,
    pressure_hpa: false,
  });

  const fromIso = useMemo(() => new Date(Date.now() - 60 * 60 * 1000).toISOString(), []);

  const { data, isLoading, isError } = useQuery({
    queryKey: ["readings", "history", "1h"],
    queryFn: ({ signal }) => api.listReadings({ from: fromIso, limit: 720 }, signal),
    refetchInterval: 10_000,
    staleTime: 3_000,
  });

  const chartData = useMemo(() => bucketReadings(data ?? []), [data]);

  const toggleSensor = (sensorKey: string) => {
    setActiveSensors((prev) => ({
      ...prev,
      [sensorKey]: !prev[sensorKey],
    }));
  };

  const hasRightAxis = Object.entries(SENSOR_SERIES_CONFIG).some(
    ([key, cfg]) => cfg.yAxisId === "right" && activeSensors[key],
  );

  return (
    <div className="rounded-lg border border-light-border dark:border-dark-border bg-light-surface dark:bg-dark-surface p-gutter-lg">
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-light-border dark:border-dark-border pb-3 mb-4">
        <div>
          <h3 className="font-headline text-headline-sm text-light-on-surface dark:text-dark-on-surface flex items-center gap-2">
            <span className="material-symbols-outlined text-[18px] text-light-primary dark:text-dark-primary" aria-hidden="true">
              timeline
            </span>
            <span>Live Sensor Trend (Last 60 Minutes)</span>
          </h3>
          <p className="font-body text-body-sm text-light-text-secondary dark:text-dark-text-secondary mt-0.5">
            Real-time readings synchronized via WebSocket. Left axis: °C / % · Right axis: ADC / hPa / lx.
          </p>
        </div>

        <div className="flex items-center gap-1.5 flex-wrap">
          {Object.entries(SENSOR_SERIES_CONFIG).map(([key, cfg]) => {
            const active = activeSensors[key] ?? false;
            return (
              <button
                key={key}
                type="button"
                aria-pressed={active}
                onClick={() => toggleSensor(key)}
                className={`px-2.5 py-1 rounded font-label text-label-sm transition-colors duration-state-change border cursor-pointer inline-flex items-center gap-1.5 ${
                  active
                    ? "bg-light-primary-container dark:bg-dark-primary-container text-light-on-primary-container dark:text-dark-on-primary-container border-light-primary/40 dark:border-dark-primary/40"
                    : "bg-light-surface-section dark:bg-dark-surface-section text-light-text-secondary dark:text-dark-text-secondary border-light-border dark:border-dark-border hover:text-light-on-surface"
                }`}
              >
                <span
                  className="w-2 h-2 rounded-full inline-block shrink-0"
                  style={{ backgroundColor: active ? cfg.color : "#89928C" }}
                />
                <span>{SENSOR_LABELS[key as SensorType] || key}</span>
              </button>
            );
          })}
        </div>
      </div>

      {isLoading && (
        <div className="flex h-56 items-center justify-center font-mono text-mono-sm text-light-text-secondary dark:text-dark-text-secondary">
          Streaming live telemetry records...
        </div>
      )}

      {isError && (
        <div className="rounded border border-critical/30 bg-critical-container text-on-critical-container p-3 text-body-sm font-body">
          Failed to load live telemetry time series.
        </div>
      )}

      {!isLoading && !isError && chartData.length === 0 && (
        <div className="flex h-56 items-center justify-center font-body text-body-sm text-light-text-secondary dark:text-dark-text-secondary">
          Waiting for live sensor readings from physical ESP32 or simulator...
        </div>
      )}

      {!isLoading && !isError && chartData.length > 0 && (
        <div className="h-60 w-full rounded bg-light-surface-section/60 dark:bg-dark-surface-section/60 p-2 border border-light-border dark:border-dark-border">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={chartData} margin={{ top: 8, right: hasRightAxis ? 8 : 12, left: -10, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#E2E7E2" opacity={0.65} />
              <XAxis
                dataKey="time"
                stroke="#89928C"
                fontSize={11}
                tickLine={false}
                interval="preserveStartEnd"
              />
              <YAxis
                yAxisId="left"
                stroke="#89928C"
                fontSize={11}
                tickLine={false}
              />
              {hasRightAxis && (
                <YAxis
                  yAxisId="right"
                  orientation="right"
                  stroke="#89928C"
                  fontSize={11}
                  tickLine={false}
                />
              )}
              <Tooltip content={<ChartTooltip />} />
              <Legend
                wrapperStyle={{
                  paddingTop: "8px",
                  fontSize: "11px",
                  fontFamily: "Source Code Pro, monospace",
                }}
              />
              {Object.entries(SENSOR_SERIES_CONFIG).map(([key, cfg]) => {
                if (!activeSensors[key]) return null;
                return (
                  <Line
                    key={key}
                    yAxisId={cfg.yAxisId}
                    type="monotone"
                    dataKey={key}
                    name={`${cfg.label} (${cfg.unit})`}
                    stroke={cfg.color}
                    strokeWidth={2}
                    dot={false}
                    connectNulls
                    isAnimationActive={false}
                  />
                );
              })}
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}

      <footer className="mt-3 pt-2.5 border-t border-light-border dark:border-dark-border font-mono text-mono-sm text-light-text-secondary dark:text-dark-text-secondary flex flex-wrap items-center justify-between gap-2 tabular-nums">
        <span>Points rendered: {chartData.length}</span>
        <span>HW-103 = surface wetness ADC · Soil moisture = SIMULATED</span>
      </footer>
    </div>
  );
}
