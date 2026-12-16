/**
 * Parse backend UTC timestamps reliably whether they include a `Z`/offset or not.
 */
export function parseUtcDate(timestamp: string): Date {
  if (!timestamp) return new Date(NaN);
  const normalized = timestamp.replace(" ", "T");
  const withTz =
    normalized.endsWith("Z") || /[+-]\d{2}(:\d{2})?$/.test(normalized)
      ? normalized
      : `${normalized}Z`;
  return new Date(withTz);
}

/**
 * Render a human-friendly relative timestamp (e.g. `12s ago`, `4m ago`).
 */
export function formatRelativeTime(timestamp: string | null | undefined): string {
  if (!timestamp) return "unknown";
  const d = parseUtcDate(timestamp);
  const ms = Date.now() - d.getTime();
  if (isNaN(ms)) return "unknown";
  if (ms < 0) return "just now";
  const seconds = Math.floor(ms / 1000);
  if (seconds < 5) return "just now";
  if (seconds < 60) return `${seconds}s ago`;
  const minutes = Math.floor(seconds / 60);
  if (minutes < 60) return `${minutes}m ago`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `${hours}h ago`;
  return d.toLocaleString();
}

/**
 * Render a compact date + time stamp following the AgroPredict typographic style.
 */
export function formatShortTimestamp(timestamp: string | null | undefined): string {
  if (!timestamp) return "—";
  const d = parseUtcDate(timestamp);
  if (isNaN(d.getTime())) return "—";
  return d.toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
}
