import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useAuth } from "../auth/AuthContext";
import { api } from "../api/endpoints";
import { type Actuator, type ActuatorId, ACTUATOR_IDS, ACTUATOR_LABELS } from "../types/api";
import { Button } from "./ui/Button";
import { Card } from "./ui/Card";

const ACTUATOR_ICONS: Record<ActuatorId, string> = {
  fan: "mode_fan",
  pump: "water_drop",
  light: "lightbulb",
};

function ActuatorRow({ actuator }: { actuator: Actuator }) {
  const { role } = useAuth();
  const canControl = role === "operator";
  const queryClient = useQueryClient();
  const mutation = useMutation({
    mutationFn: (next: "on" | "off") => api.setActuatorState(actuator.id, next),
    onMutate: async (next) => {
      await queryClient.cancelQueries({ queryKey: ["actuators"] });
      const previous = queryClient.getQueryData<Actuator[]>(["actuators"]);
      queryClient.setQueryData<Actuator[]>(["actuators"], (current) =>
        (current ?? []).map((a) => (a.id === actuator.id ? { ...a, state: next } : a)),
      );
      return { previous };
    },
    onError: (_err, _vars, context) => {
      if (context?.previous) {
        queryClient.setQueryData(["actuators"], context.previous);
      }
    },
    onSettled: () => {
      queryClient.invalidateQueries({ queryKey: ["actuators"] });
    },
  });

  const isOn = actuator.state === "on";
  return (
    <div
      data-testid={`actuator-row-${actuator.id}`}
      className="flex items-center justify-between gap-3 rounded-lg border border-light-border dark:border-dark-border bg-light-surface-section dark:bg-dark-surface-section p-3.5 transition-colors"
    >
      <div className="flex items-center gap-3 min-w-0">
        <div
          className={`w-10 h-10 rounded flex items-center justify-center border shrink-0 ${
            isOn
              ? "bg-success-container border-success/30 text-on-success-container"
              : "bg-light-surface dark:bg-dark-surface border-light-border dark:border-dark-border text-light-text-secondary dark:text-dark-text-secondary"
          }`}
        >
          <span className="material-symbols-outlined text-[20px]" aria-hidden="true">
            {ACTUATOR_ICONS[actuator.id]}
          </span>
        </div>
        <div className="min-w-0">
          <div className="font-headline text-label-lg text-light-on-surface dark:text-dark-on-surface truncate">
            {ACTUATOR_LABELS[actuator.id]}
          </div>
          <div
            className={`font-mono text-mono-sm uppercase tracking-wider flex items-center gap-1.5 mt-0.5 ${
              isOn
                ? "text-success dark:text-dark-primary font-semibold"
                : "text-light-text-secondary dark:text-dark-text-secondary"
            }`}
            data-testid={`actuator-state-${actuator.id}`}
          >
            <span
              className={`w-2 h-2 rounded-full ${
                isOn ? "bg-success" : "bg-light-outline dark:bg-dark-outline"
              }`}
              aria-hidden="true"
            />
            <span>{isOn ? "Active · ON" : "Standby · OFF"}</span>
          </div>
        </div>
      </div>

      <div className="shrink-0">
        {canControl ? (
          <Button
            variant={isOn ? "secondary" : "primary"}
            loading={mutation.isPending}
            onClick={() => mutation.mutate(isOn ? "off" : "on")}
            aria-label={`Turn ${isOn ? "off" : "on"} ${ACTUATOR_LABELS[actuator.id]}`}
          >
            {isOn ? "Turn Off" : "Turn On"}
          </Button>
        ) : (
          <span className="font-mono text-mono-sm text-light-text-secondary dark:text-dark-text-secondary italic">
            Read-only
          </span>
        )}
      </div>
    </div>
  );
}

export function Actuators() {
  const { role } = useAuth();
  const canControl = role === "operator";
  const { data, isLoading, isError } = useQuery({
    queryKey: ["actuators"],
    queryFn: ({ signal }) => api.listActuators(signal),
    refetchInterval: 5_000,
  });

  const actuatorsById = new Map<ActuatorId, Actuator>();
  for (const a of data ?? []) {
    actuatorsById.set(a.id, a);
  }

  return (
    <Card
      title="Environmental Actuator Controls"
      subtitle="Manual relay control for connected fan, pump, and lighting equipment."
    >
      {!canControl && (
        <p className="mb-3 rounded bg-warning-container text-on-warning-container border border-warning/30 px-3 py-2 text-body-sm font-body">
          Viewers have read-only access. Operator credentials are required to toggle equipment.
        </p>
      )}
      {isLoading && (
        <div className="flex h-32 items-center justify-center font-mono text-mono-sm text-light-text-secondary">
          Loading actuators...
        </div>
      )}
      {isError && (
        <div className="rounded border border-critical/30 bg-critical-container text-on-critical-container p-3 text-body-sm font-body">
          Could not load actuators.
        </div>
      )}
      {!isLoading && !isError && (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-gutter-md">
          {ACTUATOR_IDS.map((id) => {
            const actuator = actuatorsById.get(id) ?? {
              id,
              name: ACTUATOR_LABELS[id],
              state: "off" as const,
              updated_at: new Date().toISOString(),
            };
            return <ActuatorRow key={id} actuator={actuator} />;
          })}
        </div>
      )}
    </Card>
  );
}
