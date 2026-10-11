import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { useAuth } from "../auth/AuthContext";
import { api } from "../api/endpoints";
import {
  type SensorType,
  type Threshold,
  SENSOR_LABELS,
  SENSOR_TYPES,
  SENSOR_UNITS,
} from "../types/api";
import { Button } from "./ui/Button";
import { Card } from "./ui/Card";

interface FormState {
  min: string;
  max: string;
  error?: string;
  feedback?: "saved" | "saving";
}

function validateThreshold(minStr: string, maxStr: string): { min: number; max: number } | string {
  const min = Number(minStr);
  const max = Number(maxStr);
  if (!Number.isFinite(min) || !Number.isFinite(max)) {
    return "Both values must be numbers.";
  }
  if (min >= max) {
    return "Minimum must be strictly less than maximum.";
  }
  return { min, max };
}

function ThresholdRow({
  sensorType,
  threshold,
  initialMin,
  initialMax,
}: {
  sensorType: SensorType;
  threshold?: Threshold;
  initialMin: number;
  initialMax: number;
}) {
  const { role } = useAuth();
  const canEdit = role === "operator";
  const queryClient = useQueryClient();
  const [state, setState] = useState<FormState>({
    min: String(initialMin),
    max: String(initialMax),
  });

  const mutation = useMutation({
    mutationFn: (payload: { min_value: number; max_value: number }) =>
      api.updateThreshold(sensorType, payload),
    onMutate: () => setState((s) => ({ ...s, feedback: "saving", error: undefined })),
    onSuccess: (updated) => {
      queryClient.setQueryData<Threshold[]>(["thresholds"], (prev) => {
        if (!prev) return [updated];
        return prev.map((t) => (t.type === sensorType ? updated : t));
      });
      setState((s) => ({ ...s, feedback: "saved" }));
    },
    onError: (err) =>
      setState((s) => ({
        ...s,
        feedback: undefined,
        error: err instanceof Error ? err.message : "Update failed.",
      })),
  });

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    if (!canEdit) return;
    const validation = validateThreshold(state.min, state.max);
    if (typeof validation === "string") {
      setState((s) => ({ ...s, error: validation, feedback: undefined }));
      return;
    }
    mutation.mutate({ min_value: validation.min, max_value: validation.max });
  }

  const unit = SENSOR_UNITS[sensorType];

  return (
    <form
      onSubmit={onSubmit}
      data-testid={`threshold-form-${sensorType}`}
      className="grid grid-cols-1 items-end gap-3 rounded-md border border-warm-300 dark:border-[#27322a] bg-warm-50 dark:bg-[#121914] p-3 hover:border-forest-500/40 transition-colors md:grid-cols-[2fr_repeat(2,1fr)_auto]"
    >
      <div>
        <div className="font-headline text-xs font-semibold text-forest-900 dark:text-warm-100">
          {SENSOR_LABELS[sensorType]}
        </div>
        {threshold && (
          <div className="font-mono text-[10px] text-on-surface-variant mt-0.5">
            Active Envelope:{" "}
            <span className="text-forest-700 dark:text-forest-400 font-medium">
              {threshold.min_value} – {threshold.max_value} {unit}
            </span>
          </div>
        )}
      </div>
      <label className="block text-xs font-medium text-on-surface">
        Min ({unit})
        <input
          type="number"
          step="any"
          disabled={!canEdit}
          aria-label={`Minimum ${SENSOR_LABELS[sensorType]}`}
          value={state.min}
          onChange={(e) => setState((s) => ({ ...s, min: e.target.value, error: undefined }))}
          className="mt-1 w-full rounded-md border border-warm-300 dark:border-[#2f3c34] bg-white dark:bg-[#161e19] px-2.5 py-1 text-xs font-mono text-on-surface shadow-xs disabled:opacity-50 focus:border-forest-600 focus:outline-none"
        />
      </label>
      <label className="block text-xs font-medium text-on-surface">
        Max ({unit})
        <input
          type="number"
          step="any"
          disabled={!canEdit}
          aria-label={`Maximum ${SENSOR_LABELS[sensorType]}`}
          value={state.max}
          onChange={(e) => setState((s) => ({ ...s, max: e.target.value, error: undefined }))}
          className="mt-1 w-full rounded-md border border-warm-300 dark:border-[#2f3c34] bg-white dark:bg-[#161e19] px-2.5 py-1 text-xs font-mono text-on-surface shadow-xs disabled:opacity-50 focus:border-forest-600 focus:outline-none"
        />
      </label>
      <Button
        type="submit"
        variant="primary"
        loading={mutation.isPending}
        disabled={!canEdit}
        aria-label={`Save threshold for ${SENSOR_LABELS[sensorType]}`}
        className="px-3 py-1 text-xs font-mono"
      >
        Save
      </Button>
      {!canEdit && (
        <p className="md:col-span-4 text-xs font-mono text-on-surface-variant">
          Viewers can't change thresholds.
        </p>
      )}
      {state.error && (
        <p role="alert" className="md:col-span-4 text-xs font-mono text-red-600 dark:text-red-400">
          {state.error}
        </p>
      )}
      {state.feedback === "saved" && !state.error && (
        <p className="md:col-span-4 text-xs font-mono font-bold text-forest-700 dark:text-forest-400">
          Saved ✓
        </p>
      )}
    </form>
  );
}

export function ThresholdsForm() {
  const { data, isLoading, isError } = useQuery({
    queryKey: ["thresholds"],
    queryFn: ({ signal }) => api.listThresholds(signal),
    refetchOnWindowFocus: false,
    staleTime: 60_000,
  });

  return (
    <Card title="Sensor Envelope & Calibration Thresholds">
      {isLoading && (
        <div className="flex h-32 items-center justify-center font-mono text-xs text-on-surface-variant">
          <span className="inline-flex items-center gap-2">
            <span className="w-2 h-2 rounded-full bg-forest-600 animate-pulse"></span>
            Loading thresholds...
          </span>
        </div>
      )}
      {isError && (
        <div className="rounded-md border border-red-200 bg-red-50 dark:bg-red-950/40 p-3 text-xs font-mono text-red-700 dark:text-red-300">
          Could not load thresholds.
        </div>
      )}
      {!isLoading && !isError && (
        <div className="space-y-2">
          {SENSOR_TYPES.map((sensorType) => {
            const threshold = data?.find((t) => t.type === sensorType);
            return (
              <ThresholdRow
                key={sensorType}
                sensorType={sensorType}
                threshold={threshold}
                initialMin={threshold?.min_value ?? 0}
                initialMax={threshold?.max_value ?? 100}
              />
            );
          })}
        </div>
      )}
    </Card>
  );
}
