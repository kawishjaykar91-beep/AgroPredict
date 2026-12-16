import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "../api/endpoints";
import { type Alert, SENSOR_LABELS } from "../types/api";
import { Card } from "./ui/Card";

type AlertFilter = "all" | "critical" | "warning";

function severityClasses(severity: Alert["severity"]): string {
  if (severity === "critical") {
    return "border-critical/40 bg-critical-container/60 text-on-critical-container dark:bg-critical/15 dark:text-red-200 dark:border-critical/50";
  }
  return "border-warning/40 bg-warning-container/60 text-on-warning-container dark:bg-warning/15 dark:text-amber-200 dark:border-warning/50";
}

function formatTime(iso: string): string {
  return new Date(iso).toLocaleString();
}

export function AlertsPanel() {
  const [filter, setFilter] = useState<AlertFilter>("all");
  const { data, isLoading, isError } = useQuery({
    queryKey: ["alerts"],
    queryFn: ({ signal }) => api.listAlerts(20, signal),
    refetchOnWindowFocus: false,
    staleTime: 5_000,
  });

  const counts = useMemo(() => {
    const list = data ?? [];
    return {
      all: list.length,
      critical: list.filter((a) => a.severity === "critical").length,
      warning: list.filter((a) => a.severity === "warning").length,
    };
  }, [data]);

  const filtered = useMemo(() => {
    const list = data ?? [];
    if (filter === "all") return list;
    return list.filter((a) => a.severity === filter);
  }, [data, filter]);

  const filterControl =
    (data?.length ?? 0) > 0 ? (
      <div
        role="group"
        aria-label="Filter alerts by severity"
        className="inline-flex items-center gap-1 p-0.5 rounded bg-light-surface-section dark:bg-dark-surface-section border border-light-border dark:border-dark-border"
      >
        {(
          [
            ["all", `All (${counts.all})`],
            ["critical", `Critical (${counts.critical})`],
            ["warning", `Warning (${counts.warning})`],
          ] as const
        ).map(([key, label]) => (
          <button
            key={key}
            type="button"
            aria-pressed={filter === key}
            onClick={() => setFilter(key)}
            className={`px-2 py-1 rounded-sm font-label text-label-sm transition-colors cursor-pointer tabular-nums ${
              filter === key
                ? "bg-light-surface dark:bg-dark-surface text-light-primary dark:text-dark-primary border border-light-border dark:border-dark-border"
                : "text-light-text-secondary dark:text-dark-text-secondary hover:text-light-on-surface"
            }`}
          >
            {label}
          </button>
        ))}
      </div>
    ) : undefined;

  return (
    <Card title="Operational Alerts & Exceptions" action={filterControl}>
      {isLoading && (
        <div className="flex h-32 items-center justify-center font-mono text-mono-sm text-light-text-secondary">
          Loading alerts...
        </div>
      )}
      {isError && (
        <div className="rounded border border-critical/30 bg-critical-container text-on-critical-container p-3 text-body-sm font-body">
          Could not load alerts.
        </div>
      )}
      {!isLoading && !isError && (data?.length ?? 0) === 0 && (
        <div className="rounded-lg border border-success/30 bg-success-container text-on-success-container p-4 text-body-sm font-body flex items-center gap-2.5">
          <span className="material-symbols-outlined text-[20px] shrink-0" aria-hidden="true">
            check_circle
          </span>
          <span>No active threshold breaches. All sensors are within configured bands.</span>
        </div>
      )}
      {!isLoading && !isError && (data?.length ?? 0) > 0 && filtered.length === 0 && (
        <div className="rounded-lg border border-light-border dark:border-dark-border bg-light-surface-section dark:bg-dark-surface-section p-4 text-body-sm text-light-text-secondary">
          No {filter} alerts recorded.
        </div>
      )}
      {!isLoading && !isError && filtered.length > 0 && (
        <ul className="space-y-2.5 max-h-[420px] overflow-y-auto pr-1" role="list">
          {filtered.map((alert) => (
            <li
              key={alert.id}
              data-testid={`alert-${alert.id}`}
              className={`rounded-lg border p-3.5 text-body-sm ${severityClasses(alert.severity)}`}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="font-mono text-mono-sm font-semibold uppercase flex items-center gap-1.5">
                  <span className="material-symbols-outlined text-[16px]" aria-hidden="true">
                    warning
                  </span>
                  {SENSOR_LABELS[alert.type]} · {alert.severity}
                </span>
                <span className="font-mono text-mono-sm opacity-80 tabular-nums">
                  {formatTime(alert.created_at)}
                </span>
              </div>
              <div className="mt-1.5 font-mono text-mono-sm">
                Triggered value: <strong className="font-bold tabular-nums">{alert.value}</strong>
              </div>
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}
