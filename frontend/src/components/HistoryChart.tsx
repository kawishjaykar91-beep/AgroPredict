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
import {
  type Reading,
  type SensorType,
  SENSOR_LABELS,
  SENSOR_TYPES,
  SENSOR_UNITS,
} from "../types/api";
import { Card } from "./ui/Card";
import { ChartTooltip } from "./ui/ChartTooltip";

type Range = "1h" | "24h" | "7d";

const RANGE_LABELS: Record<Range, string> = {
  "1h": "Last hour",
  "24h": "Last 24 hours",
  "7d": "Last 7 days",
};

const RANGE_MS: Record<Range, number> = {
  "1h": 60 * 60 * 1_000,
  "24h": 24 * 60 * 60 * 1_000,
  "7d": 7 * 24 * 60 * 60 * 1_000,
};

const RANGE_LIMIT: Record<Range, number> = {
  "1h": 720,
  "24h": 2_880,
  "7d": 10_000,
};

const SERIES_COLOR: Record<SensorType, string> = {
  air_temperature_c: "#245C42",
  pressure_hpa: "#68736D",
  illuminance_lux: "#B7791F",
  soil_moisture_pct: "#287A50",
  rain_detected: "#477A91",
  water_level_pct: "#183D2E",
  rainfall_mm: "#477A91",
  rain_raw: "#B7791F",
  water_level_raw: "#477A91",
};

const RIGHT_AXIS_TYPES = new Set<SensorType>([
  "pressure_hpa",
  "illuminance_lux",
  "rain_raw",
  "water_level_raw",
]);

function bucket(readings: Reading[]): Array<Record<string, number | string>> {
  const map = new Map<string, Record<string, number | string>>();
  for (const r of readings) {
    const key = r.timestamp.slice(0, 16);
    const row = map.get(key) ?? { time: key };
    row[r.type] = r.value;
    map.set(key, row);
  }
  return Array.from(map.values()).sort((a, b) => String(a.time).localeCompare(String(b.time)));
}

export function HistoryChart() {
  const [range, setRange] = useState<Range>("24h");

  const fromIso = useMemo(() => new Date(Date.now() - RANGE_MS[range]).toISOString(), [range]);

  const { data, isLoading, isError } = useQuery({
    queryKey: ["readings", "history", range],
    queryFn: ({ signal }) => api.listReadings({ from: fromIso, limit: RANGE_LIMIT[range] }, signal),
    refetchOnWindowFocus: false,
    staleTime: 30_000,
  });

  const chartData = useMemo(() => bucket(data ?? []), [data]);

  const channelSummaries = useMemo(() => {
    const grouped = new Map<SensorType, { values: number[]; latest: number; source: string }>();
    for (const r of data ?? []) {
      const existing = grouped.get(r.type);
      if (existing) {
        existing.values.push(r.value);
        existing.latest = r.value;
      } else {
        grouped.set(r.type, {
          values: [r.value],
          latest: r.value,
          source: r.is_simulated ? "SIMULATED" : r.source === "open-meteo" ? "OPEN-METEO" : "ESP32",
        });
      }
    }
    return Array.from(grouped.entries()).map(([type, info]) => {
      const min = Math.min(...info.values);
      const max = Math.max(...info.values);
      const avg = info.values.reduce((acc, v) => acc + v, 0) / info.values.length;
      return {
        type,
        label: SENSOR_LABELS[type],
        unit: SENSOR_UNITS[type],
        count: info.values.length,
        min,
        avg,
        max,
        latest: info.latest,
        source: info.source,
      };
    });
  }, [data]);

  return (
    <Card
      title="Historical Telemetry Synthesis"
      subtitle="Recorded time series across ESP32 hardware channels, external weather feeds, and simulated moisture."
      action={
        <div
          role="group"
          aria-label="Time range"
          className="inline-flex gap-1 rounded bg-light-surface-section dark:bg-dark-surface-section p-1 border border-light-border dark:border-dark-border"
        >
          {(["1h", "24h", "7d"] as const).map((r) => (
            <button
              key={r}
              type="button"
              onClick={() => setRange(r)}
              className={`rounded-sm px-2.5 py-1 font-label text-label-sm transition-colors cursor-pointer tabular-nums ${range === r
                  ? "bg-light-surface dark:bg-dark-surface text-light-primary dark:text-dark-primary border border-light-border dark:border-dark-border"
                  : "text-light-text-secondary dark:text-dark-text-secondary hover:text-light-on-surface"
                }`}
            >
              {RANGE_LABELS[r]}
            </button>
          ))}
        </div>
      }
    >
      {isLoading && (
        <div className="flex h-72 items-center justify-center font-mono text-mono-sm text-light-text-secondary">
          Loading series...
        </div>
      )}
      {isError && (
        <div className="rounded border border-critical/30 bg-critical-container text-on-critical-container p-4 text-body-sm font-body">
          Could not load historical readings.
        </div>
      )}
      {!isLoading && !isError && chartData.length === 0 && (
        <div className="flex h-72 items-center justify-center font-body text-body-sm text-light-text-secondary">
          No readings recorded in the selected window.
        </div>
      )}
      {!isLoading && !isError && chartData.length > 0 && (
        <div className="space-y-gutter-lg">
          <div className="h-72 w-full rounded bg-light-surface-section/60 dark:bg-dark-surface-section/60 p-2 border border-light-border dark:border-dark-border">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={chartData} margin={{ top: 8, right: 8, left: -12, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E7E2" opacity={0.65} />
                <XAxis
                  dataKey="time"
                  stroke="#89928C"
                  fontSize={11}
                  tickLine={false}
                  interval="preserveStartEnd"
                />
                <YAxis yAxisId="left" stroke="#89928C" fontSize={11} tickLine={false} />
                <YAxis
                  yAxisId="right"
                  orientation="right"
                  stroke="#89928C"
                  fontSize={11}
                  tickLine={false}
                />
                <Tooltip content={<ChartTooltip />} />
                <Legend
                  wrapperStyle={{
                    paddingTop: "10px",
                    fontSize: "11px",
                    fontFamily: "Source Code Pro, monospace",
                  }}
                />
                {SENSOR_TYPES.map((type) => (
                  <Line
                    key={type}
                    yAxisId={RIGHT_AXIS_TYPES.has(type) ? "right" : "left"}
                    type="monotone"
                    dataKey={type}
                    name={SENSOR_LABELS[type]}
                    stroke={SERIES_COLOR[type]}
                    strokeWidth={1.6}
                    dot={false}
                    connectNulls
                  />
                ))}
              </LineChart>
            </ResponsiveContainer>
          </div>

          {channelSummaries.length > 0 && (
            <div className="overflow-x-auto">
              <h3 className="font-label text-label-sm uppercase text-light-text-secondary dark:text-dark-text-secondary mb-2">
                Window Statistical Summary ({RANGE_LABELS[range]})
              </h3>
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="border-b border-light-border dark:border-dark-border bg-light-surface-section dark:bg-dark-surface-section">
                    <th className="py-2 px-2.5 font-label text-label-sm text-light-text-secondary">
                      Channel
                    </th>
                    <th className="py-2 px-2.5 font-label text-label-sm text-light-text-secondary">
                      Source
                    </th>
                    <th className="py-2 px-2.5 font-label text-label-sm text-light-text-secondary text-right">
                      Min
                    </th>
                    <th className="py-2 px-2.5 font-label text-label-sm text-light-text-secondary text-right">
                      Avg
                    </th>
                    <th className="py-2 px-2.5 font-label text-label-sm text-light-text-secondary text-right">
                      Max
                    </th>
                    <th className="py-2 px-2.5 font-label text-label-sm text-light-text-secondary text-right">
                      Samples
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-light-border dark:divide-dark-border font-mono text-mono-sm tabular-nums">
                  {channelSummaries.map((row) => (
                    <tr key={row.type}>
                      <td className="py-2 px-2.5 font-body text-body-sm font-medium text-light-on-surface dark:text-dark-on-surface">
                        {row.label}
                      </td>
                      <td className="py-2 px-2.5 text-light-text-secondary dark:text-dark-text-secondary">
                        {row.source}
                      </td>
                      <td className="py-2 px-2.5 text-right">
                        {row.min.toFixed(1)} {row.unit}
                      </td>
                      <td className="py-2 px-2.5 text-right font-semibold text-light-primary dark:text-dark-primary">
                        {row.avg.toFixed(1)} {row.unit}
                      </td>
                      <td className="py-2 px-2.5 text-right">
                        {row.max.toFixed(1)} {row.unit}
                      </td>
                      <td className="py-2 px-2.5 text-right text-light-text-secondary">
                        {row.count}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </Card>
  );
}
