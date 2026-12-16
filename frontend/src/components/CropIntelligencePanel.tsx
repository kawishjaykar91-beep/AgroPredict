import { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "../api/endpoints";
import { Card } from "./ui/Card";
import type { CropId } from "../types/api";

const CROP_STAGES: Record<string, string[]> = {
  rice: ["seedling", "tillering", "booting", "heading", "ripening"],
  wheat: ["seedling", "tillering", "jointing", "heading", "grain-fill", "harvest"],
  maize: ["seedling", "vegetative", "tasselling", "silking", "grain-fill", "maturity"],
  sugarcane: ["germination", "tillering", "grand_growth", "ripening"],
};

export interface CropIntelligencePanelProps {
  cropId?: string;
  growthStage?: string;
  onCropChange?: (crop: string) => void;
  onStageChange?: (stage: string) => void;
}

export function CropIntelligencePanel({
  cropId: propCropId,
  growthStage: propGrowthStage,
  onCropChange,
  onStageChange,
}: CropIntelligencePanelProps = {}) {
  const queryClient = useQueryClient();
  const [expandedIndex, setExpandedIndex] = useState<number | null>(null);
  const [managementIndex, setManagementIndex] = useState<number | null>(null);
  const [solutionTier, setSolutionTier] = useState<
    "low_cost" | "organic_biological" | "chemical" | "advanced_professional"
  >("low_cost");

  const { data: config, isLoading: configLoading } = useQuery({
    queryKey: ["cropConfig", "default"],
    queryFn: ({ signal }) => api.getCropConfig("default", signal),
    enabled: !propCropId,
  });

  const cropId = propCropId || config?.crop_id || "rice";
  const currentStage =
    propGrowthStage || config?.growth_stage || CROP_STAGES[cropId]?.[0] || "vegetative";

  const updateCrop = useMutation({
    mutationFn: (newCropId: string) => {
      const defaultStage = CROP_STAGES[newCropId]?.[0] || "vegetative";
      return api.updateCropConfig("default", {
        crop_id: newCropId as CropId,
        latitude: config?.latitude || 20.5937,
        longitude: config?.longitude || 78.9629,
        location_name: config?.location_name || "",
        growth_stage: defaultStage,
      });
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["cropConfig", "default"] });
      queryClient.invalidateQueries({ queryKey: ["irrigationAdvisory"] });
      queryClient.invalidateQueries({ queryKey: ["cropRisk"] });
      queryClient.invalidateQueries({ queryKey: ["cropRiskForecast"] });
    },
  });

  const updateStage = useMutation({
    mutationFn: (newStage: string) =>
      api.updateCropConfig("default", {
        crop_id: cropId as CropId,
        latitude: config?.latitude || 20.5937,
        longitude: config?.longitude || 78.9629,
        location_name: config?.location_name || "",
        growth_stage: newStage,
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["cropConfig", "default"] });
      queryClient.invalidateQueries({ queryKey: ["irrigationAdvisory"] });
      queryClient.invalidateQueries({ queryKey: ["cropRisk"] });
      queryClient.invalidateQueries({ queryKey: ["cropRiskForecast"] });
    },
  });

  const {
    data: risk,
    isLoading: riskLoading,
    isError: riskError,
  } = useQuery({
    queryKey: ["cropRisk", cropId, currentStage, "default"],
    queryFn: ({ signal }) => api.getCropRisk(cropId, "default", currentStage, signal),
    refetchInterval: 30_000,
  });

  const { data: forecast, isError: forecastError } = useQuery({
    queryKey: ["cropRiskForecast", cropId, currentStage, "default"],
    queryFn: ({ signal }) => api.getCropRiskForecast(cropId, "default", 72, currentStage, signal),
    refetchInterval: 30_000,
  });

  const { data: irrigation } = useQuery({
    queryKey: ["irrigationAdvisory", cropId, currentStage, "default"],
    queryFn: ({ signal }) =>
      api.getIrrigationAdvisory
        ? api.getIrrigationAdvisory(cropId, currentStage, "default", signal)
        : Promise.resolve(null),
    refetchInterval: 30_000,
  });

  const next24hRaw = forecast?.length
    ? forecast.reduce((prev, curr) =>
        Math.abs((curr.horizon_hours ?? 0) - 24) < Math.abs((prev.horizon_hours ?? 0) - 24)
          ? curr
          : prev,
      )
    : undefined;
  const next24h =
    next24hRaw && Math.abs((next24hRaw.horizon_hours ?? 0) - 24) <= 6 ? next24hRaw : undefined;

  const next48hRaw = forecast?.length
    ? forecast.reduce((prev, curr) =>
        Math.abs((curr.horizon_hours ?? 0) - 48) < Math.abs((prev.horizon_hours ?? 0) - 48)
          ? curr
          : prev,
      )
    : undefined;
  const next48h =
    next48hRaw && Math.abs((next48hRaw.horizon_hours ?? 0) - 48) <= 6 ? next48hRaw : undefined;

  if (configLoading || riskLoading) {
    return (
      <Card title="Agronomic Intelligence">
        <div className="flex h-32 items-center justify-center font-mono text-mono-sm text-light-text-secondary dark:text-dark-text-secondary">
          Loading agronomic data...
        </div>
      </Card>
    );
  }

  if (riskError || !risk) {
    return (
      <Card title="Agronomic Intelligence">
        <div className="rounded border border-critical/30 bg-critical-container text-on-critical-container p-4 text-body-sm font-body">
          Failed to load risk assessment data.
        </div>
      </Card>
    );
  }

  const getRiskColorClass = (riskLevel: string) => {
    return (
      {
        insufficient_data:
          "bg-light-surface-section text-light-text-secondary border-light-border dark:bg-dark-surface-section dark:text-dark-text-secondary dark:border-dark-border",
        low: "bg-success-container text-on-success-container border-success/30 dark:bg-success/20 dark:text-emerald-200 dark:border-success/40",
        moderate:
          "bg-warning-container text-on-warning-container border-warning/30 dark:bg-warning/20 dark:text-amber-200 dark:border-warning/40",
        high: "bg-critical-container text-on-critical-container border-critical/30 dark:bg-critical/20 dark:text-red-200 dark:border-critical/40",
        very_high:
          "bg-critical text-on-critical border-critical dark:bg-critical/80 dark:text-white",
      }[riskLevel] ||
      "bg-light-surface-section text-light-text-secondary border-light-border"
    );
  };

  const getSuitabilityBarClass = (riskLevel: string) => {
    if (riskLevel === "high" || riskLevel === "very_high") return "bg-critical";
    if (riskLevel === "moderate") return "bg-warning";
    if (riskLevel === "low") return "bg-success";
    return "bg-light-outline dark:bg-dark-outline";
  };

  const stressColor = {
    none: "text-success dark:text-dark-primary",
    mild: "text-warning dark:text-amber-300",
    moderate: "text-warning dark:text-amber-300",
    severe: "text-critical dark:text-red-300",
  }[risk.water_stress];

  const cropSelector = (
    <div className="flex items-center gap-2">
      {updateCrop.isError && <span className="font-mono text-mono-sm text-critical">Save failed</span>}
      {updateCrop.isPending && (
        <span className="font-mono text-mono-sm text-light-primary dark:text-dark-primary">Saving...</span>
      )}
      <select
        value={cropId}
        onChange={(e) => {
          if (onCropChange) {
            onCropChange(e.target.value);
          } else {
            updateCrop.mutate(e.target.value);
          }
        }}
        disabled={updateCrop.isPending || (configLoading && !propCropId)}
        className="rounded border border-light-border dark:border-dark-border bg-light-surface dark:bg-dark-surface px-3 py-1.5 font-label text-label-md text-light-on-surface dark:text-dark-on-surface focus:border-light-primary focus:outline-none focus:ring-1 focus:ring-light-primary cursor-pointer"
      >
        <option value="rice">Rice / Paddy (Oryza sativa)</option>
        <option value="wheat">Wheat (Triticum aestivum)</option>
        <option value="maize">Maize (Zea mays L.)</option>
        <option value="sugarcane">Sugarcane (Saccharum off.)</option>
      </select>
    </div>
  );

  return (
    <Card
      title="Crop Intelligence"
      subtitle="Environmental suitability reflects whether current temperature, surface wetness, and external humidity favor pathogen development — it is not a confirmed diagnosis or infection probability."
      action={cropSelector}
    >
      <div className="space-y-gutter-lg">
        {/* Top Monitor Strip: Risk Summary + Horizon Forecast Pills + Growth Stage Buttons */}
        <div className="rounded-lg border border-light-border dark:border-dark-border bg-light-surface-section dark:bg-dark-surface-section p-4 flex flex-col gap-3">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h3 className="font-headline text-headline-md text-light-on-surface dark:text-dark-on-surface">
                {risk.crop_name} Monitor
              </h3>
              <p className="font-mono text-mono-sm text-light-text-secondary dark:text-dark-text-secondary mt-0.5">
                Data Provenance:{" "}
                <span className="text-light-primary dark:text-dark-primary font-semibold capitalize">
                  {risk.provenance_summary || "unknown"}
                </span>
              </p>
            </div>

            <div className="flex flex-wrap gap-2 justify-end">
              <div
                className={`flex flex-col items-end rounded border px-3 py-1.5 ${getRiskColorClass(
                  risk.overall_risk,
                )}`}
              >
                <span className="font-mono text-mono-sm uppercase opacity-85">
                  Overall Disease Risk
                </span>
                <span className="font-headline text-label-lg capitalize">
                  {risk.overall_risk.replace("_", " ")}
                </span>
              </div>

              {forecastError ? (
                <div className="flex items-center rounded border border-light-border dark:border-dark-border bg-light-surface dark:bg-dark-surface px-3 py-1.5 text-light-text-secondary font-mono text-mono-sm">
                  Forecast unavailable
                </div>
              ) : (
                <>
                  {next24h ? (
                    <div
                      title={next24h.uncertainty_note}
                      className={`flex flex-col items-end rounded border px-3 py-1.5 ${getRiskColorClass(
                        next24h.overall_risk,
                      )}`}
                    >
                      <span className="font-mono text-mono-sm uppercase opacity-85">
                        +{next24h.horizon_hours}h Forecast
                      </span>
                      <span className="font-headline text-label-lg capitalize">
                        {next24h.overall_risk.replace("_", " ")}
                      </span>
                    </div>
                  ) : (
                    <div className="flex items-center rounded border border-light-border dark:border-dark-border bg-light-surface dark:bg-dark-surface px-3 py-1.5 text-light-text-secondary font-mono text-mono-sm">
                      +24h unavailable
                    </div>
                  )}

                  {next48h ? (
                    <div
                      title={next48h.uncertainty_note}
                      className={`flex flex-col items-end rounded border px-3 py-1.5 ${getRiskColorClass(
                        next48h.overall_risk,
                      )}`}
                    >
                      <span className="font-mono text-mono-sm uppercase opacity-85">
                        +{next48h.horizon_hours}h Forecast
                      </span>
                      <span className="font-headline text-label-lg capitalize">
                        {next48h.overall_risk.replace("_", " ")}
                      </span>
                    </div>
                  ) : (
                    <div className="flex items-center rounded border border-light-border dark:border-dark-border bg-light-surface dark:bg-dark-surface px-3 py-1.5 text-light-text-secondary font-mono text-mono-sm">
                      +48h unavailable
                    </div>
                  )}
                </>
              )}
            </div>
          </div>

          {irrigation && (
            <div className="pt-3 border-t border-light-border dark:border-dark-border flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap items-center gap-1.5">
                <span className="font-label text-label-sm text-light-text-secondary dark:text-dark-text-secondary mr-1">
                  Growth Stage:
                </span>
                {(CROP_STAGES[cropId] || ["vegetative"]).map((stg) => (
                  <button
                    key={stg}
                    type="button"
                    disabled={updateStage.isPending}
                    onClick={() => {
                      if (onStageChange) {
                        onStageChange(stg);
                      } else {
                        updateStage.mutate(stg);
                      }
                    }}
                    className={`px-2.5 py-1 rounded font-label text-label-sm border transition-colors cursor-pointer capitalize ${
                      currentStage === stg
                        ? "bg-light-primary text-light-on-primary border-light-primary dark:bg-dark-primary dark:text-dark-on-primary"
                        : "bg-light-surface text-light-text-secondary border-light-border hover:text-light-on-surface dark:bg-dark-surface dark:text-dark-text-secondary dark:border-dark-border"
                    }`}
                  >
                    {stg.replace(/_/g, " ")}
                  </button>
                ))}
              </div>
              <span className="font-mono text-mono-sm text-light-text-secondary dark:text-dark-text-secondary tabular-nums">
                ET₀ {irrigation.et0_today_mm.toFixed(1)} · ETc {irrigation.etc_today_mm.toFixed(1)} mm/d · Kc={irrigation.kc.toFixed(2)}
              </span>
            </div>
          )}
        </div>

        {/* Missing Inputs Disclosure */}
        {((risk.missing_inputs?.length ?? 0) > 0 || (next24h?.missing_inputs?.length ?? 0) > 0) && (
          <div className="rounded border border-warning/40 bg-warning-container text-on-warning-container px-4 py-2.5 text-body-sm font-body">
            <strong>Limited Assessment:</strong>
            {(risk.missing_inputs?.length ?? 0) > 0 && ` Current missing ${risk.missing_inputs?.join(", ")}.`}
            {next24h?.missing_inputs &&
              next24h.missing_inputs.length > 0 &&
              ` Forecast missing ${next24h.missing_inputs.join(", ")}.`}
            {" Risk engine confidence is degraded."}
          </div>
        )}

        {/* Thermal Stress Banners */}
        {risk.heat_stress === "lethal_heat_shock" && (
          <div className="rounded-lg border-2 border-critical bg-critical-container text-on-critical-container p-4 flex items-start gap-3">
            <span className="material-symbols-outlined text-[24px] text-critical shrink-0 mt-0.5" aria-hidden="true">
              warning
            </span>
            <div>
              <div className="font-mono text-mono-sm font-bold uppercase tracking-wider">
                Emergency: Lethal Crop Heat Shock
              </div>
              <p className="font-body text-body-sm mt-1">{risk.heat_stress_detail}</p>
            </div>
          </div>
        )}

        {risk.heat_stress === "severe_heat_stress" && (
          <div className="rounded-lg border border-warning bg-warning-container text-on-warning-container p-3.5 flex items-start gap-2.5">
            <span className="material-symbols-outlined text-[20px] shrink-0 mt-0.5" aria-hidden="true">
              thermostat
            </span>
            <div>
              <div className="font-label text-label-md">Severe Heat Stress Warning</div>
              <p className="font-body text-body-sm mt-0.5">{risk.heat_stress_detail}</p>
            </div>
          </div>
        )}

        {risk.heat_stress === "mild_heat_stress" && (
          <div className="rounded-lg border border-warning/40 bg-warning-container text-on-warning-container p-3 flex items-start gap-2 text-body-sm">
            <span className="material-symbols-outlined text-[18px] shrink-0 mt-0.5" aria-hidden="true">
              thermostat
            </span>
            <div>
              <span className="font-label font-semibold">Heat Stress: </span>
              <span>{risk.heat_stress_detail}</span>
            </div>
          </div>
        )}

        {/* 4 Abiotic Crop & Microclimate Diagnostic Cards */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-gutter-md">
          <div className="rounded-lg border border-light-border dark:border-dark-border bg-light-surface-section dark:bg-dark-surface-section p-3.5 flex flex-col justify-between gap-1">
            <span className="font-label text-label-sm uppercase text-light-text-secondary dark:text-dark-text-secondary">
              Physiological Heat Status
            </span>
            <span
              className={`font-headline text-headline-sm capitalize ${
                risk.heat_stress === "lethal_heat_shock" || risk.heat_stress === "severe_heat_stress"
                  ? "text-critical font-bold"
                  : risk.heat_stress === "mild_heat_stress"
                    ? "text-warning font-bold"
                    : "text-success dark:text-dark-primary"
              }`}
            >
              {risk.heat_stress ? risk.heat_stress.replace(/_/g, " ") : "Optimal"}
            </span>
            <span className="font-body text-body-sm text-light-text-secondary dark:text-dark-text-secondary">
              Crop-specific thermal envelope
            </span>
          </div>

          <div
            title={risk.vpd_detail || risk.vpd_source || "Vapor Pressure Deficit"}
            className="rounded-lg border border-light-border dark:border-dark-border bg-light-surface-section dark:bg-dark-surface-section p-3.5 flex flex-col justify-between gap-1"
          >
            <div className="flex items-center justify-between gap-1">
              <span className="font-label text-label-sm uppercase text-light-text-secondary dark:text-dark-text-secondary">
                Vapor Pressure Deficit
              </span>
              {risk.vpd_source?.includes("mixed-source") && (
                <span className="font-mono text-mono-sm px-1.5 py-0.5 rounded-xs bg-warning-container text-on-warning-container">
                  Est.
                </span>
              )}
            </div>
            <span className="font-headline text-headline-sm text-light-on-surface dark:text-dark-on-surface tabular-nums">
              {risk.vpd_kpa !== undefined && risk.vpd_kpa !== null
                ? `${risk.vpd_kpa.toFixed(2)} kPa`
                : "N/A"}
            </span>
            <span className="font-body text-body-sm text-light-text-secondary dark:text-dark-text-secondary capitalize truncate">
              {risk.vpd_status ? risk.vpd_status.replace(/_/g, " ") : "Normal"} · BMP280 + Open-Meteo RH
            </span>
          </div>

          <div className="rounded-lg border border-light-border dark:border-dark-border bg-light-surface-section dark:bg-dark-surface-section p-3.5 flex flex-col justify-between gap-1">
            <span className="font-label text-label-sm uppercase text-light-text-secondary dark:text-dark-text-secondary">
              Microclimate Offset
            </span>
            <span
              className={`font-headline text-headline-sm tabular-nums ${
                risk.microclimate_delta_c !== undefined &&
                risk.microclimate_delta_c !== null &&
                Math.abs(risk.microclimate_delta_c) >= 5.0
                  ? "text-warning"
                  : "text-light-on-surface dark:text-dark-on-surface"
              }`}
            >
              {risk.microclimate_delta_c !== undefined && risk.microclimate_delta_c !== null
                ? `${risk.microclimate_delta_c > 0 ? "+" : ""}${risk.microclimate_delta_c.toFixed(1)} °C`
                : "Baseline"}
            </span>
            <span className="font-body text-body-sm text-light-text-secondary dark:text-dark-text-secondary">
              Local BMP280 vs Open-Meteo 2m
            </span>
          </div>

          <div className="rounded-lg border border-light-border dark:border-dark-border bg-light-surface-section dark:bg-dark-surface-section p-3.5 flex flex-col justify-between gap-1">
            <span className="font-label text-label-sm uppercase text-light-text-secondary dark:text-dark-text-secondary">
              Root-Zone Water Stress
            </span>
            <span className={`font-headline text-headline-sm capitalize ${stressColor}`}>
              {risk.water_stress}
            </span>
            <span className="font-body text-body-sm text-light-text-secondary dark:text-dark-text-secondary">
              Simulated moisture model
            </span>
          </div>
        </div>

        {/* Disease Suitability Profiles Grid */}
        <div className="space-y-gutter-md">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="font-headline text-headline-sm text-light-on-surface dark:text-dark-on-surface">
                Monitored Pathogens ({risk.diseases.length})
              </h3>
              <p className="font-body text-body-sm text-light-text-secondary dark:text-dark-text-secondary">
                Cardinal suitability model S(T) × S(M) × S(L) across all implemented profiles for{" "}
                <strong className="capitalize">{risk.crop_name}</strong>.
              </p>
            </div>
            <span className="font-mono text-mono-sm text-light-text-secondary dark:text-dark-text-secondary">
              4 of 16 total profiles
            </span>
          </div>

          <div className="grid grid-cols-1 xl:grid-cols-2 gap-gutter-md items-start">
            {risk.diseases.map((disease, idx) => {
              const diseaseStr = disease.disease || "";
              const parts = diseaseStr.split("(");
              const commonName = (parts[0] || diseaseStr).trim();
              const scientificName = parts[1] ? `(${parts[1]}` : "";
              const pct = Math.max(0, Math.min(100, disease.suitability_score ?? 0));

              return (
                <article
                  key={idx}
                  className="rounded-lg border border-light-border dark:border-dark-border bg-light-surface dark:bg-dark-surface p-gutter-lg flex flex-col gap-3"
                >
                  <header className="flex flex-wrap items-start justify-between gap-2">
                    <div className="min-w-0">
                      <h4 className="font-headline text-headline-sm text-light-on-surface dark:text-dark-on-surface">
                        {commonName}
                      </h4>
                      {scientificName && (
                        <p className="font-body text-body-sm italic text-light-text-secondary dark:text-dark-text-secondary">
                          {scientificName}
                        </p>
                      )}
                    </div>

                    <div className="flex items-center gap-1.5 shrink-0">
                      {disease.suitability_score !== undefined &&
                        disease.suitability_score !== null && (
                          <span className="font-mono text-mono-sm font-semibold text-light-on-primary-container bg-light-primary-container dark:bg-dark-primary-container dark:text-dark-on-primary-container px-2 py-0.5 rounded-xs tabular-nums">
                            {disease.suitability_score.toFixed(0)}% suitability
                          </span>
                        )}
                      <span
                        className={`font-label text-label-sm uppercase px-2.5 py-0.5 rounded border ${getRiskColorClass(
                          disease.risk_level,
                        )}`}
                      >
                        {disease.risk_level.replace("_", " ")}
                      </span>
                    </div>
                  </header>

                  {/* Suitability Visual Progress Meter */}
                  {disease.suitability_score !== undefined &&
                    disease.suitability_score !== null && (
                      <div className="w-full h-2 rounded-full bg-light-surface-section dark:bg-dark-surface-section overflow-hidden">
                        <div
                          className={`h-full rounded-full transition-all duration-state-change ${getSuitabilityBarClass(
                            disease.risk_level,
                          )}`}
                          style={{ width: `${pct}%` }}
                          aria-hidden="true"
                        />
                      </div>
                    )}

                  <p className="font-body text-body-sm text-light-text-secondary dark:text-dark-text-secondary leading-relaxed text-pretty">
                    {disease.recommendation}
                  </p>

                  {disease.factors &&
                    disease.factors.some(
                      (f) => f.name === "Temperature" && f.detail.includes("exceeds"),
                    ) && (
                      <div className="rounded bg-success-container text-on-success-container px-3 py-1.5 text-mono-sm font-mono flex items-center gap-1.5">
                        <span className="material-symbols-outlined text-[15px]" aria-hidden="true">
                          check_circle
                        </span>
                        <span>Infection processes suppressed by ambient thermal regime</span>
                      </div>
                    )}

                  {/* Actions: Cardinal Factors & 4-Tier Management */}
                  {(disease.factors?.length > 0 || disease.management) && (
                    <div className="pt-2.5 border-t border-light-border dark:border-dark-border flex flex-col gap-3">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex flex-wrap items-center gap-2">
                          {disease.factors && disease.factors.length > 0 && (
                            <button
                              type="button"
                              aria-expanded={expandedIndex === idx}
                              onClick={() => setExpandedIndex(expandedIndex === idx ? null : idx)}
                              className="inline-flex items-center gap-1 font-label text-label-sm text-light-primary dark:text-dark-primary hover:underline cursor-pointer"
                            >
                              <span>
                                {expandedIndex === idx
                                  ? "Hide Cardinal Factors"
                                  : "Inspect Cardinal Factors"}
                              </span>
                              <span className="material-symbols-outlined text-[16px]" aria-hidden="true">
                                {expandedIndex === idx ? "expand_less" : "expand_more"}
                              </span>
                            </button>
                          )}
                          {disease.management && (
                            <button
                              type="button"
                              aria-expanded={managementIndex === idx}
                              onClick={() => setManagementIndex(managementIndex === idx ? null : idx)}
                              className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded bg-light-primary-container dark:bg-dark-primary-container text-light-on-primary-container dark:text-dark-on-primary-container font-label text-label-sm hover:opacity-90 cursor-pointer"
                            >
                              <span className="material-symbols-outlined text-[14px]" aria-hidden="true">
                                medical_services
                              </span>
                              <span>
                                {managementIndex === idx
                                  ? "Hide Management & Solutions"
                                  : "Management & Solutions"}
                              </span>
                            </button>
                          )}
                        </div>
                        <span className="font-mono text-mono-sm text-light-text-secondary dark:text-dark-text-secondary">
                          S(T) × S(M) × S(L)
                        </span>
                      </div>

                      {expandedIndex === idx && disease.factors && (
                        <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                          {disease.factors.map((f, fIdx) => (
                            <div
                              key={fIdx}
                              className="rounded bg-light-surface-section dark:bg-dark-surface-section p-2.5 border border-light-border dark:border-dark-border text-body-sm"
                            >
                              <div className="flex items-center justify-between gap-1 font-mono text-mono-sm font-semibold">
                                <span>
                                  {f.name}:{" "}
                                  {f.value !== null && f.value !== undefined
                                    ? `${f.value} ${f.unit || ""}`
                                    : "N/A"}
                                </span>
                                <span
                                  className={`px-1.5 py-0.5 rounded-xs uppercase text-[10px] ${
                                    f.contribution === "favorable"
                                      ? "bg-critical-container text-on-critical-container"
                                      : f.contribution === "unfavorable"
                                        ? "bg-success-container text-on-success-container"
                                        : "bg-light-surface dark:bg-dark-surface text-light-text-secondary"
                                  }`}
                                >
                                  {f.contribution}
                                </span>
                              </div>
                              <p className="text-body-sm text-light-text-secondary dark:text-dark-text-secondary mt-1">
                                {f.detail}
                              </p>
                            </div>
                          ))}
                        </div>
                      )}

                      {managementIndex === idx && disease.management && (
                        <div className="rounded-lg border border-light-border dark:border-dark-border bg-light-surface-section dark:bg-dark-surface-section p-3.5 space-y-3">
                          <div className="rounded bg-warning-container text-on-warning-container px-3 py-2 font-mono text-mono-sm">
                            <strong>Scouting Required:</strong>{" "}
                            {disease.management.uncertainty_disclosure}
                          </div>

                          <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5 text-body-sm">
                            <div className="rounded bg-light-surface dark:bg-dark-surface p-3 border border-light-border dark:border-dark-border">
                              <div className="font-mono text-mono-sm uppercase font-semibold text-light-on-surface dark:text-dark-on-surface">
                                1. Disease Overview &amp; 2. Causal Pathogen
                              </div>
                              <p className="text-light-on-surface dark:text-dark-on-surface mt-1">
                                {disease.management.overview}
                              </p>
                              <p className="font-mono text-mono-sm text-light-primary dark:text-dark-primary mt-1.5">
                                Pathogen: {disease.management.pathogen}
                              </p>
                            </div>

                            <div className="rounded bg-light-surface dark:bg-dark-surface p-3 border border-light-border dark:border-dark-border">
                              <div className="font-mono text-mono-sm uppercase font-semibold text-light-on-surface dark:text-dark-on-surface">
                                3. Favorable Conditions &amp; 7. When to Investigate
                              </div>
                              <p className="text-light-on-surface dark:text-dark-on-surface mt-1">
                                {disease.management.favorable_conditions}
                              </p>
                              <p className="text-light-text-secondary dark:text-dark-text-secondary mt-1.5">
                                <strong>Investigate:</strong> {disease.management.when_to_investigate}
                              </p>
                            </div>

                            <div className="rounded bg-light-surface dark:bg-dark-surface p-3 border border-light-border dark:border-dark-border">
                              <div className="font-mono text-mono-sm uppercase font-semibold text-light-on-surface dark:text-dark-on-surface">
                                4. Field Scouting Symptoms
                              </div>
                              <ul className="list-disc list-inside text-light-on-surface dark:text-dark-on-surface mt-1 space-y-0.5">
                                {disease.management.scouting_symptoms.map((sym, sIdx) => (
                                  <li key={sIdx}>{sym}</li>
                                ))}
                              </ul>
                            </div>

                            <div className="rounded bg-light-surface dark:bg-dark-surface p-3 border border-light-border dark:border-dark-border">
                              <div className="font-mono text-mono-sm uppercase font-semibold text-light-on-surface dark:text-dark-on-surface">
                                5. Preventive &amp; 6. Recommended IPM
                              </div>
                              <p className="text-light-on-surface dark:text-dark-on-surface mt-1">
                                <strong>Preventive:</strong> {disease.management.preventive_management}
                              </p>
                              <p className="text-light-text-secondary dark:text-dark-text-secondary mt-1.5">
                                <strong>Approach:</strong> {disease.management.recommended_approaches}
                              </p>
                            </div>
                          </div>

                          {/* 4-Tier Solutions Tabs */}
                          <div>
                            <div className="font-label text-label-sm uppercase text-light-text-secondary dark:text-dark-text-secondary mb-2">
                              Management Solution Tiers
                            </div>
                            <div className="flex flex-wrap gap-1.5 mb-2.5">
                              {(
                                [
                                  ["low_cost", "A. Low-Cost"],
                                  ["organic_biological", "B. Organic & Bio"],
                                  ["chemical", "C. Chemical (Label Rules)"],
                                  ["advanced_professional", "D. Advanced / Pro"],
                                ] as const
                              ).map(([tierKey, tierLabel]) => (
                                <button
                                  key={tierKey}
                                  type="button"
                                  onClick={() => setSolutionTier(tierKey)}
                                  className={`px-2.5 py-1 rounded font-label text-label-sm border transition-colors cursor-pointer ${
                                    solutionTier === tierKey
                                      ? "bg-light-primary text-light-on-primary border-light-primary dark:bg-dark-primary dark:text-dark-on-primary"
                                      : "bg-light-surface text-light-on-surface border-light-border hover:bg-light-surface-subtle dark:bg-dark-surface dark:text-dark-on-surface dark:border-dark-border"
                                  }`}
                                >
                                  {tierLabel}
                                </button>
                              ))}
                            </div>

                            <div className="space-y-2">
                              {(disease.management.solutions[solutionTier] || []).map(
                                (sol, solIdx) => (
                                  <div
                                    key={solIdx}
                                    className="rounded border border-light-border dark:border-dark-border bg-light-surface dark:bg-dark-surface p-3 text-body-sm space-y-1.5"
                                  >
                                    <div className="flex flex-wrap items-center justify-between gap-2">
                                      <span className="font-headline text-label-lg text-light-on-surface dark:text-dark-on-surface">
                                        {sol.title}
                                      </span>
                                      <div className="flex flex-wrap gap-1.5 font-mono text-mono-sm uppercase">
                                        <span className="px-2 py-0.5 rounded-xs bg-light-primary-container text-light-on-primary-container dark:bg-dark-primary-container dark:text-dark-on-primary-container">
                                          Cost: {sol.cost_category}
                                        </span>
                                        <span className="px-2 py-0.5 rounded-xs bg-light-surface-section text-light-text-secondary dark:bg-dark-surface-section dark:text-dark-text-secondary">
                                          {sol.timing.replace(/_/g, " ")}
                                        </span>
                                      </div>
                                    </div>
                                    <p className="text-light-on-surface dark:text-dark-on-surface">
                                      {sol.description}
                                    </p>
                                    <p className="text-success dark:text-dark-primary">
                                      <strong>Expected Benefit:</strong> {sol.expected_benefit}
                                    </p>
                                    <p className="text-warning dark:text-amber-300">
                                      <strong>Limitations:</strong> {sol.limitations}
                                    </p>
                                    <div className="flex flex-wrap items-center justify-between gap-2 pt-1.5 border-t border-light-border dark:border-dark-border font-mono text-mono-sm text-light-text-secondary dark:text-dark-text-secondary">
                                      <span>Stages: {sol.suitable_stages.join(", ")}</span>
                                      <span>Source: {sol.reference_source}</span>
                                    </div>
                                  </div>
                                ),
                              )}
                            </div>
                          </div>
                        </div>
                      )}
                    </div>
                  )}
                </article>
              );
            })}
          </div>
        </div>

        {/* Historical Trends & Forecast Constraints */}
        {((risk.historical_trends && risk.historical_trends.length > 0) ||
          (risk.scenario_assumptions && risk.scenario_assumptions.length > 0) ||
          (next24h?.scenario_assumptions && next24h.scenario_assumptions.length > 0)) && (
          <div className="rounded-lg border border-light-border dark:border-dark-border bg-light-surface-section dark:bg-dark-surface-section p-4">
            <h3 className="font-headline text-headline-sm text-light-on-surface dark:text-dark-on-surface flex items-center gap-2 mb-3">
              <span className="material-symbols-outlined text-[18px] text-light-primary dark:text-dark-primary" aria-hidden="true">
                insights
              </span>
              <span>Context &amp; Assumptions</span>
            </h3>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {risk.historical_trends && risk.historical_trends.length > 0 && (
                <div>
                  <h4 className="font-label text-label-sm uppercase text-light-text-secondary dark:text-dark-text-secondary mb-1.5">
                    Historical Trends (24h)
                  </h4>
                  <ul className="space-y-1 font-mono text-mono-sm text-light-text-secondary dark:text-dark-text-secondary">
                    {risk.historical_trends.map((trend, idx) => (
                      <li key={idx}>
                        <span className="capitalize font-semibold text-light-on-surface dark:text-dark-on-surface">
                          {trend.sensor_type.replace(/_/g, " ")}
                        </span>
                        :{" "}
                        <span
                          className={
                            trend.trend === "rising"
                              ? "text-success font-bold"
                              : trend.trend === "falling"
                                ? "text-warning font-bold"
                                : ""
                          }
                        >
                          {trend.trend}
                        </span>{" "}
                        - {trend.detail}
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {((risk.scenario_assumptions && risk.scenario_assumptions.length > 0) ||
                (next24h?.scenario_assumptions && next24h.scenario_assumptions.length > 0)) && (
                <div>
                  <h4 className="font-label text-label-sm uppercase text-light-text-secondary dark:text-dark-text-secondary mb-1.5">
                    Forecast Constraints
                  </h4>
                  <ul className="space-y-1 font-mono text-mono-sm text-light-text-secondary dark:text-dark-text-secondary list-disc list-inside">
                    {risk.scenario_assumptions?.map((assumption, idx) => (
                      <li key={`curr-${idx}`}>{assumption}</li>
                    ))}
                    {next24h?.scenario_assumptions?.map((assumption, idx) => (
                      <li key={`fcast-${idx}`}>{assumption}</li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          </div>
        )}
      </div>
    </Card>
  );
}
