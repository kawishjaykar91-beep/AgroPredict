import { screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { api } from "../src/api/endpoints";
import { WeatherAndForecast } from "../src/components/WeatherAndForecast";
import { renderWithProviders } from "./helpers";

vi.mock("../src/api/endpoints", () => ({
  api: {
    getCropConfig: vi.fn(),
    getWeatherCurrent: vi.fn(),
    getWeatherForecast: vi.fn(),
  },
}));

describe("<WeatherAndForecast />", () => {
  it("renders loading state initially", () => {
    vi.mocked(api.getCropConfig).mockImplementation(() => new Promise(() => {}));
    renderWithProviders(<WeatherAndForecast />);
    expect(screen.getByText(/Loading weather/i)).toBeInTheDocument();
  });

  it("handles missing weather values properly without fabricating zeros", async () => {
    vi.mocked(api.getCropConfig).mockResolvedValue({
      field_id: "default",
      crop_id: "rice",
      latitude: 20,
      longitude: 78,
      location_name: "test",
      growth_stage: "test",
      updated_at: "2024-01-01T00:00:00Z",
    });

    vi.mocked(api.getWeatherCurrent).mockResolvedValue({
      provider: "open-meteo",
      retrieved_at: new Date().toISOString(),
      latitude: 20,
      longitude: 78,
      temperature_2m: 25.5,
      relative_humidity_2m: null, // missing!
      precipitation: 0,
      wind_speed_10m: null, // missing!
      cloud_cover: null,
      weather_code: 0,
      age_seconds: 0,
    });

    vi.mocked(api.getWeatherForecast).mockResolvedValue([]);

    renderWithProviders(<WeatherAndForecast />);
    
    // Temp should be there
    expect(await screen.findByText("25.5°C")).toBeInTheDocument();
    
    // Missing humidity should show "--%", not "0%"
    expect(screen.getByText("--%")).toBeInTheDocument();
    
    // Missing wind should show "-- km/h"
    expect(screen.getByText("-- km/h")).toBeInTheDocument();
  });

  it("shows stale data warning if age > 1 hour", async () => {
    vi.mocked(api.getCropConfig).mockResolvedValue({
      field_id: "default",
      crop_id: "rice",
      latitude: 20,
      longitude: 78,
      location_name: "test",
      growth_stage: "test",
      updated_at: "2024-01-01T00:00:00Z",
    });

    vi.mocked(api.getWeatherCurrent).mockResolvedValue({
      provider: "open-meteo (cached)",
      retrieved_at: new Date(Date.now() - 4000 * 1000).toISOString(),
      latitude: 20,
      longitude: 78,
      temperature_2m: 25.5,
      relative_humidity_2m: 50,
      precipitation: 0,
      wind_speed_10m: 10,
      cloud_cover: null,
      weather_code: 0,
      age_seconds: 4000,
    });

    vi.mocked(api.getWeatherForecast).mockResolvedValue([]);

    renderWithProviders(<WeatherAndForecast />);
    
    expect(await screen.findByText("Stale Data")).toBeInTheDocument();
  });

  it("displays forecast disclaimer about held constants", async () => {
    vi.mocked(api.getCropConfig).mockResolvedValue({
      field_id: "default",
      crop_id: "rice",
      latitude: 20,
      longitude: 78,
      location_name: "test",
      growth_stage: "test",
      updated_at: "2024-01-01T00:00:00Z",
    });

    vi.mocked(api.getWeatherCurrent).mockResolvedValue(null as any);
    vi.mocked(api.getWeatherForecast).mockResolvedValue([]);

    renderWithProviders(<WeatherAndForecast />);
    
    expect(await screen.findByText(/not predicted/i)).toBeInTheDocument();
  });
});
