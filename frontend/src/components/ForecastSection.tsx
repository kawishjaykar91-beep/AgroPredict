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
import { parseUtcDate } from "../utils/time";
import { ChartTooltip } from "./ui/ChartTooltip";
import type { CropRiskSummary } from "../types/api";

type HorizonHours = 24 | 48 | 72;

interface ForecastSectionProps {
  cropId?: string;
  latitude?: number;
  longitude?: number;
}

export function ForecastSection({
  cropId: propCropId,
  latitude: propLat,
  longitude: propLon,
}: ForecastSectionProps) {
  const [horizon, setHorizon] = useState<HorizonHours>(24);

  const { data: config } = useQuery({
    queryKey: ["cropConfig", "default"],
    queryFn: ({ signal }) => api.getCropConfig("default", signal),
    enabled: !propCropId || !propLat || !propLon,
  });

  const cropId = propCropId || config?.crop_id || "rice";
  const latitude = propLat ?? config?.latitude ?? 20.5937;
  const longitude = propLon ?? config?.longitude ?? 78.9629;

  const days = horizon === 24 ? 1 : horizon === 48 ? 2 : 3;

  const {
    data: weatherForecast,
    isLoading: wxLoading,
    isError: wxError,
  } = useQuery({
    queryKey: ["weather", "forecast", latitude, longitude, days],
    queryFn: ({ signal }) => api.getWeatherForecast(latitude, longitude, days, signal),
    staleTime: 60_000,
  });

  const {
    data: riskForecast,
    isLoading: riskLoading,
    isError: riskError,
  } = useQuery({
    queryKey: ["cropRiskForecast", cropId, horizon],
    queryFn: ({ signal }) => api.getCropRiskForecast(cropId, "default", horizon, signal),
    staleTime: 60_000,
  });

  const targetRisk = useMemo(() => {
    if (!riskForecast || riskForecast.length === 0) return null;
    return riskForecast.reduce((prev: CropRiskSummary, curr: CropRiskSummary) => {
      const prevDiff = Math.abs((prev.horizon_hours ?? 0) - horizon);
      const currDiff = Math.abs((curr.horizon_hours ?? 0) - horizon);
      return currDiff < prevDiff ? curr : prev;
    });
  }, [riskForecast, horizon]);

  const weatherSummary = useMemo(() => {
    if (!weatherForecast || weatherForecast.length === 0) return null;
    const now = Date.now();
    const cutoff = now + horizon * 3600_000;
    const filtered = weatherForecast.filter((w) => {
      const t = parseUtcDate(w.time).getTime();
      return t <= cutoff;
    });

    const totalRain = filtered.reduce((acc, curr) => acc + (curr.precipitation || 0), 0);
    const temps = filtered.map((w) => w.temperature_2m).filter((t): t is number => t !== null);
    const minTemp = temps.length ? Math.min(...temps) : null;
    const maxTemp = temps.length ? Math.max(...temps) : null;
    const latestHour = filtered[filtered.length - 1];

    return {
      totalRain,
      minTemp,
      maxTemp,
      endTemp: latestHour?.temperature_2m ?? null,
      endHumidity: latestHour?.relative_humidity_2m ?? null,
      pointCount: filtered.length,
    };
  }, [weatherForecast, horizon]);

  const chartData = useMemo(() => {
    if (!weatherForecast) return [];
    const now = Date.now();
    const cutoff = now + horizon * 3600_000;

    const riskMap = new Map<string, number>();
    for (const rf of riskForecast ?? []) {
      if (!rf.assessed_at) continue;
      const key = rf.assessed_at.slice(0, 13);
      const avgSuitability =
        rf.diseases?.length > 0
          ? rf.diseases.reduce((acc, d) => acc + (d.suitability_score ?? 0), 0) / rf.diseases.length
          : rf.overall_risk === "high" || rf.overall_risk === "very_high"
            ? 80
            : rf.overall_risk === "moderate"
              ? 50
              : 20;
      riskMap.set(key, Math.round(avgSuitability));
    }

    return weatherForecast
      .filter((w) => {
        const t = parseUtcDate(w.time).getTime();
        return t <= cutoff;
      })
      .map((w) => {
        const d = parseUtcDate(w.time);
        const key = w.time.slice(0, 13);
        const suitability = riskMap.get(key) ?? null;
        return {
          time: `${d.getMonth() + 1}/${d.getDate()} ${d.getHours().toString().padStart(2, "0")}:00`,
          temp: w.temperature_2m,
          humidity: w.relative_humidity_2m,
          rain: w.precipitation,
          riskScore: suitability,
        };
      });
  }, [weatherForecast, riskForecast, horizon]);

  const getRiskColorClass = (riskLevel?: string) => {
    return (
      {
        low: "bg-success-container text-on-success-container border-success/30",
        moderate: "bg-warning-container text-on-warning-container border-warning/30",
        high: "bg-critical-container text-on-critical-container border-critical/30",
        very_high: "bg-critical text-on-critical border-critical",
      }[riskLevel || ""] ||
      "bg-light-surface-section text-light-text-secondary border-light-border dark:bg-dark-surface-section dark:text-dark-text-secondary"
    );
  };

  const isLoading = wxLoading || riskLoading;
  const isError = wxError || riskError;

  return (
    <div className="rounded-lg border border-light-border dark:border-dark-border bg-light-surface dark:bg-dark-surface p-gutter-lg space-y-gutter-lg">
      {/* Header + Segmented Horizon Tabs */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-light-border dark:border-dark-border pb-3">
        <div>
          <h3 className="font-headline text-headline-sm text-light-on-surface dark:text-dark-on-surface">
            Environmental &amp; Disease Suitability Horizon (+{horizon}h)
          </h3>
          <p className="font-body text-body-sm text-light-text-secondary dark:text-dark-text-secondary mt-0.5">
            Distinguishes local baseline readings from Open-Meteo future weather inputs and projected disease risk.
          </p>
        </div>

        <div
          role="group"
          aria-label="Forecast horizon selection"
          className="inline-flex items-center gap-1 p-1 rounded bg-light-surface-section dark:bg-dark-surface-section border border-light-border dark:border-dark-border"
        >
          {([24, 48, 72] as const).map((h) => (
            <button
              key={h}
              type="button"
              aria-pressed={horizon === h}
              onClick={() => setHorizon(h)}
              className={`px-3 py-1.5 rounded-sm font-label text-label-md transition-colors duration-state-change cursor-pointer tabular-nums ${
                horizon === h
                  ? "bg-light-surface dark:bg-dark-surface text-light-primary dark:text-dark-primary border border-light-border dark:border-dark-border"
                  : "text-light-text-secondary dark:text-dark-text-secondary hover:text-light-on-surface"
              }`}
            >
              +{h}h ({h === 24 ? "1 Day" : h === 48 ? "2 Days" : "3 Days"})
            </button>
          ))}
        </div>
      </div>

      {/* 4 Horizon Metric Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-gutter-md">
        <div className="rounded-lg border border-light-border dark:border-dark-border bg-light-surface-section dark:bg-dark-surface-section p-3.5 flex flex-col justify-between gap-1">
          <span className="font-label text-label-sm uppercase text-light-text-secondary dark:text-dark-text-secondary">
            +{horizon}h Expected Temp
          </span>
          <div className="flex items-baseline gap-2">
            <span className="font-headline text-headline-lg text-light-on-surface dark:text-dark-on-surface tabular-nums">
              {weatherSummary?.endTemp !== null && weatherSummary?.endTemp !== undefined
                ? `${weatherSummary.endTemp.toFixed(1)}°C`
                : "--"}
            </span>
            <span className="font-mono text-mono-sm text-light-text-secondary dark:text-dark-text-secondary">
              RH {weatherSummary?.endHumidity ?? "--"}%
            </span>
          </div>
          <span className="font-mono text-mono-sm text-light-text-secondary dark:text-dark-text-secondary tabular-nums">
            Range: {weatherSummary?.minTemp ?? "--"}°C to {weatherSummary?.maxTemp ?? "--"}°C
          </span>
        </div>

        <div className="rounded-lg border border-light-border dark:border-dark-border bg-light-surface-section dark:bg-dark-surface-section p-3.5 flex flex-col justify-between gap-1">
          <span className="font-label text-label-sm uppercase text-light-text-secondary dark:text-dark-text-secondary">
            +{horizon}h Cumulative Rain
          </span>
          <span className="font-headline text-headline-lg text-information tabular-nums">
            {weatherSummary?.totalRain !== undefined
              ? `${weatherSummary.totalRain.toFixed(1)} mm`
              : "--"}
          </span>
          <span className="font-mono text-mono-sm text-light-text-secondary dark:text-dark-text-secondary tabular-nums">
            Window: {weatherSummary?.pointCount ?? 0} hourly slots
          </span>
        </div>

        <div className="rounded-lg border border-light-border dark:border-dark-border bg-light-surface-section dark:bg-dark-surface-section p-3.5 flex flex-col justify-between gap-1">
          <span className="font-label text-label-sm uppercase text-light-text-secondary dark:text-dark-text-secondary">
            +{horizon}h Thermal Stress
          </span>
          <span
            className={`font-headline text-headline-sm capitalize ${
              targetRisk?.heat_stress === "lethal_heat_shock" ||
              targetRisk?.heat_stress === "severe_heat_stress"
                ? "text-critical"
                : targetRisk?.heat_stress === "mild_heat_stress"
                  ? "text-warning"
                  : "text-success dark:text-dark-primary"
            }`}
          >
            {targetRisk?.heat_stress ? targetRisk.heat_stress.replace(/_/g, " ") : "Optimal"}
          </span>
          <span className="font-body text-body-sm text-light-text-secondary dark:text-dark-text-secondary truncate">
            {targetRisk?.heat_stress_detail || "Within physiological envelope"}
          </span>
        </div>

        <div className="rounded-lg border border-light-border dark:border-dark-border bg-light-surface-section dark:bg-dark-surface-section p-3.5 flex flex-col justify-between gap-1">
          <span className="font-label text-label-sm uppercase text-light-text-secondary dark:text-dark-text-secondary">
            +{horizon}h Disease Suitability
          </span>
          <div>
            <span
              className={`inline-flex font-label text-label-md uppercase px-2.5 py-0.5 rounded border ${getRiskColorClass(
                targetRisk?.overall_risk,
              )}`}
            >
              {targetRisk?.overall_risk ? targetRisk.overall_risk.replace(/_/g, " ") : "Low"}
            </span>
          </div>
          <span className="font-mono text-mono-sm text-light-text-secondary dark:text-dark-text-secondary truncate">
            {targetRisk?.uncertainty_note || `Horizon: +${horizon} hours`}
          </span>
        </div>
      </div>

      {/* Main Forecast Layout: Chart (2 cols) + Provenance Breakdown (1 col) */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-gutter-lg items-stretch">
        <div className="lg:col-span-2 flex flex-col gap-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h4 className="font-headline text-headline-sm text-light-on-surface dark:text-dark-on-surface">
              +{horizon}-Hour Suitability &amp; Weather Trajectory
            </h4>
            <span className="font-mono text-mono-sm px-2 py-0.5 rounded-xs bg-info-container text-on-info-container">
              FORECAST CALCULATION
            </span>
          </div>

          {isLoading && (
            <div className="flex h-60 items-center justify-center rounded border border-light-border dark:border-dark-border bg-light-surface-section dark:bg-dark-surface-section font-mono text-mono-sm text-light-text-secondary">
              Computing predictive horizon series (+{horizon}h)...
            </div>
          )}

          {isError && (
            <div className="rounded border border-critical/30 bg-critical-container text-on-critical-container p-4 text-body-sm font-body">
              Forecast data unavailable for +{horizon}h horizon. Check Open-Meteo connection.
            </div>
          )}

          {!isLoading && !isError && chartData.length === 0 && (
            <div className="flex h-60 items-center justify-center rounded border border-light-border dark:border-dark-border bg-light-surface-section dark:bg-dark-surface-section font-body text-body-sm text-light-text-secondary">
              No forecast predictions available for this sector horizon.
            </div>
          )}

          {!isLoading && !isError && chartData.length > 0 && (
            <div className="h-60 w-full rounded bg-light-surface-section/60 dark:bg-dark-surface-section/60 p-2 border border-light-border dark:border-dark-border">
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
                  <Line
                    type="monotone"
                    dataKey="riskScore"
                    name="Avg Pathogen Suitability (%)"
                    stroke="#B7791F"
                    strokeWidth={2}
                    strokeDasharray="4 2"
                    dot={false}
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        {/* Input & Provenance Breakdown */}
        <aside className="flex flex-col gap-3">
          <h4 className="font-headline text-headline-sm text-light-on-surface dark:text-dark-on-surface">
            Input &amp; Provenance Breakdown
          </h4>
          <div className="p-3 rounded bg-success-container text-on-success-container">
            <span className="font-mono text-mono-sm uppercase font-semibold">
              1. Local Sensors (Held Constant)
            </span>
            <p className="font-body text-body-sm mt-1">
              Soil moisture &amp; station sensor channels are not forecasted by weather APIs and remain held at their latest baseline.
            </p>
          </div>
          <div className="p-3 rounded bg-info-container text-on-info-container">
            <span className="font-mono text-mono-sm uppercase font-semibold">
              2. Future Weather Inputs (External)
            </span>
            <p className="font-body text-body-sm mt-1">
              Open-Meteo +{horizon}h window: {weatherSummary?.minTemp ?? "--"}–
              {weatherSummary?.maxTemp ?? "--"} °C, {weatherSummary?.endHumidity ?? "--"}% RH end-of-window,{" "}
              {weatherSummary?.totalRain !== undefined
                ? `${weatherSummary.totalRain.toFixed(1)} mm`
                : "--"}{" "}
              total rain.
            </p>
          </div>
          <div className="p-3 rounded bg-light-surface-section dark:bg-dark-surface-section border border-light-border dark:border-dark-border">
            <span className="font-mono text-mono-sm uppercase font-semibold text-light-on-surface dark:text-dark-on-surface">
              3. Forecast Confidence
            </span>
            <p className="font-body text-body-sm text-light-text-secondary dark:text-dark-text-secondary mt-1">
              {horizon > 48
                ? "Indicative prognosis (>48h): higher meteorological uncertainty."
                : "Short-range forecast window (<=48h); suitability is environmental favorability only, not confirmed infection."}
            </p>
          </div>
        </aside>
      </div>
    </div>
  );
}
