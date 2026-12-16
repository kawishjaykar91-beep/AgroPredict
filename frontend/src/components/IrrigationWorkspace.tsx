import { useQuery } from "@tanstack/react-query";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api } from "../api/endpoints";
import { Actuators } from "./Actuators";
import { ChartTooltip } from "./ui/ChartTooltip";
import { formatRelativeTime } from "../utils/time";
import type { Reading, SensorType } from "../types/api";

export interface IrrigationWorkspaceProps {
  cropId?: string;
  growthStage?: string;
}

export function IrrigationWorkspace({
  cropId: propCropId,
  growthStage: propGrowthStage,
}: IrrigationWorkspaceProps = {}) {
  const { data: config } = useQuery({
    queryKey: ["cropConfig", "default"],
    queryFn: ({ signal }) => api.getCropConfig("default", signal),
    enabled: !propCropId || !propGrowthStage,
  });

  const cropId = propCropId || config?.crop_id || "rice";
  const growthStage = propGrowthStage || config?.growth_stage || "vegetative";

  const { data: irrigation, isLoading, isError } = useQuery({
    queryKey: ["irrigationAdvisory", cropId, growthStage, "default"],
    queryFn: ({ signal }) => api.getIrrigationAdvisory(cropId, growthStage, "default", signal),
    refetchInterval: 30_000,
    staleTime: 10_000,
  });

  const { data: readings } = useQuery({
    queryKey: ["readings", "latest"],
    queryFn: ({ signal }) => api.latestReadings(signal),
    refetchInterval: 3_000,
    staleTime: 1_000,
  });

  const readingsByType = new Map<SensorType, Reading>();
  for (const r of readings ?? []) {
    readingsByType.set(r.type, r);
  }

  const rawWaterLevel = readingsByType.get("water_level_raw");
  const pctWaterLevel = readingsByType.get("water_level_pct");

  if (isLoading) {
    return (
      <div className="flex h-48 items-center justify-center rounded-lg border border-light-border dark:border-dark-border bg-light-surface dark:bg-dark-surface font-mono text-mono-sm text-light-text-secondary">
        Calculating FAO-56 Penman-Monteith Evapotranspiration &amp; Water Balance...
      </div>
    );
  }

  if (isError || !irrigation) {
    return (
      <div className="rounded-lg border border-critical/30 bg-critical-container text-on-critical-container p-4 text-body-sm font-body">
        Irrigation intelligence service is temporarily unavailable. Check backend connection.
      </div>
    );
  }

  const urgencyBadgeColor =
    irrigation.urgency === "high"
      ? "bg-critical-container text-on-critical-container border-critical/30"
      : irrigation.urgency === "medium"
        ? "bg-warning-container text-on-warning-container border-warning/30"
        : "bg-success-container text-on-success-container border-success/30";

  const waterBalanceChartData = (irrigation.forecast_days ?? []).map((day, idx) => ({
    label: idx === 0 ? `${day.date} (Today)` : idx === 1 ? `${day.date} (+24h)` : `${day.date} (+48h)`,
    etc: Number(day.etc_mm.toFixed(2)),
    effRain: Number(day.effective_precip_mm.toFixed(2)),
    netNeed: Number(day.net_water_demand_mm.toFixed(2)),
  }));

  return (
    <div className="space-y-gutter-lg">
      {/* 1. Formula Header & Actionable Advisory */}
      <div className="rounded-lg border border-light-border dark:border-dark-border bg-light-surface dark:bg-dark-surface p-gutter-lg space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-light-border dark:border-dark-border pb-3">
          <div>
            <h3 className="font-headline text-headline-sm text-light-on-surface dark:text-dark-on-surface">
              FAO-56 Evapotranspiration &amp; Water Balance
            </h3>
            <p className="font-mono text-mono-md text-light-primary dark:text-dark-primary mt-0.5 tabular-nums">
              ETc = ET₀ × Kc ({irrigation.etc_today_mm.toFixed(2)} mm/day ={" "}
              {irrigation.et0_today_mm.toFixed(2)} × {irrigation.kc.toFixed(2)}) ·{" "}
              <span className="capitalize text-light-text-secondary dark:text-dark-text-secondary">
                {irrigation.crop_name} · {irrigation.growth_stage.replace(/_/g, " ")}
              </span>
            </p>
          </div>

          <span className={`px-3 py-1 rounded font-label text-label-sm uppercase border ${urgencyBadgeColor}`}>
            {irrigation.irrigation_recommended ? "Irrigation Recommended" : "Adequate Moisture"} ·{" "}
            {irrigation.urgency} Urgency
          </span>
        </div>

        <div className="rounded bg-light-surface-section dark:bg-dark-surface-section border border-light-border dark:border-dark-border p-3.5 text-body-md text-light-on-surface dark:text-dark-on-surface">
          <span className="font-mono text-mono-sm uppercase font-semibold text-light-primary dark:text-dark-primary block mb-1">
            Actionable Irrigation Advisory
          </span>
          {irrigation.advisory_message}
        </div>
      </div>

      {/* 2. Core Hydrological Metrics */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-gutter-md">
        <article className="rounded-lg border border-light-border dark:border-dark-border bg-light-surface dark:bg-dark-surface p-gutter-lg flex flex-col justify-between gap-1.5">
          <span className="font-label text-label-sm uppercase text-light-text-secondary dark:text-dark-text-secondary">
            Reference ET₀
          </span>
          <div className="flex items-baseline gap-1.5">
            <span className="font-display text-[30px] leading-[36px] font-bold text-light-on-surface dark:text-dark-on-surface tabular-nums">
              {irrigation.et0_today_mm.toFixed(1)}
            </span>
            <span className="font-body text-body-sm text-light-text-secondary dark:text-dark-text-secondary">
              mm/day
            </span>
          </div>
          <span className="font-mono text-mono-sm text-light-text-secondary dark:text-dark-text-secondary truncate" title={irrigation.et0_source}>
            Source: {irrigation.et0_source}
          </span>
        </article>

        <article className="rounded-lg border border-light-border dark:border-dark-border bg-light-surface dark:bg-dark-surface p-gutter-lg flex flex-col justify-between gap-1.5">
          <span className="font-label text-label-sm uppercase text-light-text-secondary dark:text-dark-text-secondary">
            Crop Water Demand (ETc)
          </span>
          <div className="flex items-baseline gap-1.5">
            <span className="font-display text-[30px] leading-[36px] font-bold text-light-primary dark:text-dark-primary tabular-nums">
              {irrigation.etc_today_mm.toFixed(1)}
            </span>
            <span className="font-body text-body-sm text-light-text-secondary dark:text-dark-text-secondary">
              mm/day
            </span>
          </div>
          <span className="font-mono text-mono-sm text-light-text-secondary dark:text-dark-text-secondary tabular-nums">
            Stage Kc = {irrigation.kc.toFixed(2)}
          </span>
        </article>

        <article className="rounded-lg border border-light-border dark:border-dark-border bg-light-surface dark:bg-dark-surface p-gutter-lg flex flex-col justify-between gap-1.5">
          <span className="font-label text-label-sm uppercase text-light-text-secondary dark:text-dark-text-secondary">
            Observed Rainfall (Today)
          </span>
          <div className="flex items-baseline gap-1.5">
            <span className="font-display text-[30px] leading-[36px] font-bold text-information tabular-nums">
              {irrigation.precipitation_today_mm.toFixed(1)}
            </span>
            <span className="font-body text-body-sm text-light-text-secondary dark:text-dark-text-secondary">
              mm
            </span>
          </div>
          <span className="font-mono text-mono-sm text-light-text-secondary dark:text-dark-text-secondary tabular-nums">
            Today net demand: {irrigation.net_water_demand_today_mm.toFixed(1)} mm
          </span>
        </article>

        <article className="rounded-lg border border-light-border dark:border-dark-border bg-light-surface dark:bg-dark-surface p-gutter-lg flex flex-col justify-between gap-1.5">
          <span className="font-label text-label-sm uppercase text-light-text-secondary dark:text-dark-text-secondary">
            3-Day Net Water Demand
          </span>
          <div className="flex items-baseline gap-1.5">
            <span className="font-display text-[30px] leading-[36px] font-bold text-light-on-surface dark:text-dark-on-surface tabular-nums">
              {irrigation.forecast_net_water_demand_3day_mm.toFixed(1)}
            </span>
            <span className="font-body text-body-sm text-light-text-secondary dark:text-dark-text-secondary">
              mm
            </span>
          </div>
          <span className="font-mono text-mono-sm text-light-text-secondary dark:text-dark-text-secondary tabular-nums">
            3-Day ETc total: {irrigation.forecast_etc_3day_mm.toFixed(1)} mm
          </span>
        </article>
      </div>

      {/* 3. Real 3-Day Water Balance Chart + Breakdown Table */}
      <div className="rounded-lg border border-light-border dark:border-dark-border bg-light-surface dark:bg-dark-surface p-gutter-lg space-y-gutter-lg">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-light-border dark:border-dark-border pb-3">
          <div>
            <h3 className="font-headline text-headline-sm text-light-on-surface dark:text-dark-on-surface">
              3-Day Water Balance Projection
            </h3>
            <p className="font-body text-body-sm text-light-text-secondary dark:text-dark-text-secondary">
              Methodology: FAO-56 Penman-Monteith ET₀ + USDA-SCS Effective Rain estimate
            </p>
          </div>
        </div>

        {waterBalanceChartData.length > 0 && (
          <div className="h-56 w-full rounded bg-light-surface-section/60 dark:bg-dark-surface-section/60 p-2 border border-light-border dark:border-dark-border">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={waterBalanceChartData} margin={{ top: 8, right: 12, left: -12, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E7E2" opacity={0.65} />
                <XAxis dataKey="label" stroke="#89928C" fontSize={11} tickLine={false} />
                <YAxis stroke="#89928C" fontSize={11} tickLine={false} unit=" mm" />
                <Tooltip content={<ChartTooltip />} />
                <Legend
                  wrapperStyle={{
                    paddingTop: "8px",
                    fontSize: "11px",
                    fontFamily: "Source Code Pro, monospace",
                  }}
                />
                <Bar dataKey="etc" name="Crop ETc (mm)" fill="#245C42" radius={[4, 4, 0, 0]} />
                <Bar dataKey="effRain" name="Effective Rain Pe (mm)" fill="#477A91" radius={[4, 4, 0, 0]} />
                <Bar dataKey="netNeed" name="Net Water Need (mm)" fill="#B7791F" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}

        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-light-border dark:border-dark-border bg-light-surface-section dark:bg-dark-surface-section">
                <th className="py-2.5 px-3 font-label text-label-sm text-light-text-secondary dark:text-dark-text-secondary">
                  Forecast Date
                </th>
                <th className="py-2.5 px-3 font-label text-label-sm text-light-text-secondary dark:text-dark-text-secondary">
                  Reference ET₀
                </th>
                <th className="py-2.5 px-3 font-label text-label-sm text-light-text-secondary dark:text-dark-text-secondary">
                  Stage Kc
                </th>
                <th className="py-2.5 px-3 font-label text-label-sm text-light-text-secondary dark:text-dark-text-secondary">
                  Crop ETc
                </th>
                <th className="py-2.5 px-3 font-label text-label-sm text-light-text-secondary dark:text-dark-text-secondary">
                  Forecast Precip
                </th>
                <th className="py-2.5 px-3 font-label text-label-sm text-light-text-secondary dark:text-dark-text-secondary">
                  Effective Rain (Pe)
                </th>
                <th className="py-2.5 px-3 font-label text-label-sm text-light-text-secondary dark:text-dark-text-secondary text-right">
                  Net Water Need
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-light-border dark:divide-dark-border font-mono text-mono-sm tabular-nums">
              {irrigation.forecast_days && irrigation.forecast_days.length > 0 ? (
                irrigation.forecast_days.map((day, idx) => (
                  <tr key={idx} className="hover:bg-light-surface-subtle/60 dark:hover:bg-dark-surface-subtle/60">
                    <td className="py-2.5 px-3 font-semibold text-light-on-surface dark:text-dark-on-surface">
                      {day.date} {idx === 0 ? "(Today)" : idx === 1 ? "(+24h)" : "(+48h)"}
                    </td>
                    <td className="py-2.5 px-3 text-light-text-secondary dark:text-dark-text-secondary">
                      {day.et0_mm.toFixed(1)} mm
                    </td>
                    <td className="py-2.5 px-3 text-light-text-secondary dark:text-dark-text-secondary">
                      {day.kc.toFixed(2)}
                    </td>
                    <td className="py-2.5 px-3 font-semibold text-light-primary dark:text-dark-primary">
                      {day.etc_mm.toFixed(1)} mm
                    </td>
                    <td className="py-2.5 px-3 text-information">{day.precipitation_mm.toFixed(1)} mm</td>
                    <td className="py-2.5 px-3 text-information">{day.effective_precip_mm.toFixed(1)} mm</td>
                    <td className="py-2.5 px-3 text-right font-bold text-light-on-surface dark:text-dark-on-surface">
                      {day.net_water_demand_mm.toFixed(1)} mm
                    </td>
                  </tr>
                ))
              ) : (
                <tr>
                  <td colSpan={7} className="py-4 text-center text-light-text-secondary">
                    3-day daily projection data is currently unavailable.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* 4. Soil Moisture (SIMULATED) & Reservoir Water Level (PHYSICAL, PROVISIONAL) */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-gutter-lg">
        <article className="rounded-lg border border-light-border dark:border-dark-border bg-light-surface dark:bg-dark-surface p-gutter-lg flex flex-col justify-between gap-3">
          <div>
            <div className="flex items-center justify-between gap-2 border-b border-light-border dark:border-dark-border pb-2.5 mb-3">
              <h3 className="font-headline text-headline-sm text-light-on-surface dark:text-dark-on-surface">
                Root-Zone Soil Moisture
              </h3>
              <span className="font-mono text-mono-sm px-2 py-0.5 rounded-xs bg-warning-container text-on-warning-container">
                SIMULATED
              </span>
            </div>
            <div className="flex items-baseline gap-2">
              <span className="font-display text-[32px] leading-[38px] font-bold text-light-on-surface dark:text-dark-on-surface tabular-nums">
                {irrigation.soil_moisture_pct !== null
                  ? `${irrigation.soil_moisture_pct.toFixed(1)}%`
                  : "Unavailable"}
              </span>
              <span className="font-mono text-mono-sm text-light-text-secondary dark:text-dark-text-secondary">
                Optimal Band: {irrigation.optimal_soil_moisture_min.toFixed(0)}% –{" "}
                {irrigation.optimal_soil_moisture_max.toFixed(0)}%
              </span>
            </div>
            <p className="font-body text-body-sm text-light-text-secondary dark:text-dark-text-secondary mt-2">
              {irrigation.moisture_detail}
            </p>
          </div>
          <footer className="pt-2.5 border-t border-light-border dark:border-dark-border flex items-center justify-between font-mono text-mono-sm text-light-text-secondary dark:text-dark-text-secondary tabular-nums">
            <span>Source: {irrigation.soil_moisture_source}</span>
            <span>Updated {formatRelativeTime(irrigation.soil_moisture_timestamp)}</span>
          </footer>
        </article>

        <article className="rounded-lg border border-light-border dark:border-dark-border bg-light-surface dark:bg-dark-surface p-gutter-lg flex flex-col justify-between gap-3">
          <div>
            <div className="flex items-center justify-between gap-2 border-b border-light-border dark:border-dark-border pb-2.5 mb-3">
              <h3 className="font-headline text-headline-sm text-light-on-surface dark:text-dark-on-surface">
                Reservoir &amp; Basin Water Level
              </h3>
              <span className="font-mono text-mono-sm px-2 py-0.5 rounded-xs bg-success-container text-on-success-container">
                PHYSICAL · PROVISIONAL
              </span>
            </div>
            <div className="flex items-baseline gap-2">
              <span className="font-display text-[32px] leading-[38px] font-bold text-light-on-surface dark:text-dark-on-surface tabular-nums">
                {pctWaterLevel ? `${pctWaterLevel.value.toFixed(1)}%` : "-- %"}
              </span>
              {rawWaterLevel && (
                <span className="font-mono text-mono-sm text-light-text-secondary dark:text-dark-text-secondary tabular-nums">
                  (ADC Raw: {Math.round(rawWaterLevel.value)})
                </span>
              )}
            </div>
            <p className="font-body text-body-sm text-light-text-secondary dark:text-dark-text-secondary mt-2">
              Hardware water-level probe percentage is provisional until calibrated against empty and full physical reservoir depth.
            </p>
          </div>
          <footer className="pt-2.5 border-t border-light-border dark:border-dark-border flex items-center justify-between font-mono text-mono-sm text-light-text-secondary dark:text-dark-text-secondary tabular-nums">
            <span>Sensor: #{pctWaterLevel?.sensor_id || "esp32-water"}</span>
            <span>{pctWaterLevel ? `Updated ${formatRelativeTime(pctWaterLevel.timestamp)}` : "No stream"}</span>
          </footer>
        </article>
      </div>

      {/* 5. Actuator Controls */}
      <Actuators />

      {/* 6. Scientific Citations */}
      <div className="rounded-lg border border-light-border dark:border-dark-border bg-light-surface-section dark:bg-dark-surface-section p-3.5 font-mono text-mono-sm text-light-text-secondary dark:text-dark-text-secondary">
        <strong className="text-light-on-surface dark:text-dark-on-surface block mb-0.5">
          Scientific Citations &amp; Provenance:
        </strong>
        {irrigation.citations}
      </div>
    </div>
  );
}
