import { screen, fireEvent, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../src/api/endpoints";
import { CropIntelligencePanel } from "../src/components/CropIntelligencePanel";
import { renderWithProviders } from "./helpers";

vi.mock("../src/api/endpoints", () => ({
  api: {
    getCropConfig: vi.fn(),
    getCropRisk: vi.fn(),
    getCropRiskForecast: vi.fn(),
    updateCropConfig: vi.fn(),
    getIrrigationAdvisory: vi.fn(),
  },
}));

describe("<CropIntelligencePanel />", () => {
  beforeEach(() => {
    vi.mocked(api.getIrrigationAdvisory).mockResolvedValue(null as any);
  });
  it("displays historical trends and forecast assumptions", async () => {
    vi.mocked(api.getCropConfig).mockResolvedValue({
      field_id: "default",
      crop_id: "rice",
      latitude: 20,
      longitude: 78,
      location_name: "test",
      growth_stage: "test",
      updated_at: "2024-01-01T00:00:00Z",
    });

    vi.mocked(api.getCropRiskForecast).mockResolvedValue([]);

    vi.mocked(api.getCropRisk).mockResolvedValue({
      crop: "rice",
      crop_name: "Rice",
      assessed_at: new Date().toISOString(),
      overall_risk: "moderate",
      diseases: [
        {
          disease: "Blast",
          crop: "rice",
          risk_level: "low",
          confidence: "high",
          factors: [],
          limitations: [],
          recommendation: "test",
          assessed_at: new Date().toISOString()
        }
      ],
      irrigation_advice: "test",
      water_stress: "none",
      data_freshness: "recent",
      missing_inputs: [],
      data_provenance: [],
      provenance_summary: "mixed-source",
      historical_trends: [
        {
          sensor_type: "soil_moisture_pct",
          trend: "falling",
          delta: -5,
          unit: "%",
          detail: "Changed by -5.0 % over 3 readings in the last 24h."
        }
      ],
      scenario_assumptions: [
        "Local soil moisture held constant at 60.0%"
      ]
    });

    renderWithProviders(<CropIntelligencePanel />);
    
    // Check historical trends
    expect(await screen.findByText(/Historical Trends \(24h\)/i)).toBeInTheDocument();
    expect(screen.getByText(/falling/i)).toBeInTheDocument();
    expect(screen.getByText(/Changed by -5.0 % over 3 readings in the last 24h\./i)).toBeInTheDocument();
    
    // Check forecast assumptions
    expect(screen.getByText(/Forecast Constraints/i)).toBeInTheDocument();
    expect(screen.getByText(/Local soil moisture held constant at 60.0%/i)).toBeInTheDocument();
  });

  it("handles missing inputs properly", async () => {
    vi.mocked(api.getCropConfig).mockResolvedValue({
      field_id: "default",
      crop_id: "rice",
      latitude: 20,
      longitude: 78,
      location_name: "test",
      growth_stage: "test",
      updated_at: "2024-01-01T00:00:00Z",
    });
    
    vi.mocked(api.getCropRiskForecast).mockResolvedValue([]);

    vi.mocked(api.getCropRisk).mockResolvedValue({
      crop: "rice",
      crop_name: "Rice",
      assessed_at: new Date().toISOString(),
      overall_risk: "insufficient_data",
      diseases: [],
      irrigation_advice: "test",
      water_stress: "none",
      data_freshness: "recent",
      missing_inputs: ["ext_relative_humidity_2m"],
      data_provenance: [],
      provenance_summary: "unknown",
      historical_trends: [],
      scenario_assumptions: []
    });

    renderWithProviders(<CropIntelligencePanel />);
    
    // Check missing input warning
    expect(await screen.findByText(/Limited Assessment:/i)).toBeInTheDocument();
    expect(screen.getByText(/ext_relative_humidity_2m/i)).toBeInTheDocument();
  });

  it("displays forecast +24h and +48h horizons by selecting closest timestamps", async () => {
    vi.mocked(api.getCropConfig).mockResolvedValue({
      field_id: "default", crop_id: "rice", latitude: 20, longitude: 78,
      location_name: "test", growth_stage: "test", updated_at: "2024-01-01T00:00:00Z",
    });

    vi.mocked(api.getCropRisk).mockResolvedValue({
      crop: "rice", crop_name: "Rice", assessed_at: new Date().toISOString(), overall_risk: "low",
      diseases: [], irrigation_advice: "test", water_stress: "none", data_freshness: "recent",
      missing_inputs: [], data_provenance: [], provenance_summary: "test", historical_trends: [], scenario_assumptions: []
    } as any);

    vi.mocked(api.getCropRiskForecast).mockResolvedValue([
      { horizon_hours: 1, overall_risk: "low", missing_inputs: [], scenario_assumptions: [] } as any,
      { horizon_hours: 23, overall_risk: "high", uncertainty_note: "23h check", missing_inputs: ["forecast_temp"], scenario_assumptions: ["Forecast assumption 1"] } as any,
      { horizon_hours: 26, overall_risk: "low", missing_inputs: [], scenario_assumptions: [] } as any,
      { horizon_hours: 49, overall_risk: "very_high", uncertainty_note: "49h check", missing_inputs: [], scenario_assumptions: [] } as any,
    ]);

    renderWithProviders(<CropIntelligencePanel />);
    
    // Check it extracts the 23h and 49h entries
    expect(await screen.findByText(/\+23h Forecast/i)).toBeInTheDocument();
    expect(screen.getByTitle("23h check")).toBeInTheDocument();
    
    expect(screen.getByText(/\+49h Forecast/i)).toBeInTheDocument();
    expect(screen.getByTitle("49h check")).toBeInTheDocument();

    // Check forecast assumptions are merged
    expect(screen.getByText(/Forecast Constraints/i)).toBeInTheDocument();
    expect(screen.getByText(/Forecast assumption 1/i)).toBeInTheDocument();

    // Check forecast missing inputs
    expect(screen.getByText(/Forecast missing forecast_temp/i)).toBeInTheDocument();
  });

  it("gracefully falls back when forecast API fails", async () => {
    vi.mocked(api.getCropConfig).mockResolvedValue({
      field_id: "default", crop_id: "rice", latitude: 20, longitude: 78,
      location_name: "test", growth_stage: "test", updated_at: "2024-01-01T00:00:00Z",
    });

    vi.mocked(api.getCropRisk).mockResolvedValue({
      crop: "rice", crop_name: "Rice", assessed_at: new Date().toISOString(), overall_risk: "low",
      diseases: [], irrigation_advice: "test", water_stress: "none", data_freshness: "recent",
      missing_inputs: [], data_provenance: [], provenance_summary: "test", historical_trends: [], scenario_assumptions: []
    } as any);

    // Mock API failure for forecast
    vi.mocked(api.getCropRiskForecast).mockRejectedValue(new Error("Network Error"));

    renderWithProviders(<CropIntelligencePanel />);
    
    // The panel should still load the current risk without crashing
    expect(await screen.findByText(/Rice Monitor/i)).toBeInTheDocument();
    
    // Forecast elements should display unavailable
    expect(screen.getByText(/Forecast unavailable/i)).toBeInTheDocument();
  });

  it("allows switching the crop and triggers update mutation", async () => {
    vi.mocked(api.getCropConfig).mockResolvedValue({
      field_id: "default", crop_id: "rice", latitude: 20, longitude: 78,
      location_name: "test", growth_stage: "test", updated_at: "2024-01-01T00:00:00Z",
    });

    vi.mocked(api.getCropRisk).mockResolvedValue({
      crop: "rice", crop_name: "Rice", assessed_at: new Date().toISOString(), overall_risk: "low",
      diseases: [], irrigation_advice: "test", water_stress: "none", data_freshness: "recent",
      missing_inputs: [], data_provenance: [], provenance_summary: "test", historical_trends: [], scenario_assumptions: []
    } as any);

    vi.mocked(api.getCropRiskForecast).mockResolvedValue([]);
    vi.mocked(api.updateCropConfig).mockResolvedValue({} as any);

    renderWithProviders(<CropIntelligencePanel />);
    
    // Check for the Card title and selector
    expect(await screen.findByText(/Crop Intelligence/i)).toBeInTheDocument();
    
    const select = screen.getByRole("combobox");
    expect(select).toHaveValue("rice");
    
    fireEvent.change(select, { target: { value: "wheat" } });
    
    await waitFor(() => {
      expect(api.updateCropConfig).toHaveBeenCalledWith("default", expect.objectContaining({
        crop_id: "wheat",
        latitude: 20,
        longitude: 78
      }));
    });
  });

  it("displays lethal heat shock alert banner, VPD diagnostics, and all 4 diseases", async () => {
    vi.mocked(api.getCropConfig).mockResolvedValue({
      field_id: "default",
      crop_id: "rice",
      latitude: 20,
      longitude: 78,
      location_name: "test",
      growth_stage: "heading",
      updated_at: "2024-01-01T00:00:00Z",
    });

    vi.mocked(api.getCropRiskForecast).mockResolvedValue([]);

    vi.mocked(api.getCropRisk).mockResolvedValue({
      crop: "rice",
      crop_name: "Rice / Paddy",
      assessed_at: new Date().toISOString(),
      overall_risk: "low",
      heat_stress: "lethal_heat_shock",
      heat_stress_detail: "CRITICAL LETHAL HEAT SHOCK: Measured temperature (75.0 °C) exceeds biological survival limit (48 °C).",
      vpd_kpa: 19.25,
      vpd_status: "extreme_transpirational_stress",
      microclimate_delta_c: 49.0,
      diseases: [
        {
          disease: "Rice Blast (Magnaporthe oryzae)",
          crop: "rice",
          risk_level: "low",
          confidence: "high",
          suitability_score: 0.0,
          factors: [{ name: "Temperature", value: 75.0, unit: "°C", contribution: "favorable", detail: "75.0 °C exceeds lethal pathogen survival limit (50 °C); spores inactivated", source: "BMP280" }],
          limitations: [],
          recommendation: "Pathogen suppressed by extreme heat.",
          assessed_at: new Date().toISOString(),
        },
        {
          disease: "Brown Spot (Bipolaris oryzae)",
          crop: "rice",
          risk_level: "low",
          confidence: "high",
          suitability_score: 0.0,
          factors: [],
          limitations: [],
          recommendation: "Pathogen suppressed by extreme heat.",
          assessed_at: new Date().toISOString(),
        },
        {
          disease: "Sheath Blight (Rhizoctonia solani)",
          crop: "rice",
          risk_level: "low",
          confidence: "high",
          suitability_score: 0.0,
          factors: [],
          limitations: [],
          recommendation: "Pathogen suppressed by extreme heat.",
          assessed_at: new Date().toISOString(),
        },
        {
          disease: "Bacterial Leaf Blight (Xanthomonas oryzae)",
          crop: "rice",
          risk_level: "low",
          confidence: "high",
          suitability_score: 0.0,
          factors: [],
          limitations: [],
          recommendation: "Pathogen suppressed by extreme heat.",
          assessed_at: new Date().toISOString(),
        },
      ],
      irrigation_advice: "Irrigate immediately",
      water_stress: "none",
      data_freshness: "local sensors: live",
      missing_inputs: [],
      data_provenance: [],
      provenance_summary: "live",
      historical_trends: [],
      scenario_assumptions: [],
    });

    renderWithProviders(<CropIntelligencePanel />);

    // 1. Emergency heat shock banner must be displayed
    expect(await screen.findByText(/Emergency: Lethal Crop Heat Shock/i)).toBeInTheDocument();
    expect(screen.getByText(/Measured temperature \(75\.0 °C\) exceeds biological survival limit/i)).toBeInTheDocument();

    // 2. VPD and Microclimate Offset diagnostics
    expect(screen.getByText(/19\.25 kPa/i)).toBeInTheDocument();
    expect(screen.getByText(/\+49\.0 °C/i)).toBeInTheDocument();

    // 3. All 4 monitored diseases must be present in the document
    expect(screen.getByText(/Monitored Pathogens \(4\)/i)).toBeInTheDocument();
    expect(screen.getByText(/Rice Blast/i)).toBeInTheDocument();
    expect(screen.getByText(/Brown Spot/i)).toBeInTheDocument();
    expect(screen.getByText(/Sheath Blight/i)).toBeInTheDocument();
    expect(screen.getByText(/Bacterial Leaf Blight/i)).toBeInTheDocument();

    // 4. Thermal suppression notification
    expect(screen.getByText(/Infection processes suppressed by ambient thermal regime/i)).toBeInTheDocument();
  });
});