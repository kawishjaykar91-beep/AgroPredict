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
  | "rainfall_mm";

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

export interface HealthStatus {
  status: "ok";
  version: string;
  uptime_seconds: number;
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

export type WSEvent = ReadingEvent | AlertEvent | ActuatorEvent;

/* Display helpers */

export const SENSOR_LABELS: Record<SensorType, string> = {
  air_temperature_c: "Air Temperature",
  pressure_hpa: "Air Pressure",
  illuminance_lux: "Illuminance",
  soil_moisture_pct: "Soil Moisture",
  rain_detected: "Rain Detected",
  water_level_pct: "Water Level",
  rainfall_mm: "Rainfall",
};

export const SENSOR_UNITS: Record<SensorType, string> = {
  air_temperature_c: "°C",
  pressure_hpa: "hPa",
  illuminance_lux: "lux",
  soil_moisture_pct: "%",
  rain_detected: "", // binary
  water_level_pct: "%",
  rainfall_mm: "mm",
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

export interface DiseaseRisk {
  disease: string;
  crop: CropId;
  risk_level: RiskLevel;
  confidence: "insufficient_data" | "low" | "medium" | "high";
  factors: RiskFactor[];
  limitations: string[];
  recommendation: string;
  assessed_at: string; // ISO 8601
  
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
