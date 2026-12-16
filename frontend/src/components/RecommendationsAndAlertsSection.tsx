import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "../api/endpoints";
import { AlertsPanel } from "./AlertsPanel";

interface RecommendationsAndAlertsProps {
  cropId?: string;
  growthStage?: string;
}

interface ActionableItem {
  category: "action" | "stress" | "monitor" | "optimal";
  categoryLabel: string;
  categoryClass: string;
  domain: "Thermal" | "Pathogen" | "Hydrological" | "Microclimate" | "Hardware";
  icon: string;
  title: string;
  detail: string;
  source: string;
}

export function RecommendationsAndAlertsSection({
  cropId: propCropId,
  growthStage: propGrowthStage,
}: RecommendationsAndAlertsProps) {
  const [filter, setFilter] = useState<"all" | "action" | "stress" | "optimal">("all");

  const { data: config } = useQuery({
    queryKey: ["cropConfig", "default"],
    queryFn: ({ signal }) => api.getCropConfig("default", signal),
    enabled: !propCropId || !propGrowthStage,
  });

  const cropId = propCropId || config?.crop_id || "rice";
  const growthStage = propGrowthStage || config?.growth_stage || "vegetative";

  const { data: risk } = useQuery({
    queryKey: ["cropRisk", cropId, growthStage, "default"],
    queryFn: ({ signal }) => api.getCropRisk(cropId, "default", growthStage, signal),
    staleTime: 10_000,
  });

  const { data: irrigation } = useQuery({
    queryKey: ["irrigationAdvisory", cropId, growthStage, "default"],
    queryFn: ({ signal }) => api.getIrrigationAdvisory(cropId, growthStage, "default", signal),
    staleTime: 10_000,
  });

  const actionableItems = useMemo<ActionableItem[]>(() => {
    const items: ActionableItem[] = [];

    if (risk?.heat_stress === "lethal_heat_shock") {
      items.push({
        category: "action",
        categoryLabel: "Take specific action",
        categoryClass: "bg-critical-container text-on-critical-container border-critical/30",
        domain: "Thermal",
        icon: "warning",
        title: "Emergency Thermal Mitigation Required",
        detail:
          risk.heat_stress_detail ||
          "Canopy temperature has breached critical biological threshold. Activate cooling ventilation and shade immediately.",
        source: "Canopy BMP280 Probe",
      });
    } else if (risk?.heat_stress === "severe_heat_stress") {
      items.push({
        category: "action",
        categoryLabel: "Take specific action",
        categoryClass: "bg-critical-container text-on-critical-container border-critical/30",
        domain: "Thermal",
        icon: "thermostat",
        title: "Severe Heat Stress Intervention",
        detail:
          risk.heat_stress_detail ||
          "Canopy thermal regime induces cellular stress and accelerated respiration. Increase cooling flow.",
        source: "Canopy BMP280 Probe",
      });
    } else if (risk?.heat_stress === "mild_heat_stress") {
      items.push({
        category: "stress",
        categoryLabel: "Investigate possible stress",
        categoryClass: "bg-warning-container text-on-warning-container border-warning/30",
        domain: "Thermal",
        icon: "thermostat",
        title: "Mild Canopy Heat Buildup",
        detail:
          risk.heat_stress_detail ||
          "Temperature approaching upper developmental threshold. Monitor transpiration and ventilation status.",
        source: "Canopy BMP280 Probe",
      });
    } else {
      items.push({
        category: "optimal",
        categoryLabel: "No action required",
        categoryClass: "bg-success-container text-on-success-container border-success/30",
        domain: "Thermal",
        icon: "check_circle",
        title: "Thermal Regime Within Optimal Envelope",
        detail:
          risk?.heat_stress_detail ||
          "Measured air temperature aligns with documented physiological growth optima.",
        source: "Canopy BMP280 Probe",
      });
    }

    if (risk?.diseases && risk.diseases.length > 0) {
      const highDiseases = risk.diseases.filter(
        (d) => d.risk_level === "high" || d.risk_level === "very_high",
      );
      const modDiseases = risk.diseases.filter((d) => d.risk_level === "moderate");

      for (const hd of highDiseases) {
        items.push({
          category: "action",
          categoryLabel: "Take specific action",
          categoryClass: "bg-critical-container text-on-critical-container border-critical/30",
          domain: "Pathogen",
          icon: "coronavirus",
          title: `High Suitability: ${hd.disease}`,
          detail: hd.recommendation,
          source: "Pathogen Suitability Model",
        });
      }

      for (const md of modDiseases) {
        items.push({
          category: "stress",
          categoryLabel: "Investigate possible stress",
          categoryClass: "bg-warning-container text-on-warning-container border-warning/30",
          domain: "Pathogen",
          icon: "search",
          title: `Moderate Suitability: ${md.disease}`,
          detail: md.recommendation,
          source: "Pathogen Suitability Model",
        });
      }

      if (highDiseases.length === 0 && modDiseases.length === 0) {
        items.push({
          category: "monitor",
          categoryLabel: "Continue monitoring",
          categoryClass:
            "bg-light-surface-section text-light-text-secondary border-light-border dark:bg-dark-surface-section dark:text-dark-text-secondary dark:border-dark-border",
          domain: "Pathogen",
          icon: "visibility",
          title: "Low Pathogen Suitability Across Monitored Organisms",
          detail:
            "Current ambient temperature, moisture, and light conditions remain unfavorable for pathogen suitability.",
          source: "Pathogen Suitability Model",
        });
      }
    }

    if (irrigation) {
      if (irrigation.irrigation_recommended) {
        items.push({
          category: irrigation.urgency === "high" ? "action" : "stress",
          categoryLabel:
            irrigation.urgency === "high" ? "Take specific action" : "Investigate possible stress",
          categoryClass:
            irrigation.urgency === "high"
              ? "bg-critical-container text-on-critical-container border-critical/30"
              : "bg-warning-container text-on-warning-container border-warning/30",
          domain: "Hydrological",
          icon: "water_drop",
          title: `Irrigation Advisory (${irrigation.urgency} Urgency)`,
          detail: irrigation.advisory_message,
          source: `FAO-56 PM (${irrigation.et0_source})`,
        });
      } else {
        items.push({
          category: "optimal",
          categoryLabel: "No action required",
          categoryClass: "bg-success-container text-on-success-container border-success/30",
          domain: "Hydrological",
          icon: "check_circle",
          title: "Root-Zone Hydration Adequate",
          detail: irrigation.advisory_message,
          source: `FAO-56 PM (${irrigation.et0_source})`,
        });
      }
    }

    if (risk?.vpd_status && risk.vpd_status !== "optimal") {
      items.push({
        category: "stress",
        categoryLabel: "Investigate possible stress",
        categoryClass: "bg-warning-container text-on-warning-container border-warning/30",
        domain: "Microclimate",
        icon: "opacity",
        title: `Vapor Pressure Deficit ${risk.vpd_status.replace(/_/g, " ")}`,
        detail:
          risk.vpd_detail ||
          "Estimated vapor demand deviates from ideal stomatal range. Review ventilation and hydration.",
        source: risk.vpd_source || "Mixed-Source Estimate",
      });
    }

    return items;
  }, [risk, irrigation]);

  const filteredItems = useMemo(() => {
    if (filter === "all") return actionableItems;
    if (filter === "stress") {
      return actionableItems.filter((i) => i.category === "stress" || i.category === "monitor");
    }
    return actionableItems.filter((i) => i.category === filter);
  }, [actionableItems, filter]);

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-gutter-lg items-start">
      {/* Recommendations Feed (7 cols) */}
      <div className="lg:col-span-7 rounded-lg border border-light-border dark:border-dark-border bg-light-surface dark:bg-dark-surface p-gutter-lg flex flex-col gap-gutter-md">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-light-border dark:border-dark-border pb-3">
          <div>
            <h3 className="font-headline text-headline-sm text-light-on-surface dark:text-dark-on-surface">
              Agronomic Guidance &amp; Decisions
            </h3>
            <p className="font-body text-body-sm text-light-text-secondary dark:text-dark-text-secondary">
              Evidence-based status classifications from deterministic models.
            </p>
          </div>

          <div
            role="group"
            aria-label="Filter recommendations"
            className="inline-flex items-center gap-1 p-0.5 rounded bg-light-surface-section dark:bg-dark-surface-section border border-light-border dark:border-dark-border"
          >
            {(
              [
                ["all", "All"],
                ["action", "Action"],
                ["stress", "Monitor / Stress"],
                ["optimal", "Optimal"],
              ] as const
            ).map(([key, label]) => (
              <button
                key={key}
                type="button"
                aria-pressed={filter === key}
                onClick={() => setFilter(key)}
                className={`px-2 py-1 rounded-sm font-label text-label-sm transition-colors cursor-pointer ${
                  filter === key
                    ? "bg-light-surface dark:bg-dark-surface text-light-primary dark:text-dark-primary border border-light-border dark:border-dark-border"
                    : "text-light-text-secondary dark:text-dark-text-secondary hover:text-light-on-surface"
                }`}
              >
                {label}
              </button>
            ))}
          </div>
        </div>

        <div className="space-y-3">
          {filteredItems.map((item, idx) => (
            <article
              key={idx}
              className="rounded-lg border border-light-border dark:border-dark-border bg-light-surface-section dark:bg-dark-surface-section p-3.5 space-y-2"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2.5 min-w-0">
                  <span
                    className={`w-7 h-7 rounded flex items-center justify-center shrink-0 ${
                      item.category === "action"
                        ? "bg-critical-container text-on-critical-container"
                        : item.category === "stress"
                          ? "bg-warning-container text-on-warning-container"
                          : item.category === "monitor"
                            ? "bg-light-surface dark:bg-dark-surface text-light-text-secondary"
                            : "bg-success-container text-on-success-container"
                    }`}
                  >
                    <span className="material-symbols-outlined text-[16px]" aria-hidden="true">
                      {item.icon}
                    </span>
                  </span>
                  <h4 className="font-headline text-label-lg text-light-on-surface dark:text-dark-on-surface">
                    {item.title}
                  </h4>
                </div>
                <span className={`font-label text-label-sm uppercase px-2.5 py-0.5 rounded border shrink-0 ${item.categoryClass}`}>
                  {item.categoryLabel}
                </span>
              </div>

              <p className="font-body text-body-sm text-light-text-secondary dark:text-dark-text-secondary pl-9 text-pretty">
                {item.detail}
              </p>

              <footer className="pl-9 pt-2 border-t border-light-border dark:border-dark-border flex flex-wrap items-center justify-between gap-2 font-mono text-mono-sm text-light-text-secondary dark:text-dark-text-secondary">
                <span>Domain: {item.domain}</span>
                <span>Source: {item.source}</span>
              </footer>
            </article>
          ))}
        </div>

        <p className="pt-2 border-t border-light-border dark:border-dark-border font-mono text-mono-sm text-light-text-secondary dark:text-dark-text-secondary">
          Recommendations never auto-trigger chemical sprays; confirm visual field symptoms before treatment.
        </p>
      </div>

      {/* Active Alerts & Severity Filter (5 cols) */}
      <div className="lg:col-span-5">
        <AlertsPanel />
      </div>
    </div>
  );
}
