import { useQueryClient } from "@tanstack/react-query";
import { useCallback } from "react";
import { useWebSocket, type WSStatus } from "./useWebSocket";
import type { Actuator, Alert, Reading, WSEvent } from "../types/api";
import { getApiBaseUrl } from "../api/client";

const FALLBACK_WS = "ws://localhost:8000/ws";

export function getWsUrl(token: string): string {
  const envWs = import.meta.env.VITE_WS_URL?.trim();
  let base = envWs;
  if (!base) {
    const apiBase = getApiBaseUrl();
    if (apiBase.startsWith("http://") || apiBase.startsWith("https://")) {
      const wsProtocol = apiBase.startsWith("https://") ? "wss://" : "ws://";
      const hostAndPath = apiBase.replace(/^https?:\/\//, "");
      base = `${wsProtocol}${hostAndPath}/ws`;
    } else if (typeof window !== "undefined") {
      const isSecure = window.location.protocol === "https:";
      const isLocalhost =
        window.location.hostname === "localhost" ||
        window.location.hostname === "127.0.0.1" ||
        window.location.hostname === "[::1]";
      if (isLocalhost) {
        base = FALLBACK_WS;
      } else {
        base = `${isSecure ? "wss:" : "ws:"}//${window.location.host}/ws`;
      }
    } else {
      base = FALLBACK_WS;
    }
  }
  return `${base}?token=${encodeURIComponent(token)}`;
}

/**
 * Subscribe to the backend WebSocket and update the React Query cache
 * as events arrive:
 *  - `reading` events are prepended to `["readings", "latest"]` and
 *    `["readings", "list"]` queries.
 *  - `alert` events are prepended to `["alerts"]`.
 *  - `actuator` events update `["actuators"]`.
 */
export function useGreenhouseSocket(token: string): { status: WSStatus } {
  const queryClient = useQueryClient();

  const handler = useCallback(
    (event: WSEvent) => {
      if (event.type === "reading") {
        const reading: Reading = event.data;
        // Update latest-per-type cache.
        queryClient.setQueryData<Reading[]>(["readings", "latest"], (prev) => {
          if (!prev) return [reading];
          const filtered = prev.filter((r) => r.type !== reading.type);
          return [...filtered, reading];
        });
        // Real-time graph synchronization: append incoming reading to active history queries
        (["1h", "24h", "7d"] as const).forEach((range) => {
          queryClient.setQueryData<Reading[]>(["readings", "history", range], (prev) => {
            if (!prev) return prev;
            // Prevent duplicate records by ID or identical timestamp + type
            if (
              prev.some(
                (r) =>
                  r.id === reading.id ||
                  (r.type === reading.type && r.timestamp === reading.timestamp),
              )
            ) {
              return prev;
            }
            return [...prev, reading];
          });
        });
        // Invalidate history queries so they stay marked fresh
        queryClient.invalidateQueries({
          queryKey: ["readings", "history"],
          refetchType: "none",
        });
      } else if (event.type === "alert") {
        const alert: Alert = event.data;
        queryClient.setQueryData<Alert[]>(["alerts"], (prev) =>
          prev ? [alert, ...prev].slice(0, 50) : [alert],
        );
      } else if (event.type === "actuator") {
        const actuator: Actuator = event.data;
        queryClient.setQueryData<Actuator[]>(["actuators"], (prev) => {
          if (!prev) return [actuator];
          return prev.map((a) => (a.id === actuator.id ? actuator : a));
        });
      } else if (event.type === "serial_status") {
        queryClient.setQueryData(["serial", "status"], event.data);
      }
    },
    [queryClient],
  );

  const { status } = useWebSocket<WSEvent>(getWsUrl(token), { onMessage: handler });
  return { status };
}
