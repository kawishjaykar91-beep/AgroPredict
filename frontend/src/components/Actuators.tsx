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
      className="flex items-center justify-between rounded-md border border-warm-300 dark:border-[#27322a] bg-warm-50 dark:bg-[#121914] p-3 transition-colors hover:border-forest-500/40"
    >
      <div className="flex items-center gap-3">
        <div
          className={`w-9 h-9 rounded-md flex items-center justify-center border ${
            isOn
              ? "bg-emerald-50 border-emerald-200 text-emerald-800 dark:bg-emerald-950/40 dark:border-emerald-800/60 dark:text-emerald-300 shadow-xs"
              : "bg-warm-100 border-warm-300 text-on-surface-variant dark:bg-[#1a231e] dark:border-[#2b382f]"
          }`}
        >
          <span className="material-symbols-outlined text-[19px]" aria-hidden="true">
            {ACTUATOR_ICONS[actuator.id]}
          </span>
        </div>
        <div>
          <div className="font-headline text-xs font-semibold text-forest-900 dark:text-warm-100">
            {ACTUATOR_LABELS[actuator.id]}
          </div>
          <div
            className={`font-mono text-[10px] uppercase tracking-wider flex items-center gap-1.5 mt-0.5 ${
              isOn ? "text-emerald-700 dark:text-emerald-400 font-semibold" : "text-on-surface-variant"
            }`}
            data-testid={`actuator-state-${actuator.id}`}
          >
            <span
              className={`w-1.5 h-1.5 rounded-full ${
                isOn ? "bg-emerald-600" : "bg-warm-400"
              }`}
            />
            <span>{isOn ? "Active · ON" : "Standby · OFF"}</span>
          </div>
        </div>
      </div>

      <div className="flex items-center gap-2">
        {canControl ? (
          <Button
            variant={isOn ? "secondary" : "primary"}
            loading={mutation.isPending}
            onClick={() => mutation.mutate(isOn ? "off" : "on")}
            aria-label={`Turn ${isOn ? "off" : "on"} ${ACTUATOR_LABELS[actuator.id]}`}
            className="px-3 py-1 text-xs font-mono"
          >
            {isOn ? "Turn Off" : "Turn On"}
          </Button>
        ) : (
          <span className="text-[11px] font-mono text-on-surface-variant italic">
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
    <Card title="Environmental Actuator Controls">
      {!canControl && (
        <p className="mb-3 rounded-md bg-warm-100 dark:bg-[#1a231e] border border-warm-300 dark:border-[#2b382f] p-2 text-xs font-mono text-on-surface-variant">
          Viewers have read-only access. Operator credentials are required to toggle equipment.
        </p>
      )}
      {isLoading && (
        <div className="flex h-32 items-center justify-center font-mono text-xs text-on-surface-variant">
          <span className="inline-flex items-center gap-2">
            <span className="w-2 h-2 rounded-full bg-forest-600 animate-pulse"></span>
            Loading actuators...
          </span>
        </div>
      )}
      {isError && (
        <div className="rounded-md border border-red-200 bg-red-50 dark:bg-red-950/40 p-3 text-xs font-mono text-red-700 dark:text-red-300">
          Could not load actuators.
        </div>
      )}
      {!isLoading && !isError && (
        <div className="space-y-2.5">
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
