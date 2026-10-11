import { useQuery } from "@tanstack/react-query";
import { api } from "../api/endpoints";
import { type Alert, SENSOR_LABELS } from "../types/api";
import { Card } from "./ui/Card";

function severityClasses(severity: Alert["severity"]): string {
  if (severity === "critical") {
    return "border-red-200 bg-red-50 text-red-800 dark:bg-red-950/40 dark:text-red-300 dark:border-red-900/60";
  }
  return "border-amber-200 bg-amber-50 text-amber-800 dark:bg-amber-950/40 dark:text-amber-300 dark:border-amber-900/60";
}

function formatTime(iso: string): string {
  return new Date(iso).toLocaleString();
}

export function AlertsPanel() {
  const { data, isLoading, isError } = useQuery({
    queryKey: ["alerts"],
    queryFn: ({ signal }) => api.listAlerts(20, signal),
    refetchOnWindowFocus: false,
    staleTime: 5_000,
  });

  return (
    <Card title="Operational Alerts & Exceptions">
      {isLoading && (
        <div className="flex h-32 items-center justify-center font-mono text-xs text-on-surface-variant">
          <span className="inline-flex items-center gap-2">
            <span className="w-2 h-2 rounded-full bg-amber-500 animate-pulse"></span>
            Loading alerts...
          </span>
        </div>
      )}
      {isError && (
        <div className="rounded-md border border-red-200 bg-red-50 dark:bg-red-950/40 p-3 text-xs font-mono text-red-700 dark:text-red-300">
          Could not load alerts.
        </div>
      )}
      {!isLoading && !isError && (data?.length ?? 0) === 0 && (
        <div className="rounded-md border border-emerald-200 dark:border-emerald-900/50 bg-emerald-50/60 dark:bg-emerald-950/30 p-4 text-xs font-mono text-emerald-800 dark:text-emerald-300 flex items-center gap-2.5">
          <span className="material-symbols-outlined text-emerald-600 dark:text-emerald-400 text-[18px]">
            check_circle
          </span>
          <span>No active threshold breaches. All sensors within calibrated operational bands.</span>
        </div>
      )}
      {!isLoading && !isError && (data?.length ?? 0) > 0 && (
        <ul className="space-y-2 max-h-[320px] overflow-y-auto pr-1" role="list">
          {data!.map((alert) => (
            <li
              key={alert.id}
              data-testid={`alert-${alert.id}`}
              className={`rounded-md border p-3 font-mono text-xs shadow-xs ${severityClasses(alert.severity)}`}
            >
              <div className="flex items-center justify-between">
                <span className="font-semibold uppercase flex items-center gap-1.5">
                  <span className="material-symbols-outlined text-[15px]">warning</span>
                  {SENSOR_LABELS[alert.type]} · {alert.severity}
                </span>
                <span className="text-[10px] opacity-75">{formatTime(alert.created_at)}</span>
              </div>
              <div className="mt-1 text-[11px] opacity-90">
                Triggered value: <strong className="font-bold">{alert.value}</strong>
              </div>
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}
