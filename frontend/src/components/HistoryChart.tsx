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
import { type Reading, type SensorType, SENSOR_LABELS, SENSOR_TYPES } from "../types/api";
import { Card } from "./ui/Card";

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
  air_temperature_c: "#b45309",
  pressure_hpa: "#0f766e",
  illuminance_lux: "#1b4332",
  soil_moisture_pct: "#2d6a4f",
  rain_detected: "#0284c7",
  water_level_pct: "#2563eb",
  rainfall_mm: "#059669",
};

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

  return (
    <Card
      title="Historical Telemetry Synthesis"
      action={
        <div
          role="group"
          aria-label="Time range"
          className="inline-flex gap-1 rounded-md bg-warm-100 dark:bg-[#1a231e] p-0.5 text-xs border border-warm-300 dark:border-[#2b382f]"
        >
          {(["1h", "24h", "7d"] as const).map((r) => (
            <button
              key={r}
              type="button"
              onClick={() => setRange(r)}
              className={`rounded px-2.5 py-1 font-mono text-[11px] transition-colors cursor-pointer ${
                range === r
                  ? "bg-white dark:bg-[#253229] font-semibold text-forest-800 dark:text-forest-200 shadow-xs"
                  : "text-on-surface-variant hover:text-on-surface"
              }`}
            >
              {RANGE_LABELS[r]}
            </button>
          ))}
        </div>
      }
    >
      {isLoading && (
        <div className="flex h-72 items-center justify-center font-mono text-xs text-on-surface-variant">
          <span className="inline-flex items-center gap-2">
            <span className="w-2 h-2 rounded-full bg-forest-600 animate-pulse"></span>
            Loading series...
          </span>
        </div>
      )}
      {isError && (
        <div className="rounded-md border border-red-200 bg-red-50 dark:bg-red-950/40 p-4 text-xs font-mono text-red-700 dark:text-red-300">
          Could not load historical readings.
        </div>
      )}
      {!isLoading && !isError && chartData.length === 0 && (
        <div className="flex h-72 items-center justify-center font-mono text-xs text-on-surface-variant">
          No readings recorded in the selected window.
        </div>
      )}
      {!isLoading && !isError && chartData.length > 0 && (
        <div className="h-72 w-full pt-2">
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
              <Legend
                wrapperStyle={{
                  paddingTop: "12px",
                  fontSize: "11px",
                  fontFamily: "JetBrains Mono",
                }}
              />
              {SENSOR_TYPES.map((type) => (
                <Line
                  key={type}
                  type="monotone"
                  dataKey={type}
                  name={SENSOR_LABELS[type]}
                  stroke={SERIES_COLOR[type]}
                  strokeWidth={1.5}
                  dot={false}
                  connectNulls
                />
              ))}
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}
    </Card>
  );
}
