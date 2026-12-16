import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { useAuth } from "../auth/AuthContext";
import { api } from "../api/endpoints";
import { HistoryChart } from "./HistoryChart";
import { AlertsPanel } from "./AlertsPanel";
import { ThresholdsForm } from "./ThresholdsForm";
import { ExportPanel } from "./ExportPanel";
import { UsbSerialBadge } from "./UsbSerialBadge";
import { Button } from "./ui/Button";

export function AnalyticsWorkspace() {
  const { apiKey, role } = useAuth();
  const [deviceKey, setDeviceKey] = useState<string | null>(apiKey ?? null);
  const [copiedKey, setCopiedKey] = useState(false);
  const [isRotatingKey, setIsRotatingKey] = useState(false);

  const { data: serialStatus } = useQuery({
    queryKey: ["serial", "status"],
    queryFn: ({ signal }) => api.serialStatus(signal),
    refetchInterval: 3_000,
    staleTime: 1_000,
  });

  const handleCopyKey = () => {
    if (deviceKey) {
      navigator.clipboard.writeText(deviceKey);
      setCopiedKey(true);
      setTimeout(() => setCopiedKey(false), 2000);
    }
  };

  const handleRotateKey = async () => {
    const confirmed = window.confirm(
      "Warning: Rotating your Device Key will disconnect your physical ESP32 station until reconfigured. Continue?",
    );
    if (!confirmed) return;

    try {
      setIsRotatingKey(true);
      const res = await api.rotateApiKey();
      if (res.api_key) {
        setDeviceKey(res.api_key);
      }
    } catch {
      alert("Failed to rotate device key. Please try again.");
    } finally {
      setIsRotatingKey(false);
    }
  };

  return (
    <div className="space-y-6">
      <section className="grid grid-cols-1 xl:grid-cols-12 gap-gutter-lg">
        <div className="xl:col-span-8">
          <HistoryChart />
        </div>
        <div className="xl:col-span-4">
          <AlertsPanel />
        </div>
      </section>

      <ThresholdsForm />

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-gutter-lg">
        <ExportPanel />

        <div className="rounded-lg border border-light-border dark:border-dark-border bg-light-surface dark:bg-dark-surface p-gutter-lg flex flex-col justify-between gap-4">
          <div>
            <div className="flex items-center justify-between border-b border-light-border dark:border-dark-border pb-3 mb-3">
              <h3 className="font-headline text-headline-sm text-light-on-surface dark:text-dark-on-surface">
                ESP32 Station &amp; API Key Governance
              </h3>
              <UsbSerialBadge serial={serialStatus} />
            </div>

            <p className="text-body-sm text-light-text-secondary dark:text-dark-text-secondary mb-4">
              Physical edge telemetry ingestion is authorized via your station API key. Enter this token in the ESP32 setup portal (<code>AgriIntel-Setup</code>) or USB serial firmware.
            </p>

            <div className="rounded border border-light-border dark:border-dark-border bg-light-surface-section dark:bg-dark-surface-section p-3 font-mono text-mono-sm">
              <div className="uppercase text-light-text-secondary mb-1">Station Provisioning Token</div>
              <div className="flex items-center justify-between gap-2">
                <span className="font-semibold text-light-on-surface dark:text-dark-on-surface truncate">
                  {deviceKey ? `${deviceKey.slice(0, 10)}••••••••${deviceKey.slice(-6)}` : "No key provisioned"}
                </span>
                <div className="flex items-center gap-2 shrink-0">
                  <Button variant="secondary" onClick={handleCopyKey} disabled={!deviceKey}>
                    {copiedKey ? "Copied!" : "Copy Key"}
                  </Button>
                  {role === "operator" && (
                    <Button variant="secondary" onClick={handleRotateKey} disabled={isRotatingKey}>
                      {isRotatingKey ? "Rotating..." : "Rotate Key"}
                    </Button>
                  )}
                </div>
              </div>
            </div>
          </div>

          <div className="pt-3 border-t border-light-border dark:border-dark-border font-mono text-mono-sm text-light-text-secondary flex flex-wrap items-center justify-between gap-2 tabular-nums">
            <span>Port: {serialStatus?.port || "Auto-detect"}</span>
            <span>Baud: {serialStatus?.baud_rate || 115200}</span>
            <span>Packets Rx: {serialStatus?.readings_count || 0}</span>
          </div>
        </div>
      </div>
    </div>
  );
}
