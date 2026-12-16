import { fireEvent, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../src/api/endpoints";
import { AlertsPanel } from "../src/components/AlertsPanel";
import { HistoryChart } from "../src/components/HistoryChart";
import { LoginForm } from "../src/components/LoginForm";
import { Dashboard } from "../src/pages/Dashboard";
import { renderWithProviders } from "./helpers";

class ResizeObserverMock {
  observe() {}
  unobserve() {}
  disconnect() {}
}

if (typeof globalThis.ResizeObserver === "undefined") {
  vi.stubGlobal("ResizeObserver", ResizeObserverMock);
}

vi.mock("../src/hooks/useGreenhouseSocket", () => ({
  useGreenhouseSocket: () => ({ status: "open" as const }),
}));

vi.mock("../src/api/endpoints", () => ({
  api: {
    serialStatus: vi.fn(),
    getCropConfig: vi.fn(),
    updateCropConfig: vi.fn(),
    latestReadings: vi.fn(),
    listReadings: vi.fn(),
    getWeatherCurrent: vi.fn(),
    getWeatherForecast: vi.fn(),
    getCropRisk: vi.fn(),
    getCropRiskForecast: vi.fn(),
    getIrrigationAdvisory: vi.fn(),
    listAlerts: vi.fn(),
    listThresholds: vi.fn(),
    listActuators: vi.fn(),
    getAiStatus: vi.fn(),
    listAiConversations: vi.fn(),
    me: vi.fn(),
  },
}));

describe("AgroPredict UI/UX Redesign", () => {
  beforeEach(() => {
    vi.stubGlobal("ResizeObserver", ResizeObserverMock);
    vi.clearAllMocks();
    vi.mocked(api.serialStatus).mockResolvedValue({
      enabled: true,
      port: "COM9",
      baud_rate: 115200,
      connected: true,
      status: "connected",
      error: null,
      last_reading_time: "2026-12-16T12:00:00Z",
      readings_count: 14,
    });
    vi.mocked(api.getCropConfig).mockResolvedValue({
      field_id: "default",
      crop_id: "rice",
      latitude: 20.5937,
      longitude: 78.9629,
      location_name: "Sector Alpha",
      growth_stage: "tillering",
      updated_at: "2026-12-16T12:00:00Z",
    });
    vi.mocked(api.latestReadings).mockResolvedValue([
      {
        id: 1,
        sensor_id: "esp32-01",
        type: "air_temperature_c",
        value: 28.4,
        unit: "°C",
        timestamp: new Date().toISOString(),
        created_at: new Date().toISOString(),
        source: "esp32",
        kind: "measured",
        quality: "good",
        is_simulated: false,
      },
      {
        id: 2,
        sensor_id: "sim-01",
        type: "soil_moisture_pct",
        value: 54.0,
        unit: "%",
        timestamp: new Date().toISOString(),
        created_at: new Date().toISOString(),
        source: "simulator",
        kind: "simulated",
        quality: "good",
        is_simulated: true,
      },
    ]);
    vi.mocked(api.listReadings).mockResolvedValue([
      {
        id: 10,
        sensor_id: "esp32-01",
        type: "air_temperature_c",
        value: 26.0,
        unit: "°C",
        timestamp: "2026-12-16T10:00:00Z",
        created_at: "2026-12-16T10:00:00Z",
        source: "esp32",
        kind: "measured",
        quality: "good",
        is_simulated: false,
      },
      {
        id: 11,
        sensor_id: "esp32-01",
        type: "air_temperature_c",
        value: 30.0,
        unit: "°C",
        timestamp: "2026-12-16T11:00:00Z",
        created_at: "2026-12-16T11:00:00Z",
        source: "esp32",
        kind: "measured",
        quality: "good",
        is_simulated: false,
      },
    ]);
    vi.mocked(api.getWeatherCurrent).mockResolvedValue({
      provider: "open-meteo",
      retrieved_at: new Date().toISOString(),
      latitude: 20.5937,
      longitude: 78.9629,
      temperature_2m: 27.8,
      relative_humidity_2m: 74,
      precipitation: 0.4,
      wind_speed_10m: 11.2,
      cloud_cover: 20,
      weather_code: 1,
      age_seconds: 60,
    });
    vi.mocked(api.getWeatherForecast).mockResolvedValue([]);
    vi.mocked(api.getCropRisk).mockResolvedValue({
      crop: "rice",
      crop_name: "Rice",
      assessed_at: new Date().toISOString(),
      overall_risk: "moderate",
      heat_stress: "optimal",
      water_stress: "none",
      vpd_kpa: 0.99,
      vpd_status: "optimal",
      vpd_source: "mixed-source (BMP280 temp + Open-Meteo RH)",
      diseases: [],
      irrigation_advice: "Maintain normal monitoring.",
      data_freshness: "live",
      missing_inputs: [],
      data_provenance: [],
      provenance_summary: "mixed-source",
      historical_trends: [],
      scenario_assumptions: [],
    });
    vi.mocked(api.getCropRiskForecast).mockResolvedValue([]);
    vi.mocked(api.getIrrigationAdvisory).mockResolvedValue({
      crop_id: "rice",
      crop_name: "Rice",
      growth_stage: "tillering",
      kc: 1.05,
      et0_today_mm: 4.2,
      etc_today_mm: 4.41,
      precipitation_today_mm: 0.4,
      net_water_demand_today_mm: 4.01,
      forecast_et0_3day_mm: 12.6,
      forecast_etc_3day_mm: 13.2,
      forecast_net_water_demand_3day_mm: 12.0,
      et0_source: "Open-Meteo",
      soil_moisture_pct: 54.0,
      soil_moisture_timestamp: new Date().toISOString(),
      soil_moisture_source: "simulator",
      optimal_soil_moisture_min: 55,
      optimal_soil_moisture_max: 75,
      moisture_status: "mild_deficit",
      moisture_detail: "Simulated soil moisture is slightly below optimal.",
      irrigation_recommended: true,
      urgency: "medium",
      advisory_message: "Review supplemental irrigation within 24h.",
      forecast_days: [],
      citations: "FAO-56 Penman-Monteith",
      scientific_notes: "Estimates only.",
    });
    vi.mocked(api.listAlerts).mockResolvedValue([
      {
        id: 1,
        type: "air_temperature_c",
        value: 39.2,
        threshold_min: 15,
        threshold_max: 35,
        severity: "critical",
        message: "High temp",
        created_at: "2026-12-16T11:30:00Z",
      },
      {
        id: 2,
        type: "soil_moisture_pct",
        value: 32.0,
        threshold_min: 40,
        threshold_max: 80,
        severity: "warning",
        message: "Low moisture",
        created_at: "2026-12-16T11:00:00Z",
      },
    ]);
    vi.mocked(api.listThresholds).mockResolvedValue([]);
    vi.mocked(api.listActuators).mockResolvedValue([]);
    vi.mocked(api.getAiStatus).mockResolvedValue({
      provider: "gemini",
      model: "gemini-3.5-flash-lite",
      available: true,
      reason: null,
    });
    vi.mocked(api.listAiConversations).mockResolvedValue([]);
    vi.mocked(api.me).mockResolvedValue({
      id: 1,
      username: "operator",
      role: "operator",
      api_key: "agp_test_key_1234567890",
      created_at: "2026-12-01T00:00:00Z",
    });
  });

  it("displays AgroPredict branding cleanly on the Login screen", () => {
    renderWithProviders(<LoginForm />);
    expect(screen.getAllByText(/AgroPredict/i).length).toBeGreaterThan(0);
    expect(screen.queryByText(/Agricultural Intelligence Platform/i)).not.toBeInTheDocument();
  });

  it("renders the unified AgroPredict dashboard shell, collapsible sidebar, and live overview KPIs", async () => {
    renderWithProviders(<Dashboard />);

    expect(await screen.findByText("AgroPredict Command Center")).toBeInTheDocument();
    expect(screen.getByText("Sensors & Monitoring")).toBeInTheDocument();
    expect(screen.getByText("Alerts & Guidance")).toBeInTheDocument();
    expect(screen.getByText("Settings & Devices")).toBeInTheDocument();

    // Collapsible desktop sidebar toggle works
    const collapseBtn = screen.getByRole("button", { name: "Collapse sidebar" });
    fireEvent.click(collapseBtn);
    expect(screen.getByRole("button", { name: "Expand sidebar" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Expand sidebar" }));
    expect(screen.getByRole("button", { name: "Collapse sidebar" })).toBeInTheDocument();

    // Global Crop selector updates smoothly
    const cropSelect = screen.getAllByLabelText("Select crop")[0]!;
    fireEvent.change(cropSelect, { target: { value: "wheat" } });
    await waitFor(() => {
      expect(api.updateCropConfig).toHaveBeenCalledWith(
        "default",
        expect.objectContaining({ crop_id: "wheat" }),
      );
    });
  });

  it("filters operational alerts interactively by severity in AlertsPanel", async () => {
    renderWithProviders(<AlertsPanel />);

    expect(await screen.findByTestId("alert-1")).toBeInTheDocument();
    expect(screen.getByTestId("alert-2")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Critical \(1\)/i }));
    expect(screen.getByTestId("alert-1")).toBeInTheDocument();
    expect(screen.queryByTestId("alert-2")).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Warning \(1\)/i }));
    expect(screen.queryByTestId("alert-1")).not.toBeInTheDocument();
    expect(screen.getByTestId("alert-2")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /All \(2\)/i }));
    expect(screen.getByTestId("alert-1")).toBeInTheDocument();
    expect(screen.getByTestId("alert-2")).toBeInTheDocument();
  });

  it("computes real statistical summaries from fetched historical telemetry", async () => {
    renderWithProviders(<HistoryChart />);

    expect(await screen.findByText(/Window Statistical Summary/i)).toBeInTheDocument();
    expect(screen.getByText("Air Temperature")).toBeInTheDocument();
    expect(screen.getByText("26.0 °C")).toBeInTheDocument();
    expect(screen.getByText("28.0 °C")).toBeInTheDocument();
    expect(screen.getByText("30.0 °C")).toBeInTheDocument();
  });
});
