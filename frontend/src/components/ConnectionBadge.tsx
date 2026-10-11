import type { WSStatus } from "../hooks/useWebSocket";

const STATUS_META: Record<WSStatus, { label: string; dotClass: string; badgeClass: string }> = {
  connecting: {
    label: "Connecting...",
    dotClass: "bg-amber-500 animate-pulse",
    badgeClass: "bg-amber-50 text-amber-800 border-amber-200 dark:bg-amber-950/40 dark:text-amber-300 dark:border-amber-800/60",
  },
  open: {
    label: "Telemetry Live",
    dotClass: "bg-emerald-600 dark:bg-emerald-400",
    badgeClass: "bg-emerald-50 text-emerald-800 border-emerald-200 dark:bg-emerald-950/40 dark:text-emerald-300 dark:border-emerald-800/60",
  },
  closed: {
    label: "Disconnected",
    dotClass: "bg-warm-400",
    badgeClass: "bg-warm-100 text-warm-500 border-warm-300 dark:bg-[#1a231e] dark:text-warm-400 dark:border-[#2f3c34]",
  },
  error: {
    label: "Connection error",
    dotClass: "bg-red-600",
    badgeClass: "bg-red-50 text-red-800 border-red-200 dark:bg-red-950/40 dark:text-red-300 dark:border-red-800/60",
  },
};

export function ConnectionBadge({ status }: { status: WSStatus }) {
  const meta = STATUS_META[status];
  return (
    <span
      role="status"
      aria-live="polite"
      className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 font-mono text-[11px] font-medium border shadow-xs ${meta.badgeClass}`}
    >
      <span className={`inline-block h-1.5 w-1.5 rounded-full ${meta.dotClass}`} aria-hidden="true" />
      <span>{meta.label}</span>
    </span>
  );
}
