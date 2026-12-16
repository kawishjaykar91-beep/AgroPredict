import { useQuery } from "@tanstack/react-query";
import { api } from "../api/endpoints";
import { LiveReadings } from "./LiveReadings";
import { WeatherAndForecast } from "./WeatherAndForecast";

interface OverviewWorkspaceProps {
  onNavigateTab?: (tab: "overview" | "crop-intel" | "irrigation" | "analytics") => void;
}

export function OverviewWorkspace({ onNavigateTab }: OverviewWorkspaceProps) {
  const { data: config } = useQuery({
    queryKey: ["cropConfig", "default"],
    queryFn: ({ signal }) => api.getCropConfig("default", signal),
  });

  const cropId = config?.crop_id || "rice";
  const growthStage = config?.growth_stage || "vegetative";

  const { data: risk } = useQuery({
    queryKey: ["cropRisk", cropId],
    queryFn: ({ signal }) => api.getCropRisk(cropId, "default", signal),
    refetchInterval: 30_000,
    staleTime: 10_000,
  });

  const { data: irrigation } = useQuery({
    queryKey: ["irrigationAdvisory", cropId, growthStage],
    queryFn: ({ signal }) => api.getIrrigationAdvisory(cropId, growthStage, "default", signal),
    refetchInterval: 30_000,
    staleTime: 10_000,
  });

  const { data: alerts } = useQuery({
    queryKey: ["alerts"],
    queryFn: ({ signal }) => api.listAlerts(10, signal),
    refetchInterval: 10_000,
    staleTime: 5_000,
  });

  const activeAlertsCount = alerts?.length ?? 0;

  return (
    <div className="space-y-6">
      {risk?.heat_stress === "lethal_heat_shock" && (
        <div className="rounded-lg border-2 border-critical bg-critical-container text-on-critical-container p-4 flex items-start justify-between gap-4">
          <div className="flex items-start gap-3">
            <span className="material-symbols-outlined text-critical text-[22px] shrink-0" aria-hidden="true">
              warning
            </span>
            <div>
              <div className="font-mono text-mono-sm font-bold uppercase">
                Critical Emergency: Lethal Crop Heat Shock Detected
              </div>
              <div className="text-body-sm mt-1">{risk.heat_stress_detail}</div>
            </div>
          </div>
          {onNavigateTab && (
            <button
              type="button"
              onClick={() => onNavigateTab("crop-intel")}
              className="px-3 py-1.5 bg-critical text-on-critical rounded font-label text-label-sm cursor-pointer shrink-0"
            >
              Examine Crop Risk
            </button>
          )}
        </div>
      )}

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-gutter-md">
        <div
          onClick={() => onNavigateTab && onNavigateTab("crop-intel")}
          className="rounded-lg border border-light-border dark:border-dark-border bg-light-surface dark:bg-dark-surface p-4 flex flex-col justify-between hover:border-light-primary/50 transition-colors cursor-pointer"
        >
          <div>
            <span className="font-label text-label-sm uppercase text-light-text-secondary">
              Physiological Heat Status
            </span>
            <div className="my-2 font-headline text-headline-md capitalize text-light-on-surface dark:text-dark-on-surface">
              {risk?.heat_stress ? risk.heat_stress.replace(/_/g, " ") : "Optimal"}
            </div>
            <div className="text-body-sm text-light-text-secondary line-clamp-2">
              {risk?.heat_stress_detail || "Within physiological thresholds."}
            </div>
          </div>
        </div>

        <div
          onClick={() => onNavigateTab && onNavigateTab("crop-intel")}
          className="rounded-lg border border-light-border dark:border-dark-border bg-light-surface dark:bg-dark-surface p-4 flex flex-col justify-between hover:border-light-primary/50 transition-colors cursor-pointer"
        >
          <span className="font-label text-label-sm uppercase text-light-text-secondary">
            Vapor Pressure Deficit (Est.)
          </span>
          <div className="my-2 font-headline text-headline-md text-light-on-surface dark:text-dark-on-surface tabular-nums">
            {risk?.vpd_kpa != null ? `${risk.vpd_kpa.toFixed(2)} kPa` : "--"}
          </div>
          <div className="text-mono-sm font-mono text-light-text-secondary">
            BMP280 + Open-Meteo RH
          </div>
        </div>

        <div
          onClick={() => onNavigateTab && onNavigateTab("irrigation")}
          className="rounded-lg border border-light-border dark:border-dark-border bg-light-surface dark:bg-dark-surface p-4 flex flex-col justify-between hover:border-light-primary/50 transition-colors cursor-pointer"
        >
          <span className="font-label text-label-sm uppercase text-light-text-secondary">
            Soil Moisture (SIMULATED)
          </span>
          <div className="my-2 font-headline text-headline-md text-light-on-surface dark:text-dark-on-surface tabular-nums">
            {irrigation?.soil_moisture_pct != null
              ? `${irrigation.soil_moisture_pct.toFixed(1)}%`
              : "-- %"}
          </div>
          <div className="text-body-sm text-light-text-secondary capitalize">
            Urgency: {irrigation?.urgency || "low"}
          </div>
        </div>

        <div
          onClick={() => onNavigateTab && onNavigateTab("crop-intel")}
          className="rounded-lg border border-light-border dark:border-dark-border bg-light-surface dark:bg-dark-surface p-4 flex flex-col justify-between hover:border-light-primary/50 transition-colors cursor-pointer"
        >
          <span className="font-label text-label-sm uppercase text-light-text-secondary">
            Pathogen Suitability
          </span>
          <div className="my-2 font-headline text-headline-md uppercase text-light-on-surface dark:text-dark-on-surface">
            {risk?.overall_risk ? risk.overall_risk.replace(/_/g, " ") : "Low"}
          </div>
          <div className="text-body-sm text-light-text-secondary tabular-nums">
            {activeAlertsCount} active alerts
          </div>
        </div>
      </div>

      <LiveReadings />
      <WeatherAndForecast />
    </div>
  );
}
