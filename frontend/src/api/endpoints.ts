import { apiRequest } from "./client";
import type {
  Actuator,
  ActuatorId,
  ActuatorStateValue,
  Alert,
  HealthStatus,
  LoginResponse,
  Reading,
  RegisterPayload,
  RegisterResponse,
  SensorType,
  Threshold,
  UserProfile,
} from "../types/api";

export const api = {
  health: (signal?: AbortSignal) => apiRequest<HealthStatus>("/api/health", { signal }),

  login: (username: string, password: string) =>
    apiRequest<LoginResponse>("/api/auth/login", {
      method: "POST",
      body: { username, password },
    }),

  register: (payload: RegisterPayload) =>
    apiRequest<RegisterResponse>("/api/auth/register", {
      method: "POST",
      body: payload,
    }),

  me: (signal?: AbortSignal) => apiRequest<UserProfile>("/api/auth/me", { signal }),

  rotateApiKey: () => apiRequest<UserProfile>("/api/auth/rotate-key", { method: "POST" }),

  latestReadings: (signal?: AbortSignal) =>
    apiRequest<Reading[]>("/api/readings/latest", { signal }),

  listReadings: (
    params: { type?: SensorType; from?: string; to?: string; limit?: number } = {},
    signal?: AbortSignal,
  ) => {
    const search = new URLSearchParams();
    if (params.type) search.set("type", params.type);
    if (params.from) search.set("from", params.from);
    if (params.to) search.set("to", params.to);
    if (params.limit !== undefined) search.set("limit", String(params.limit));
    const qs = search.toString();
    return apiRequest<Reading[]>(`/api/readings${qs ? `?${qs}` : ""}`, { signal });
  },

  listThresholds: (signal?: AbortSignal) => apiRequest<Threshold[]>("/api/thresholds", { signal }),

  updateThreshold: (sensorType: SensorType, payload: { min_value: number; max_value: number }) =>
    apiRequest<Threshold>(`/api/thresholds/${sensorType}`, {
      method: "PUT",
      body: payload,
    }),

  listAlerts: (limit = 50, signal?: AbortSignal) =>
    apiRequest<Alert[]>(`/api/alerts?limit=${limit}`, { signal }),

  listActuators: (signal?: AbortSignal) => apiRequest<Actuator[]>("/api/actuators", { signal }),

  setActuatorState: (actuatorId: ActuatorId, state: ActuatorStateValue) =>
    apiRequest<Actuator>(`/api/actuators/${actuatorId}/state`, {
      method: "POST",
      body: { state },
    }),

  /* Agriculture API */
  listCrops: (signal?: AbortSignal) => 
    apiRequest<import("../types/api").CropProfile[]>("/api/crops", { signal }),

  getCropConfig: (fieldId = "default", signal?: AbortSignal) => 
    apiRequest<import("../types/api").CropConfig>(`/api/crops/config?field_id=${fieldId}`, { signal }),

  updateCropConfig: (fieldId: string, payload: { crop_id: import("../types/api").CropId; latitude: number; longitude: number; location_name: string; growth_stage: string }) => 
    apiRequest<import("../types/api").CropConfig>(`/api/crops/config?field_id=${fieldId}&crop_id=${payload.crop_id}&latitude=${payload.latitude}&longitude=${payload.longitude}&location_name=${encodeURIComponent(payload.location_name)}&growth_stage=${encodeURIComponent(payload.growth_stage)}`, {
      method: "PUT",
    }),

  getWeatherCurrent: (lat: number, lon: number, signal?: AbortSignal) =>
    apiRequest<import("../types/api").WeatherCurrent>(`/api/weather/current?lat=${lat}&lon=${lon}`, { signal }),

  getWeatherForecast: (lat: number, lon: number, days = 7, signal?: AbortSignal) =>
    apiRequest<import("../types/api").WeatherForecastHour[]>(`/api/weather/forecast?lat=${lat}&lon=${lon}&days=${days}`, { signal }),

  getCropRisk: (cropId: string, fieldId = "default", signal?: AbortSignal) =>
    apiRequest<import("../types/api").CropRiskSummary>(`/api/risk/${cropId}?field_id=${fieldId}`, { signal }),

  getCropRiskForecast: (cropId: string, fieldId = "default", hours = 72, signal?: AbortSignal) =>
    apiRequest<import("../types/api").CropRiskSummary[]>(`/api/risk/${cropId}/forecast?field_id=${fieldId}&hours=${hours}`, { signal }),
};
