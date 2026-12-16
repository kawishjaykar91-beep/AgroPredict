import type { WSStatus } from "../hooks/useWebSocket";

const STATUS_META: Record<WSStatus, { label: string; dotClass: string; badgeClass: string }> = {
  connecting: {
    label: "Connecting...",
    dotClass: "bg-warning animate-pulse",
    badgeClass:
      "bg-warning-container text-on-warning-container border-warning/30 dark:bg-warning/20 dark:text-amber-200 dark:border-warning/40",
  },
  open: {
    label: "Telemetry Live",
    dotClass: "bg-success",
    badgeClass:
      "bg-success-container text-on-success-container border-success/30 dark:bg-success/20 dark:text-emerald-200 dark:border-success/40",
  },
  closed: {
    label: "Disconnected",
    dotClass: "bg-light-outline dark:bg-dark-outline",
    badgeClass:
      "bg-light-surface-section text-light-text-secondary border-light-border dark:bg-dark-surface-section dark:text-dark-text-secondary dark:border-dark-border",
  },
  error: {
    label: "Connection error",
    dotClass: "bg-critical",
    badgeClass:
      "bg-critical-container text-on-critical-container border-critical/30 dark:bg-critical/20 dark:text-red-200 dark:border-critical/40",
  },
};

export function ConnectionBadge({ status }: { status: WSStatus }) {
  const meta = STATUS_META[status];
  return (
    <span
      role="status"
      aria-live="polite"
      className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 font-mono text-mono-sm border ${meta.badgeClass}`}
    >
      <span className={`inline-block h-2 w-2 rounded-full ${meta.dotClass}`} aria-hidden="true" />
      <span>{meta.label}</span>
    </span>
  );
}
