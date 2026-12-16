import type { SerialStatus } from "../types/api";

interface UsbSerialBadgeProps {
  serial?: SerialStatus | null;
}

export function UsbSerialBadge({ serial }: UsbSerialBadgeProps) {
  let label = "USB Disconnected";
  let dotClass = "bg-light-outline dark:bg-dark-outline";
  let badgeClass =
    "bg-light-surface-section text-light-text-secondary border-light-border dark:bg-dark-surface-section dark:text-dark-text-secondary dark:border-dark-border";
  let title = "ESP32 USB Serial disconnected";

  if (!serial || !serial.enabled) {
    label = "USB Disabled";
    title = "USB Serial ingestion is disabled in configuration";
  } else if (serial.status === "connected") {
    label = `USB Connected — ${serial.port || "COM9"}`;
    dotClass = "bg-success";
    badgeClass =
      "bg-success-container text-on-success-container border-success/30 dark:bg-success/20 dark:text-emerald-200 dark:border-success/40";
    title = `ESP32 connected on ${serial.port} at ${serial.baud_rate} baud`;
  } else if (serial.status === "port_busy") {
    label = "USB Port Busy";
    dotClass = "bg-warning animate-pulse";
    badgeClass =
      "bg-warning-container text-on-warning-container border-warning/30 dark:bg-warning/20 dark:text-amber-200 dark:border-warning/40";
    title = serial.error || `Port ${serial.port} is busy. Close Arduino Serial Monitor.`;
  } else if (serial.status === "reconnecting") {
    label = "Reconnecting";
    dotClass = "bg-warning animate-pulse";
    badgeClass =
      "bg-warning-container text-on-warning-container border-warning/30 dark:bg-warning/20 dark:text-amber-200 dark:border-warning/40";
    title = serial.error || `Reconnecting to ${serial.port}...`;
  } else {
    label = "USB Disconnected";
    title = serial.error || `Port ${serial.port} disconnected. Plug in ESP32 via USB.`;
  }

  return (
    <span
      role="status"
      aria-live="polite"
      title={title}
      data-testid="usb-serial-badge"
      className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 font-mono text-mono-sm border ${badgeClass}`}
    >
      <span className={`inline-block h-2 w-2 rounded-full ${dotClass}`} aria-hidden="true" />
      <span className="material-symbols-outlined text-[14px]" aria-hidden="true">
        usb
      </span>
      <span>{label}</span>
    </span>
  );
}
