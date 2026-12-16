/**
 * Types mirror the backend Pydantic schemas. Keep these in sync with
 * `backend/src/greenhouse/schemas.py`.
 */

export type SensorType =
  | "air_temperature_c"
  | "pressure_hpa"
  | "illuminance_lux"
  | "soil_moisture_pct"
  | "rain_detected"
  | "water_level_pct"
  | "rainfall_mm"
  | "rain_raw"
  | "water_level_raw";

export type ActuatorId = "fan" | "pump" | "light";

export type ActuatorStateValue = "on" | "off";

export type Severity = "warning" | "critical";

export const SENSOR_TYPES: readonly SensorType[] = [
  "air_temperature_c",
  "pressure_hpa",
  "illuminance_lux",
  "soil_moisture_pct",
  "rain_detected",
  "water_level_pct",
  "rainfall_mm",
  "rain_raw",
  "water_level_raw",
] as const;

export const ACTUATOR_IDS: readonly ActuatorId[] = ["fan", "pump", "light"] as const;

export interface Reading {
  id: number;
  sensor_id: string;
  type: SensorType;
  value: number;
  unit: string;
  timestamp: string; // ISO 8601 (observation/measurement time)
  created_at: string; // ISO 8601 (backend record time)
  retrieved_at?: string | null; // ISO 8601 (external fetch time, if applicable)

  // Provenance fields
  source: string;
  kind: string;
  quality: string;
  is_simulated: boolean;
  owner_id?: number | null;
}

export interface Threshold {
  type: SensorType;
  min_value: number;
  max_value: number;
  updated_at: string; // ISO 8601
}

export interface Alert {
  id: number;
  type: SensorType;
  value: number;
  threshold_min: number;
  threshold_max: number;
  severity: Severity;
  message: string;
  created_at: string; // ISO 8601
}

export interface Actuator {
  id: ActuatorId;
  name: string;
  state: ActuatorStateValue;
  updated_at: string; // ISO 8601
}

export interface SerialStatus {
  enabled: boolean;
  port: string;
  baud_rate: number;
  connected: boolean;
  status: "connected" | "disconnected" | "port_busy" | "reconnecting" | "disabled";
  error: string | null;
  last_reading_time: string | null;
  readings_count: number;
}

export interface HealthStatus {
  status: "ok";
  version: string;
  uptime_seconds: number;
  serial?: SerialStatus | null;
}

export type Role = "viewer" | "operator";

export interface LoginResponse {
  access_token: string;
  token_type: "bearer";
  role: Role;
  username: string;
  api_key?: string | null;
}

export interface RegisterPayload {
  username: string;
  password: string;
  full_name?: string;
  email?: string;
}

export interface RegisterResponse {
  id: number;
  username: string;
  role: Role;
  full_name?: string | null;
  email?: string | null;
  api_key?: string | null;
  created_at: string;
  message: string;
}

export interface UserProfile {
  id: number;
  username: string;
  role: Role;
  full_name?: string | null;
  email?: string | null;
  api_key?: string | null;
  created_at: string;
}

/* WebSocket event envelopes */

export interface ReadingEvent {
  type: "reading";
  data: Reading;
}

export interface AlertEvent {
  type: "alert";
  data: Alert;
}

export interface ActuatorEvent {
  type: "actuator";
  data: Actuator;
}

export interface SerialStatusEvent {
  type: "serial_status";
  data: SerialStatus;
}

export type WSEvent = ReadingEvent | AlertEvent | ActuatorEvent | SerialStatusEvent;

/* Display helpers */

export const SENSOR_LABELS: Record<SensorType, string> = {
  air_temperature_c: "Air Temperature",
  pressure_hpa: "Air Pressure",
  illuminance_lux: "Illuminance",
  soil_moisture_pct: "Soil Moisture (Capacitive %)",
  rain_detected: "Surface Wetness Detected",
  water_level_pct: "Water Level",
  rainfall_mm: "Rainfall",
  rain_raw: "Surface Wetness (HW-103 ADC)",
  water_level_raw: "Water Level (ADC)",
};

export const SENSOR_UNITS: Record<SensorType, string> = {
  air_temperature_c: "°C",
  pressure_hpa: "hPa",
  illuminance_lux: "lux",
  soil_moisture_pct: "%",
  rain_detected: "", // binary
  water_level_pct: "%",
  rainfall_mm: "mm",
  rain_raw: "ADC",
  water_level_raw: "ADC",
};

export const ACTUATOR_LABELS: Record<ActuatorId, string> = {
  fan: "Ventilation Fan",
  pump: "Irrigation Pump",
  light: "Grow Light",
};


/* Agriculture Types */

export type CropId = "rice" | "wheat" | "maize" | "sugarcane";

export interface CropProfile {
  id: CropId;
  name: string;
  scientific_name: string;
  description: string;
  growth_stages: string[];
  optimal_temp_min: number;
  optimal_temp_max: number;
  optimal_soil_moisture_min: number;
  optimal_soil_moisture_max: number;
  water_sensitive: boolean;
  diseases_monitored: string[];
}

export interface CropConfig {
  field_id: string;
  crop_id: CropId;
  latitude: number;
  longitude: number;
  location_name: string;
  growth_stage: string;
  updated_at: string; // ISO 8601
}

export type RiskLevel = "insufficient_data" | "low" | "moderate" | "high" | "very_high";

export interface RiskFactor {
  name: string;
  value: string | number | null;
  unit: string | null;
  contribution: "favorable" | "unfavorable" | "neutral";
  detail: string;
  source: string | null;
}

export interface DiseaseSolutionItem {
  title: string;
  description: string;
  cost_category: "low" | "moderate" | "high";
  expected_benefit: string;
  limitations: string;
  timing: "preventive" | "scouting_and_intervention" | "curative_support";
  suitable_stages: string[];
  reference_source: string;
}

export interface DiseaseSolutionCategories {
  low_cost: DiseaseSolutionItem[];
  organic_biological: DiseaseSolutionItem[];
  chemical: DiseaseSolutionItem[];
  advanced_professional: DiseaseSolutionItem[];
}

export interface DiseaseManagement {
  disease: string;
  crop: CropId;
  pathogen: string;
  overview: string;
  favorable_conditions: string;
  scouting_symptoms: string[];
  preventive_management: string;
  recommended_approaches: string;
  when_to_investigate: string;
  solutions: DiseaseSolutionCategories;
  uncertainty_disclosure: string;
}

export interface DiseaseRisk {
  disease: string;
  crop: CropId;
  risk_level: RiskLevel;
  confidence: "insufficient_data" | "low" | "medium" | "high";
  factors: RiskFactor[];
  limitations: string[];
  recommendation: string;
  assessed_at: string; // ISO 8601
  suitability_score?: number | null; // 0-100%
  management?: DiseaseManagement | null;

  // Forecast fields
  horizon_hours?: number;
  forecast_time?: string;
  kind?: string;
  uncertainty_note?: string;
}

export interface DataProvenance {
  sensor_type: string;
  source: string;
  is_simulated: boolean;
  quality: string;
  timestamp: string | null;
  age_seconds: number | null;
}

export interface HistoricalTrend {
  sensor_type: string;
  trend: "rising" | "falling" | "stable" | "insufficient_evidence";
  delta: number | null;
  unit: string | null;
  detail: string;
}

export interface CropRiskSummary {
  crop: CropId;
  crop_name: string;
  assessed_at: string; // ISO 8601
  overall_risk: RiskLevel;
  diseases: DiseaseRisk[];
  irrigation_advice: string;
  water_stress: "none" | "mild" | "moderate" | "severe";
  heat_stress?: "optimal" | "mild_heat_stress" | "severe_heat_stress" | "lethal_heat_shock" | "cold_stress" | "frost_risk";
  heat_stress_detail?: string;
  vpd_kpa?: number | null;
  vpd_status?: string | null;
  vpd_detail?: string | null;
  vpd_source?: string | null;
  vpd_temp_c?: number | null;
  vpd_temp_source?: string | null;
  vpd_rh_pct?: number | null;
  vpd_rh_source?: string | null;
  microclimate_delta_c?: number | null;
  data_freshness: string;
  missing_inputs: string[];
  data_provenance: DataProvenance[];
  provenance_summary: string;
  historical_trends: HistoricalTrend[];
  scenario_assumptions: string[];

  // Forecast fields
  horizon_hours?: number;
  forecast_time?: string;
  kind?: string;
  uncertainty_note?: string;
}

export interface WeatherCurrent {
  provider: string;
  observed_at?: string | null; // ISO 8601 (observation time)
  retrieved_at: string; // ISO 8601 (fetch time)
  latitude: number;
  longitude: number;
  temperature_2m: number | null;
  relative_humidity_2m: number | null;
  precipitation: number | null;
  wind_speed_10m: number | null;
  cloud_cover: number | null;
  weather_code: number | null;
  age_seconds: number;
}

export interface WeatherForecastHour {
  time: string; // ISO 8601
  temperature_2m: number | null;
  relative_humidity_2m: number | null;
  precipitation: number | null;
  wind_speed_10m: number | null;
  cloud_cover: number | null;
  weather_code: number | null;
}

export interface DailyIrrigationForecast {
  date: string;
  et0_mm: number;
  kc: number;
  etc_mm: number;
  precipitation_mm: number;
  effective_precip_mm: number;
  net_water_demand_mm: number;
}

export interface IrrigationAdvisory {
  crop_id: string;
  crop_name: string;
  growth_stage: string;
  kc: number;
  et0_today_mm: number;
  etc_today_mm: number;
  precipitation_today_mm: number;
  net_water_demand_today_mm: number;
  forecast_et0_3day_mm: number;
  forecast_etc_3day_mm: number;
  forecast_net_water_demand_3day_mm: number;
  et0_source: string;
  soil_moisture_pct: number | null;
  soil_moisture_timestamp: string | null;
  soil_moisture_source: string;
  optimal_soil_moisture_min: number;
  optimal_soil_moisture_max: number;
  moisture_status: "optimal" | "mild_deficit" | "severe_deficit" | "saturated" | "unavailable";
  moisture_detail: string;
  irrigation_recommended: boolean;
  urgency: "none" | "low" | "medium" | "high";
  advisory_message: string;
  forecast_days: DailyIrrigationForecast[];
  citations: string;
  scientific_notes: string;
}

// ---------------------------------------------------------------------------
// AI Insights & Chatbot Types
// ---------------------------------------------------------------------------

export type ApprovedGeminiModel = "gemini-3.8-flash" | "gemini-3.5-flash-lite";

export interface AiModelUsageInfo {
  id: ApprovedGeminiModel;
  display_name: string;
  badge: string;
  intended_for: string;
  usage_today: number;
  quota_errors_today: number;
  last_quota_error_at: string | null;
  usage_note: string;
}

export interface AiProviderStatus {
  provider: string;
  model: string;
  available: boolean;
  reason: string | null;
  approved_models?: AiModelUsageInfo[];
  quota_disclaimer?: string;
}

export type AiInsightsFocus =
  | "all"
  | "environment"
  | "crop_health"
  | "forecast"
  | "water_management";

export interface AiInsightsResponse {
  status: "generated" | "unavailable" | "error";
  ai_available: boolean;
  provider: string;
  model: string;
  error: string | null;
  error_code?: string | null;
  crop_id: string;
  growth_stage: string;
  focus: AiInsightsFocus;
  generated_at: string;
  environmental_insight: string | null;
  crop_health_insight: string | null;
  forecast_insight: string | null;
  water_management_insight: string | null;
  key_takeaways: string[];
  deterministic_facts: string[];
  data_provenance_notes: string[];
  missing_or_stale_warnings: string[];
}

export interface AiConversation {
  id: number;
  title: string;
  crop_id: string;
  growth_stage: string;
  field_id: string;
  created_at: string;
  updated_at: string;
}

export interface AiChatTransparency {
  sources_used: string[];
  time_period: string;
  data_classifications: string[];
  assumptions_and_missing: string[];
  ai_available: boolean;
  ai_status: string;
  provider: string;
  model: string;
  model_display_name?: string;
  error: string | null;
  error_code?: string | null;
}

export interface AiMessage {
  id: number;
  conversation_id: number;
  role: "user" | "assistant";
  content: string;
  transparency: AiChatTransparency | null;
  created_at: string;
}

export interface AiConversationDetail {
  conversation: AiConversation;
  messages: AiMessage[];
}

export interface AiChatTurnResponse {
  conversation: AiConversation;
  user_message: AiMessage;
  assistant_message: AiMessage;
}
