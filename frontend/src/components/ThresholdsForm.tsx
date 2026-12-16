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
      className="grid grid-cols-1 items-end gap-3 rounded-lg border border-light-border dark:border-dark-border bg-light-surface-section dark:bg-dark-surface-section p-3.5 md:grid-cols-[2fr_repeat(2,1fr)_auto]"
    >
      <div>
        <div className="font-headline text-label-lg text-light-on-surface dark:text-dark-on-surface">
          {SENSOR_LABELS[sensorType]}
        </div>
        {threshold && (
          <div className="font-mono text-mono-sm text-light-text-secondary dark:text-dark-text-secondary mt-0.5 tabular-nums">
            Active Envelope:{" "}
            <span className="text-light-primary dark:text-dark-primary font-semibold">
              {threshold.min_value} – {threshold.max_value} {unit}
            </span>
          </div>
        )}
      </div>

      <label className="block font-label text-label-sm text-light-on-surface dark:text-dark-on-surface">
        Min ({unit || "bin"})
        <input
          type="number"
          step="any"
          disabled={!canEdit}
          aria-label={`Minimum ${SENSOR_LABELS[sensorType]}`}
          value={state.min}
          onChange={(e) => setState((s) => ({ ...s, min: e.target.value, error: undefined }))}
          className="mt-1 w-full rounded border border-light-border dark:border-dark-border bg-light-surface dark:bg-dark-background px-2.5 py-1.5 font-mono text-mono-md text-light-on-surface dark:text-dark-on-surface tabular-nums disabled:opacity-50 focus:border-light-primary focus:outline-none focus:ring-1 focus:ring-light-primary"
        />
      </label>

      <label className="block font-label text-label-sm text-light-on-surface dark:text-dark-on-surface">
        Max ({unit || "bin"})
        <input
          type="number"
          step="any"
          disabled={!canEdit}
          aria-label={`Maximum ${SENSOR_LABELS[sensorType]}`}
          value={state.max}
          onChange={(e) => setState((s) => ({ ...s, max: e.target.value, error: undefined }))}
          className="mt-1 w-full rounded border border-light-border dark:border-dark-border bg-light-surface dark:bg-dark-background px-2.5 py-1.5 font-mono text-mono-md text-light-on-surface dark:text-dark-on-surface tabular-nums disabled:opacity-50 focus:border-light-primary focus:outline-none focus:ring-1 focus:ring-light-primary"
        />
      </label>

      <Button
        type="submit"
        variant="primary"
        loading={mutation.isPending}
        disabled={!canEdit}
        aria-label={`Save threshold for ${SENSOR_LABELS[sensorType]}`}
        className="h-[34px] px-4"
      >
        Save
      </Button>

      {!canEdit && (
        <p className="md:col-span-4 font-mono text-mono-sm text-light-text-secondary dark:text-dark-text-secondary">
          Viewers can't change thresholds.
        </p>
      )}
      {state.error && (
        <p role="alert" className="md:col-span-4 font-mono text-mono-sm text-critical">
          {state.error}
        </p>
      )}
      {state.feedback === "saved" && !state.error && (
        <p className="md:col-span-4 font-mono text-mono-sm font-semibold text-success dark:text-dark-primary">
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
    <Card
      title="Sensor Envelope & Alert Thresholds"
      subtitle="Configure warning/critical min-max bounds evaluated against incoming sensor telemetry."
    >
      {isLoading && (
        <div className="flex h-32 items-center justify-center font-mono text-mono-sm text-light-text-secondary">
          Loading thresholds...
        </div>
      )}
      {isError && (
        <div className="rounded border border-critical/30 bg-critical-container text-on-critical-container p-3 text-body-sm font-body">
          Could not load thresholds.
        </div>
      )}
      {!isLoading && !isError && (
        <div className="space-y-2.5">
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
