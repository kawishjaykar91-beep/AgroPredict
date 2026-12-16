import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../api/endpoints";
import type { AiInsightsFocus, AiInsightsResponse, CropId } from "../types/api";
import { Button } from "./ui/Button";
import { Card } from "./ui/Card";

interface AiInsightsPanelProps {
  cropId: string;
  growthStage: string;
  fieldId?: string;
}

const FOCUS_OPTIONS: Array<{ id: AiInsightsFocus; label: string }> = [
  { id: "all", label: "All Domains" },
  { id: "environment", label: "Environment" },
  { id: "crop_health", label: "Crop Health" },
  { id: "forecast", label: "Forecast" },
  { id: "water_management", label: "Water & Irrigation" },
];

export function AiInsightsPanel({
  cropId,
  growthStage,
  fieldId = "default",
}: AiInsightsPanelProps) {
  const queryClient = useQueryClient();
  const [focus, setFocus] = useState<AiInsightsFocus>("all");
  const [activeInsight, setActiveInsight] = useState<AiInsightsResponse | null>(null);

  const { data: aiStatus, isLoading: statusLoading } = useQuery({
    queryKey: ["ai", "status"],
    queryFn: ({ signal }) => api.getAiStatus(signal),
    staleTime: 60_000,
  });

  const generateMutation = useMutation({
    mutationFn: (selectedFocus: AiInsightsFocus) =>
      api.generateAiInsights({
        crop_id: cropId as CropId,
        growth_stage: growthStage,
        field_id: fieldId,
        focus: selectedFocus,
      }),
    onSuccess: (res) => {
      setActiveInsight(res);
      queryClient.invalidateQueries({ queryKey: ["ai", "status"] });
    },
  });

  useEffect(() => {
    if (activeInsight && (activeInsight.crop_id !== cropId || activeInsight.growth_stage !== growthStage)) {
      setActiveInsight(null);
    }
  }, [cropId, growthStage, activeInsight]);

  const showSection = (sectionFocus: AiInsightsFocus) =>
    focus === "all" || focus === sectionFocus;

  return (
    <Card
      title="AI-Powered Agronomic Insights"
      subtitle="Synthesized interpretation of live sensors, weather feeds, disease suitability, and FAO-56 water balance — visually separated from raw facts."
      action={
        <div className="flex flex-wrap items-center gap-2">
          <span
            className={`px-2.5 py-1 rounded-xs font-mono text-mono-sm ${
              aiStatus?.available
                ? "bg-success-container text-on-success-container"
                : "bg-warning-container text-on-warning-container"
            }`}
          >
            {statusLoading
              ? "Checking AI..."
              : aiStatus?.available
                ? `AI Ready: ${aiStatus.provider} (${aiStatus.model})`
                : "AI Provider Unavailable"}
          </span>
          <Button
            type="button"
            variant="primary"
            onClick={() => generateMutation.mutate(focus)}
            disabled={generateMutation.isPending}
          >
            <span className="material-symbols-outlined text-[17px]" aria-hidden="true">
              auto_awesome
            </span>
            <span>{generateMutation.isPending ? "Analyzing..." : "Generate Insights"}</span>
          </Button>
        </div>
      }
    >
      <div className="space-y-gutter-md">
        {/* Focus Domain Filter + Context Indicator */}
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-light-border dark:border-dark-border pb-3">
          <div className="flex flex-wrap gap-1.5">
            {FOCUS_OPTIONS.map((opt) => (
              <button
                key={opt.id}
                type="button"
                aria-pressed={focus === opt.id}
                onClick={() => setFocus(opt.id)}
                className={`px-3 py-1 rounded font-label text-label-sm border transition-colors cursor-pointer ${
                  focus === opt.id
                    ? "bg-light-primary text-light-on-primary border-light-primary dark:bg-dark-primary dark:text-dark-on-primary"
                    : "bg-light-surface-section text-light-on-surface border-light-border hover:bg-light-surface-subtle dark:bg-dark-surface-section dark:text-dark-on-surface dark:border-dark-border"
                }`}
              >
                {opt.label}
              </button>
            ))}
          </div>

          <span className="font-mono text-mono-sm text-light-text-secondary dark:text-dark-text-secondary capitalize">
            Context: <strong className="text-light-on-surface dark:text-dark-on-surface">{cropId}</strong> ·{" "}
            {growthStage.replace(/_/g, " ")}
          </span>
        </div>

        {/* Network / Request Error */}
        {generateMutation.isError && (
          <div
            role="alert"
            className="rounded-lg border border-critical/30 bg-critical-container text-on-critical-container p-4 text-body-sm"
          >
            <strong>Insight Request Failed:</strong>{" "}
            {generateMutation.error instanceof Error
              ? generateMutation.error.message
              : "Could not reach backend AI insights service."}
          </div>
        )}

        {/* Loading State */}
        {generateMutation.isPending && (
          <div className="rounded-lg border border-light-border dark:border-dark-border bg-light-surface-section dark:bg-dark-surface-section p-8 flex flex-col items-center justify-center gap-2 text-center">
            <span className="material-symbols-outlined text-[28px] text-light-primary dark:text-dark-primary animate-spin" aria-hidden="true">
              progress_activity
            </span>
            <p className="font-headline text-headline-sm text-light-on-surface dark:text-dark-on-surface">
              Generating Agronomic Insights...
            </p>
            <p className="font-body text-body-sm text-light-text-secondary dark:text-dark-text-secondary max-w-lg">
              Aggregating latest ESP32 telemetry, 7-day trends, Open-Meteo forecasts, and{" "}
              <span className="capitalize">{cropId}</span> ({growthStage.replace(/_/g, " ")}) models.
            </p>
          </div>
        )}

        {/* Initial Empty State */}
        {!activeInsight && !generateMutation.isPending && (
          <div className="rounded-lg border border-light-border dark:border-dark-border bg-light-surface-section dark:bg-dark-surface-section p-5 text-body-sm space-y-2">
            <p className="text-light-on-surface dark:text-dark-on-surface leading-relaxed">
              Click <strong>Generate Insights</strong> to synthesize current ESP32 readings, 7-day trends, disease suitability drivers, forecast hazards, and FAO-56 irrigation balance for{" "}
              <strong className="capitalize">{cropId}</strong> ({growthStage.replace(/_/g, " ")}).
            </p>
            {!statusLoading && aiStatus && !aiStatus.available && (
              <p className="font-mono text-mono-sm text-on-warning-container bg-warning-container px-3 py-2 rounded">
                Note: {aiStatus.reason} Verified non-AI platform telemetry facts will still be shown.
              </p>
            )}
          </div>
        )}

        {/* Loaded Result or Honest Fallback */}
        {activeInsight && !generateMutation.isPending && (
          <div className="space-y-gutter-md">
            {!activeInsight.ai_available && (
              <div
                role="alert"
                className="rounded-lg border border-warning/40 bg-warning-container text-on-warning-container p-4 text-body-sm space-y-1.5"
              >
                <div className="font-mono text-mono-sm font-bold uppercase">
                  {activeInsight.error_code === "quota_exceeded"
                    ? `Gemini Quota Limit Reached (${activeInsight.model})`
                    : `AI Generative Synthesis Unavailable (${activeInsight.provider})`}
                </div>
                <p>{activeInsight.error}</p>
                <p className="font-mono text-mono-sm">
                  All deterministic agricultural monitoring, risk assessment, and irrigation calculations remain fully operational below.
                </p>
              </div>
            )}

            <div className="grid grid-cols-1 lg:grid-cols-3 gap-gutter-lg items-start">
              {/* Main Insight Synthesis & Takeaways (2 cols) */}
              <div className="lg:col-span-2 space-y-gutter-md">
                {activeInsight.ai_available && (
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-gutter-md">
                    {showSection("environment") && activeInsight.environmental_insight && (
                      <div className="rounded-lg border border-light-border dark:border-dark-border bg-light-surface-section dark:bg-dark-surface-section p-4">
                        <h3 className="font-headline text-label-lg text-light-on-surface dark:text-dark-on-surface mb-1.5">
                          Environmental Conditions &amp; Trends
                        </h3>
                        <p className="font-body text-body-sm text-light-on-surface dark:text-dark-on-surface leading-relaxed text-pretty">
                          {activeInsight.environmental_insight}
                        </p>
                      </div>
                    )}

                    {showSection("crop_health") && activeInsight.crop_health_insight && (
                      <div className="rounded-lg border border-light-border dark:border-dark-border bg-light-surface-section dark:bg-dark-surface-section p-4">
                        <h3 className="font-headline text-label-lg text-light-on-surface dark:text-dark-on-surface mb-1.5">
                          Crop Health &amp; Disease Suitability
                        </h3>
                        <p className="font-body text-body-sm text-light-on-surface dark:text-dark-on-surface leading-relaxed text-pretty">
                          {activeInsight.crop_health_insight}
                        </p>
                      </div>
                    )}

                    {showSection("forecast") && activeInsight.forecast_insight && (
                      <div className="rounded-lg border border-light-border dark:border-dark-border bg-light-surface-section dark:bg-dark-surface-section p-4">
                        <h3 className="font-headline text-label-lg text-light-on-surface dark:text-dark-on-surface mb-1.5">
                          Forecast Outlook (+24h to +72h)
                        </h3>
                        <p className="font-body text-body-sm text-light-on-surface dark:text-dark-on-surface leading-relaxed text-pretty">
                          {activeInsight.forecast_insight}
                        </p>
                      </div>
                    )}

                    {showSection("water_management") && activeInsight.water_management_insight && (
                      <div className="rounded-lg border border-light-border dark:border-dark-border bg-light-surface-section dark:bg-dark-surface-section p-4">
                        <h3 className="font-headline text-label-lg text-light-on-surface dark:text-dark-on-surface mb-1.5">
                          Water &amp; Irrigation Planning
                        </h3>
                        <p className="font-body text-body-sm text-light-on-surface dark:text-dark-on-surface leading-relaxed text-pretty">
                          {activeInsight.water_management_insight}
                        </p>
                      </div>
                    )}
                  </div>
                )}

                {activeInsight.key_takeaways.length > 0 && (
                  <div className="rounded-lg border border-success/30 bg-success-container text-on-success-container p-4">
                    <h4 className="font-label text-label-md uppercase mb-2">
                      Actionable Monitoring Takeaways
                    </h4>
                    <ul className="list-disc pl-5 text-body-sm space-y-1">
                      {activeInsight.key_takeaways.map((item, idx) => (
                        <li key={idx}>{item}</li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>

              {/* Supporting Ground-Truth Context & Caveats (1 col) */}
              <aside className="rounded-lg border border-light-border dark:border-dark-border bg-light-surface-section dark:bg-dark-surface-section p-4 space-y-3">
                {activeInsight.missing_or_stale_warnings.length > 0 && (
                  <div className="rounded bg-warning-container text-on-warning-container p-3 font-mono text-mono-sm">
                    <strong>Data Gaps / Freshness Caveats:</strong>{" "}
                    {activeInsight.missing_or_stale_warnings.join(" • ")}
                  </div>
                )}

                {activeInsight.deterministic_facts.length > 0 && (
                  <div>
                    <h4 className="font-label text-label-sm uppercase text-light-text-secondary dark:text-dark-text-secondary mb-2">
                      Verified Telemetry &amp; Rule-Engine Ground Truth (Non-AI)
                    </h4>
                    <ul className="list-disc pl-4 font-mono text-mono-sm text-light-on-surface dark:text-dark-on-surface space-y-1.5">
                      {activeInsight.deterministic_facts.map((fact, idx) => (
                        <li key={idx}>{fact}</li>
                      ))}
                    </ul>
                  </div>
                )}

                <div className="p-3 rounded bg-info-container text-on-info-container text-body-sm">
                  <strong>Limitations:</strong> AI insights summarize platform records only; soil moisture is simulated, water-level % is provisional, and suitability scores do not confirm disease infection.
                </div>
              </aside>
            </div>

            <footer className="flex flex-wrap items-center justify-between gap-2 font-mono text-mono-sm text-light-text-secondary dark:text-dark-text-secondary border-t border-light-border dark:border-dark-border pt-2.5 tabular-nums">
              <span>
                Generated: {new Date(activeInsight.generated_at).toLocaleString()} · Model:{" "}
                {activeInsight.ai_available
                  ? `${activeInsight.provider}/${activeInsight.model}`
                  : "deterministic fallback"}
              </span>
              <span>Environmental suitability ≠ confirmed diagnosis</span>
            </footer>
          </div>
        )}
      </div>
    </Card>
  );
}
