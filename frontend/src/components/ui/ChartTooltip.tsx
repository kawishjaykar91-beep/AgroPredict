interface TooltipPayloadItem {
  name?: string;
  value?: number | string | null;
  color?: string;
  unit?: string;
}

/**
 * Light/Dark theme-aware custom tooltip for Recharts graphs.
 */
export function ChartTooltip({
  active,
  payload,
  label,
}: {
  active?: boolean;
  payload?: TooltipPayloadItem[];
  label?: string;
}) {
  if (!active || !payload || payload.length === 0) return null;

  return (
    <div className="rounded border border-light-border dark:border-dark-border bg-light-surface dark:bg-dark-surface px-3 py-2 shadow-sm text-body-sm font-body text-light-on-surface dark:text-dark-on-surface">
      {label && (
        <div className="font-mono text-mono-sm text-light-text-secondary dark:text-dark-text-secondary border-b border-light-border dark:border-dark-border pb-1 mb-1.5 tabular-nums">
          {label}
        </div>
      )}
      <div className="space-y-1">
        {payload.map((entry, idx) => {
          if (entry.value === null || entry.value === undefined) return null;
          const formatted =
            typeof entry.value === "number"
              ? Number.isInteger(entry.value)
                ? entry.value.toString()
                : entry.value.toFixed(1)
              : entry.value;
          return (
            <div key={idx} className="flex items-center justify-between gap-4 text-xs">
              <span className="inline-flex items-center gap-1.5 text-light-text-secondary dark:text-dark-text-secondary">
                <span
                  className="inline-block w-2 h-2 rounded-full shrink-0"
                  style={{ backgroundColor: entry.color || "#245C42" }}
                />
                <span>{entry.name}</span>
              </span>
              <span className="font-mono font-semibold tabular-nums text-light-on-surface dark:text-dark-on-surface">
                {formatted}
              </span>
            </div>
          );
        })}
      </div>
    </div>
  );
}
