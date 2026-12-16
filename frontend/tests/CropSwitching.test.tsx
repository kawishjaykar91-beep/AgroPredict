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

describe("Crop Switching Verification", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(api.getCropConfig).mockResolvedValue({
      field_id: "default",
      crop_id: "wheat",
      latitude: 20.5937,
      longitude: 78.9629,
      location_name: "Greenhouse Alpha",
      growth_stage: "seedling",
      updated_at: "2026-11-18T00:00:00Z",
    });
    vi.mocked(api.getIrrigationAdvisory).mockResolvedValue(null as any);
    vi.mocked(api.getCropRiskForecast).mockResolvedValue([]);
    vi.mocked(api.getCropRisk).mockImplementation((cropId: string) =>
      Promise.resolve({
        crop: cropId,
        crop_name: cropId.toUpperCase(),
        assessed_at: new Date().toISOString(),
        overall_risk: "low",
        water_stress: "none",
        vpd_kpa: 1.2,
        vpd_status: "optimal",
        vpd_message: "VPD is within optimal range",
        heat_stress: "optimal",
        missing_inputs: [],
        diseases: [
          {
            disease: `${cropId} Disease (Pathogen sp.)`,
            disease_id: `${cropId}_pathogen_1`,
            crop: cropId,
            pathogen_type: "fungal",
            risk_level: "low",
            risk_score: 25,
            primary_drivers: [],
            environmental_suitability: "unfavorable",
            risk_trend: "stable",
            recommendation: "Monitor",
            driving_factors: [],
            factors: [],
            limitations: [],
            confidence: "high",
            assessed_at: new Date().toISOString(),
          },
        ],
      } as any)
    );
  });

  it("handles seamless switching through Wheat -> Rice -> Maize -> Sugarcane -> Wheat", async () => {
    // Initial configuration is Wheat
    vi.mocked(api.getCropConfig).mockResolvedValue({
      field_id: "default",
      crop_id: "wheat",
      latitude: 20.5937,
      longitude: 78.9629,
      location_name: "Greenhouse Alpha",
      growth_stage: "seedling",
      updated_at: "2026-11-18T00:00:00Z",
    });

    vi.mocked(api.updateCropConfig).mockImplementation((_fieldId, payload) =>
      Promise.resolve({
        field_id: "default",
        crop_id: payload.crop_id,
        latitude: payload.latitude,
        longitude: payload.longitude,
        location_name: payload.location_name,
        growth_stage: payload.growth_stage,
        updated_at: new Date().toISOString(),
      } as any)
    );

    renderWithProviders(<CropIntelligencePanel />);

    const select = await screen.findByRole("combobox");
    expect(select).toHaveValue("wheat");

    // 1. Wheat -> Rice
    fireEvent.change(select, { target: { value: "rice" } });
    await waitFor(() => {
      expect(api.updateCropConfig).toHaveBeenCalledWith("default", expect.objectContaining({
        crop_id: "rice",
      }));
    });

    // 2. Rice -> Maize
    fireEvent.change(select, { target: { value: "maize" } });
    await waitFor(() => {
      expect(api.updateCropConfig).toHaveBeenCalledWith("default", expect.objectContaining({
        crop_id: "maize",
      }));
    });

    // 3. Maize -> Sugarcane
    fireEvent.change(select, { target: { value: "sugarcane" } });
    await waitFor(() => {
      expect(api.updateCropConfig).toHaveBeenCalledWith("default", expect.objectContaining({
        crop_id: "sugarcane",
      }));
    });

    // 4. Sugarcane -> Wheat
    fireEvent.change(select, { target: { value: "wheat" } });
    await waitFor(() => {
      expect(api.updateCropConfig).toHaveBeenCalledWith("default", expect.objectContaining({
        crop_id: "wheat",
      }));
    });
  });

  it("accepts controlled cropId and callback props from parent Dashboard", async () => {
    const onCropChangeMock = vi.fn();
    const onStageChangeMock = vi.fn();

    vi.mocked(api.getIrrigationAdvisory).mockResolvedValue({
      crop_id: "rice",
      crop_name: "Rice",
      growth_stage: "tillering",
      kc: 1.15,
      et0_today_mm: 4.5,
      etc_today_mm: 5.18,
      precipitation_today_mm: 0.0,
      net_water_demand_today_mm: 5.18,
      forecast_et0_3day_mm: 13.5,
      forecast_etc_3day_mm: 15.54,
      forecast_precip_3day_mm: 0.0,
      forecast_net_water_demand_3day_mm: 15.54,
      soil_moisture_pct: 65.0,
      optimal_soil_moisture_min: 60.0,
      optimal_soil_moisture_max: 85.0,
      moisture_status: "optimal",
      irrigation_recommended: false,
      urgency: "none",
      recommendation_text: "Optimal moisture",
      scientific_basis: "FAO-56",
      daily_projections: [],
    } as any);

    renderWithProviders(
      <CropIntelligencePanel
        cropId="rice"
        growthStage="tillering"
        onCropChange={onCropChangeMock}
        onStageChange={onStageChangeMock}
      />
    );

    const select = await screen.findByRole("combobox");
    expect(select).toHaveValue("rice");

    fireEvent.change(select, { target: { value: "maize" } });
    expect(onCropChangeMock).toHaveBeenCalledWith("maize");

    // Stage buttons inside CropIntelligencePanel
    const headingButton = screen.getByRole("button", { name: /heading/i });
    fireEvent.click(headingButton);
    expect(onStageChangeMock).toHaveBeenCalledWith("heading");
  });
});
