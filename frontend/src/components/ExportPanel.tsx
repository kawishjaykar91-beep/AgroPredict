import { useState } from "react";
import { ApiError, downloadExportCsv } from "../api/client";
import { type SensorType, SENSOR_LABELS, SENSOR_TYPES } from "../types/api";
import { Button } from "./ui/Button";
import { Card } from "./ui/Card";

type Range = "1h" | "24h" | "7d" | "all";

const RANGE_LABELS: Record<Range, string> = {
  "1h": "Last hour",
  "24h": "Last 24 hours",
  "7d": "Last 7 days",
  all: "All time",
};

const RANGE_MS: Record<Exclude<Range, "all">, number> = {
  "1h": 60 * 60 * 1_000,
  "24h": 24 * 60 * 60 * 1_000,
  "7d": 7 * 24 * 60 * 60 * 1_000,
};

export function ExportPanel() {
  const [range, setRange] = useState<Range>("24h");
  const [sensor, setSensor] = useState<SensorType | "">("");
  const [downloading, setDownloading] = useState(false);
  const [error, setError] = useState<string | undefined>();

  function buildParams(): { from?: string; to?: string; type?: string } {
    const params: { from?: string; to?: string; type?: string } = {};
    if (range !== "all") {
      params.from = new Date(Date.now() - RANGE_MS[range]).toISOString();
      params.to = new Date().toISOString();
    }
    if (sensor) params.type = sensor;
    return params;
  }

  async function onDownload() {
    setError(undefined);
    setDownloading(true);
    try {
      await downloadExportCsv(buildParams());
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Download failed.");
    } finally {
      setDownloading(false);
    }
  }

  return (
    <Card
      title="Telemetry Stream Export (CSV)"
      subtitle="Export recorded readings with ISO-8601 timestamps and sensor identifiers."
    >
      <div className="space-y-3">
        <label className="block font-label text-label-md text-light-on-surface dark:text-dark-on-surface">
          Export Range
          <select
            value={range}
            onChange={(e) => setRange(e.target.value as Range)}
            aria-label="Export range"
            className="mt-1.5 w-full rounded border border-light-border dark:border-dark-border bg-light-surface dark:bg-dark-background px-3 py-2 font-mono text-mono-sm text-light-on-surface dark:text-dark-on-surface focus:border-light-primary focus:outline-none focus:ring-1 focus:ring-light-primary cursor-pointer"
          >
            {(["1h", "24h", "7d", "all"] as const).map((r) => (
              <option key={r} value={r}>
                {RANGE_LABELS[r]}
              </option>
            ))}
          </select>
        </label>

        <label className="block font-label text-label-md text-light-on-surface dark:text-dark-on-surface">
          Sensor Filter
          <select
            value={sensor}
            onChange={(e) => setSensor(e.target.value as SensorType | "")}
            aria-label="Sensor filter"
            className="mt-1.5 w-full rounded border border-light-border dark:border-dark-border bg-light-surface dark:bg-dark-background px-3 py-2 font-mono text-mono-sm text-light-on-surface dark:text-dark-on-surface focus:border-light-primary focus:outline-none focus:ring-1 focus:ring-light-primary cursor-pointer"
          >
            <option value="">All sensors</option>
            {SENSOR_TYPES.map((t) => (
              <option key={t} value={t}>
                {SENSOR_LABELS[t]}
              </option>
            ))}
          </select>
        </label>

        <Button
          type="button"
          variant="primary"
          loading={downloading}
          onClick={onDownload}
          data-testid="export-button"
          className="w-full py-2.5"
        >
          <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
            download
          </span>
          <span>Download CSV</span>
        </Button>

        {error && (
          <p role="alert" className="text-body-sm font-mono text-critical">
            {error}
          </p>
        )}

        <p className="font-mono text-mono-sm text-light-text-secondary dark:text-dark-text-secondary pt-1 border-t border-light-border dark:border-dark-border">
          Authenticated export preserves source, kind, quality, and UTC timestamps.
        </p>
      </div>
    </Card>
  );
}
