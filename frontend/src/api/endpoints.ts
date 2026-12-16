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
  SerialStatus,
  Threshold,
  UserProfile,
} from "../types/api";

export const api = {
  health: (signal?: AbortSignal) => apiRequest<HealthStatus>("/api/health", { signal }),

  serialStatus: (signal?: AbortSignal) => apiRequest<SerialStatus>("/api/serial/status", { signal }),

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

  getCropRisk: ((cropId: string, fieldId = "default", arg3?: AbortSignal | string, arg4?: AbortSignal) => {
    let stage: string | undefined;
    let sig: AbortSignal | undefined;
    if (typeof arg3 === "string") {
      stage = arg3;
      sig = arg4;
    } else {
      sig = arg3;
    }
    const url = stage
      ? `/api/risk/${cropId}?field_id=${fieldId}&growth_stage=${encodeURIComponent(stage)}`
      : `/api/risk/${cropId}?field_id=${fieldId}`;
    return apiRequest<import("../types/api").CropRiskSummary>(url, { signal: sig });
  }) as {
    (cropId: string, fieldId?: string, signal?: AbortSignal): Promise<import("../types/api").CropRiskSummary>;
    (cropId: string, fieldId: string, growthStage: string, signal?: AbortSignal): Promise<import("../types/api").CropRiskSummary>;
  },

  getCropRiskForecast: ((cropId: string, fieldId = "default", hours = 72, arg4?: AbortSignal | string, arg5?: AbortSignal) => {
    let stage: string | undefined;
    let sig: AbortSignal | undefined;
    if (typeof arg4 === "string") {
      stage = arg4;
      sig = arg5;
    } else {
      sig = arg4;
    }
    const url = stage
      ? `/api/risk/${cropId}/forecast?field_id=${fieldId}&hours=${hours}&growth_stage=${encodeURIComponent(stage)}`
      : `/api/risk/${cropId}/forecast?field_id=${fieldId}&hours=${hours}`;
    return apiRequest<import("../types/api").CropRiskSummary[]>(url, { signal: sig });
  }) as {
    (cropId: string, fieldId?: string, hours?: number, signal?: AbortSignal): Promise<import("../types/api").CropRiskSummary[]>;
    (cropId: string, fieldId: string, hours: number, growthStage: string, signal?: AbortSignal): Promise<import("../types/api").CropRiskSummary[]>;
  },

  getIrrigationAdvisory: (cropId?: string, growthStage?: string, fieldId = "default", signal?: AbortSignal) => {
    const search = new URLSearchParams();
    search.set("field_id", fieldId);
    if (cropId) search.set("crop_id", cropId);
    if (growthStage) search.set("growth_stage", growthStage);
    return apiRequest<import("../types/api").IrrigationAdvisory>(`/api/irrigation/advisory?${search.toString()}`, { signal });
  },

  /* Disease Management API */
  getDiseaseManagement: (cropId: string, signal?: AbortSignal) =>
    apiRequest<import("../types/api").DiseaseManagement[]>(`/api/diseases/${cropId}/management`, { signal }),

  /* AI Insights & Chatbot API */
  getAiStatus: (signal?: AbortSignal) =>
    apiRequest<import("../types/api").AiProviderStatus>("/api/ai/status", { signal }),

  generateAiInsights: (payload: {
    crop_id?: import("../types/api").CropId;
    growth_stage?: string;
    field_id?: string;
    focus?: import("../types/api").AiInsightsFocus;
    model?: import("../types/api").ApprovedGeminiModel;
  }) =>
    apiRequest<import("../types/api").AiInsightsResponse>("/api/ai/insights", {
      method: "POST",
      body: payload,
    }),

  listAiInsightsHistory: (limit = 5, signal?: AbortSignal) =>
    apiRequest<import("../types/api").AiInsightsResponse[]>(`/api/ai/insights/history?limit=${limit}`, { signal }),

  listAiConversations: (limit = 30, signal?: AbortSignal) =>
    apiRequest<import("../types/api").AiConversation[]>(`/api/ai/conversations?limit=${limit}`, { signal }),

  createAiConversation: (payload: {
    title?: string;
    crop_id: import("../types/api").CropId;
    growth_stage: string;
    field_id?: string;
  }) =>
    apiRequest<import("../types/api").AiConversation>("/api/ai/conversations", {
      method: "POST",
      body: payload,
    }),

  getAiConversation: (conversationId: number, signal?: AbortSignal) =>
    apiRequest<import("../types/api").AiConversationDetail>(`/api/ai/conversations/${conversationId}`, { signal }),

  deleteAiConversation: (conversationId: number) =>
    apiRequest<void>(`/api/ai/conversations/${conversationId}`, {
      method: "DELETE",
    }),

  sendAiChatMessage: (
    conversationId: number,
    payload: {
      message: string;
      model?: import("../types/api").ApprovedGeminiModel;
      crop_id?: import("../types/api").CropId;
      growth_stage?: string;
      from_date?: string;
      to_date?: string;
    },
  ) =>
    apiRequest<import("../types/api").AiChatTurnResponse>(`/api/ai/conversations/${conversationId}/messages`, {
      method: "POST",
      body: payload,
    }),
};
