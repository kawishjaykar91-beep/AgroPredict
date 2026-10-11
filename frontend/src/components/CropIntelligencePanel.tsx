import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "../api/endpoints";
import { Card } from "./ui/Card";
import type { CropId } from "../types/api";

export function CropIntelligencePanel() {
  const queryClient = useQueryClient();

  const { data: config, isLoading: configLoading } = useQuery({
    queryKey: ["cropConfig", "default"],
    queryFn: ({ signal }) => api.getCropConfig("default", signal),
  });

  const cropId = config?.crop_id || "rice";

  const updateCrop = useMutation({
    mutationFn: (newCropId: string) =>
      api.updateCropConfig("default", {
        crop_id: newCropId as CropId,
        latitude: config?.latitude || 20.5937,
        longitude: config?.longitude || 78.9629,
        location_name: config?.location_name || "",
        growth_stage: config?.growth_stage || "vegetative",
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["cropConfig", "default"] });
    },
  });

  const {
    data: risk,
    isLoading: riskLoading,
    isError: riskError,
  } = useQuery({
    queryKey: ["cropRisk", cropId, "default"],
    queryFn: ({ signal }) => api.getCropRisk(cropId, "default", signal),
    enabled: !!config,
    refetchInterval: 30000,
  });

  const { data: forecast, isError: forecastError } = useQuery({
    queryKey: ["cropRiskForecast", cropId, "default"],
    queryFn: ({ signal }) => api.getCropRiskForecast(cropId, "default", 72, signal),
    enabled: !!config,
    refetchInterval: 30000,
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
      <Card title="Agricultural Intelligence">
        <div className="flex h-32 items-center justify-center font-mono text-xs text-on-surface-variant">
          <span className="inline-flex items-center gap-2">
            <span className="w-2 h-2 rounded-full bg-forest-600 animate-pulse"></span>
            Loading agronomic data...
          </span>
        </div>
      </Card>
    );
  }

  if (riskError || !risk) {
    return (
      <Card title="Agricultural Intelligence">
        <div className="rounded-md border border-red-200 bg-red-50 dark:bg-red-950/40 dark:border-red-900/60 p-3 text-xs font-mono text-red-700 dark:text-red-300">
          Failed to load risk assessment data.
        </div>
      </Card>
    );
  }

  const getRiskColorClass = (riskLevel: string) => {
    return (
      {
        insufficient_data:
          "bg-warm-100 text-on-surface-variant border-warm-300 dark:bg-[#1a231e] dark:border-[#2f3c34]",
        low: "bg-emerald-50 text-emerald-800 border-emerald-200 dark:bg-emerald-950/40 dark:text-emerald-300 dark:border-emerald-800/60",
        moderate: "bg-amber-50 text-amber-800 border-amber-200 dark:bg-amber-950/40 dark:text-amber-300 dark:border-amber-800/60",
        high: "bg-red-50 text-red-800 border-red-200 dark:bg-red-950/40 dark:text-red-300 dark:border-red-800/60",
        very_high: "bg-red-100 text-red-900 border-red-300 dark:bg-red-900/40 dark:text-red-200 dark:border-red-800",
      }[riskLevel] || "bg-warm-100 text-on-surface-variant border-warm-300"
    );
  };

  const overallColor = getRiskColorClass(risk.overall_risk);

  const stressColor = {
    none: "text-emerald-700 dark:text-emerald-400 font-semibold",
    mild: "text-amber-700 dark:text-amber-400 font-semibold",
    moderate: "text-amber-700 dark:text-amber-400 font-semibold",
    severe: "text-red-700 dark:text-red-400 font-semibold",
  }[risk.water_stress];

  const cropSelector = (
    <div className="flex items-center gap-2">
      {updateCrop.isError && <span className="text-xs font-mono text-red-600">Save failed</span>}
      {updateCrop.isPending && (
        <span className="text-xs font-mono text-forest-600 animate-pulse">Saving...</span>
      )}
      <select
        value={cropId}
        onChange={(e) => updateCrop.mutate(e.target.value)}
        disabled={updateCrop.isPending || configLoading}
        className="rounded-md border border-warm-400/80 dark:border-[#2f3c34] bg-warm-100 dark:bg-[#161e19] px-2.5 py-1 text-xs font-mono text-on-surface shadow-xs focus:border-forest-600 focus:outline-none focus:ring-1 focus:ring-forest-600 cursor-pointer"
      >
        <option value="rice">Rice / Paddy (Oryza sativa)</option>
        <option value="wheat">Wheat (Triticum aestivum)</option>
        <option value="maize">Maize (Zea mays L.)</option>
        <option value="sugarcane">Sugarcane (Saccharum off.)</option>
      </select>
    </div>
  );

  return (
    <Card title="Crop Intelligence" action={cropSelector}>
      <div className="flex flex-col gap-3">
        {/* Overview Banner */}
        <div className="overflow-hidden rounded-lg border border-warm-300 dark:border-[#27322a] bg-white dark:bg-[#161e19] shadow-xs">
          <div className="border-b border-warm-200 dark:border-[#242d27] bg-warm-50 dark:bg-[#131a15] p-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="font-headline text-base font-semibold tracking-tight text-forest-900 dark:text-warm-100">
                  {risk.crop_name} Monitor
                </h2>
                <p className="font-mono text-[10px] text-on-surface-variant uppercase tracking-wider mt-0.5">
                  Data Provenance:{" "}
                  <span className="text-forest-700 dark:text-forest-400 font-medium capitalize">
                    {risk.provenance_summary || "unknown"}
                  </span>
                </p>
              </div>

              <div className="flex flex-wrap gap-2 justify-end">
                <div className={`flex flex-col items-end rounded-md border px-3 py-1 shadow-xs ${overallColor}`}>
                  <span className="text-[9px] font-mono uppercase tracking-wider opacity-85">
                    Overall Disease Risk
                  </span>
                  <span className="font-mono text-sm font-bold capitalize">
                    {risk.overall_risk.replace("_", " ")}
                  </span>
                </div>

                {forecastError ? (
                  <div className="flex flex-col justify-center rounded-md border border-warm-300 dark:border-[#2a372f] bg-warm-100 dark:bg-[#18201b] px-3 py-1 text-on-surface-variant">
                    <span className="text-xs font-mono">Forecast unavailable</span>
                  </div>
                ) : (
                  <>
                    {next24h ? (
                      <div
                        title={next24h.uncertainty_note}
                        className={`flex flex-col items-end rounded-md border px-3 py-1 shadow-xs ${getRiskColorClass(next24h.overall_risk)}`}
                      >
                        <span className="text-[9px] font-mono uppercase tracking-wider opacity-85">
                          +{next24h.horizon_hours}h Forecast
                        </span>
                        <span className="font-mono text-sm font-bold capitalize">
                          {next24h.overall_risk.replace("_", " ")}
                        </span>
                      </div>
                    ) : (
                      <div className="flex flex-col justify-center rounded-md border border-warm-300 dark:border-[#2a372f] bg-warm-100 dark:bg-[#18201b] px-3 py-1 text-on-surface-variant">
                        <span className="text-xs font-mono">+24h unavailable</span>
                      </div>
                    )}

                    {next48h ? (
                      <div
                        title={next48h.uncertainty_note}
                        className={`flex flex-col items-end rounded-md border px-3 py-1 shadow-xs ${getRiskColorClass(next48h.overall_risk)}`}
                      >
                        <span className="text-[9px] font-mono uppercase tracking-wider opacity-85">
                          +{next48h.horizon_hours}h Forecast
                        </span>
                        <span className="font-mono text-sm font-bold capitalize">
                          {next48h.overall_risk.replace("_", " ")}
                        </span>
                      </div>
                    ) : (
                      <div className="flex flex-col justify-center rounded-md border border-warm-300 dark:border-[#2a372f] bg-warm-100 dark:bg-[#18201b] px-3 py-1 text-on-surface-variant">
                        <span className="text-xs font-mono">+48h unavailable</span>
                      </div>
                    )}
                  </>
                )}
              </div>
            </div>
          </div>

          {/* Missing Inputs Warning */}
          {(risk.missing_inputs.length > 0 || (next24h?.missing_inputs?.length ?? 0) > 0) && (
            <div className="border-b border-amber-200 dark:border-amber-900/60 bg-amber-50 dark:bg-amber-950/30 px-4 py-2 text-xs font-mono text-amber-800 dark:text-amber-300">
              <strong>Limited Assessment:</strong>
              {risk.missing_inputs.length > 0 && ` Current missing ${risk.missing_inputs.join(", ")}.`}
              {next24h?.missing_inputs &&
                next24h.missing_inputs.length > 0 &&
                ` Forecast missing ${next24h.missing_inputs.join(", ")}.`}
              {" Risk engine confidence is degraded."}
            </div>
          )}

          <div className="grid grid-cols-1 divide-y divide-warm-200 dark:divide-[#242d27] md:grid-cols-2 md:divide-x md:divide-y-0">
            {/* Irrigation Advisory */}
            <div className="p-4 sm:p-5">
              <h3 className="mb-2 flex items-center gap-1.5 font-headline text-xs font-semibold uppercase tracking-wider text-forest-700 dark:text-sage-200">
                <span className="material-symbols-outlined text-[16px] text-forest-600 dark:text-forest-400">
                  water_drop
                </span>
                <span>Irrigation Advisory</span>
              </h3>
              <div>
                <p className="text-xs sm:text-sm leading-relaxed text-on-surface">
                  {risk.irrigation_advice}
                </p>
                <div className="mt-3 flex items-center gap-2 text-xs font-mono">
                  <span className="text-on-surface-variant">Status:</span>
                  <span className={`capitalize ${stressColor}`}>{risk.water_stress} Stress</span>
                </div>
              </div>
            </div>

            {/* Disease Detail */}
            <div className="p-4 sm:p-5">
              <h3 className="mb-2 flex items-center gap-1.5 font-headline text-xs font-semibold uppercase tracking-wider text-forest-700 dark:text-sage-200">
                <span className="material-symbols-outlined text-[16px] text-amber-600 dark:text-amber-400">
                  coronavirus
                </span>
                <span>Primary Pathogen Focus</span>
              </h3>
              <div className="space-y-2">
                {risk.diseases.slice(0, 2).map((disease, idx) => (
                  <div
                    key={idx}
                    className="rounded-md border border-warm-300 dark:border-[#27322a] bg-warm-50 dark:bg-[#121914] p-3 shadow-xs"
                  >
                    <div className="flex justify-between items-center mb-1">
                      <span className="font-semibold text-on-surface text-xs font-mono">
                        {disease.disease.split("(")[0]}
                      </span>
                      <span
                        className={`text-[9px] font-mono font-semibold uppercase px-2 py-0.5 rounded border ${
                          disease.risk_level === "high" || disease.risk_level === "very_high"
                            ? "bg-red-50 text-red-700 border-red-200 dark:bg-red-950/40 dark:text-red-300 dark:border-red-900"
                            : disease.risk_level === "moderate"
                              ? "bg-amber-50 text-amber-800 border-amber-200 dark:bg-amber-950/40 dark:text-amber-300 dark:border-amber-800"
                              : "bg-emerald-50 text-emerald-800 border-emerald-200 dark:bg-emerald-950/40 dark:text-emerald-300 dark:border-emerald-800"
                        }`}
                      >
                        {disease.risk_level.replace("_", " ")}
                      </span>
                    </div>
                    <p className="text-xs text-on-surface-variant mt-1 leading-snug">
                      {disease.recommendation}
                    </p>
                  </div>
                ))}
              </div>
            </div>
          </div>

          {/* Historical Trends & Assumptions */}
          {((risk.historical_trends && risk.historical_trends.length > 0) ||
            (risk.scenario_assumptions && risk.scenario_assumptions.length > 0) ||
            (next24h?.scenario_assumptions && next24h.scenario_assumptions.length > 0)) && (
            <div className="border-t border-warm-200 dark:border-[#242d27] bg-warm-50/60 dark:bg-[#111713] p-4">
              <h3 className="mb-2 flex items-center gap-1.5 font-headline text-xs font-semibold uppercase tracking-wider text-forest-700 dark:text-sage-200">
                <span className="material-symbols-outlined text-[16px] text-forest-600 dark:text-forest-400">
                  insights
                </span>
                <span>Context &amp; Assumptions</span>
              </h3>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {risk.historical_trends && risk.historical_trends.length > 0 && (
                  <div>
                    <h4 className="text-[11px] font-mono font-semibold text-on-surface mb-1.5 uppercase">
                      Historical Trends (24h)
                    </h4>
                    <ul className="space-y-1 text-xs font-mono text-on-surface-variant">
                      {risk.historical_trends.map((trend, idx) => (
                        <li key={idx}>
                          <span className="capitalize font-semibold text-on-surface">
                            {trend.sensor_type.replace(/_/g, " ")}
                          </span>
                          :{" "}
                          <span
                            className={
                              trend.trend === "rising"
                                ? "text-forest-700 dark:text-forest-400 font-bold"
                                : trend.trend === "falling"
                                  ? "text-amber-700 dark:text-amber-400 font-bold"
                                  : "text-on-surface-variant"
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
                    <h4 className="text-[11px] font-mono font-semibold text-on-surface mb-1.5 uppercase">
                      Forecast Constraints
                    </h4>
                    <ul className="space-y-1 text-xs font-mono text-on-surface-variant list-disc list-inside">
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
      </div>
    </Card>
  );
}
