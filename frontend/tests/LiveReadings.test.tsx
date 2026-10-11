import { screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { LiveReadings } from "../src/components/LiveReadings";
import { renderWithQueryClient } from "./helpers";

function mockReadings() {
  vi.stubGlobal(
    "fetch",
    vi.fn(
      async () =>
        new Response(
          JSON.stringify([
            {
              id: 1,
              sensor_id: "esp32-01",
              type: "air_temperature_c",
              value: 22.5,
              unit: "C",
              timestamp: new Date().toISOString(),
              created_at: new Date().toISOString(),
              is_simulated: false, // live
            },
            {
              id: 2,
              sensor_id: "esp32-01",
              type: "soil_moisture_pct",
              value: 55.0,
              unit: "%",
              timestamp: new Date().toISOString(),
              created_at: new Date().toISOString(),
              is_simulated: true, // simulated
            },
          ]),
          { status: 200, headers: { "content-type": "application/json" } },
        ),
    ),
  );
}

describe("<LiveReadings />", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("renders a tile for every supported sensor type", async () => {
    mockReadings();
    renderWithQueryClient(<LiveReadings />);
    await waitFor(() => {
      expect(screen.getByTestId("reading-tile-air_temperature_c")).toBeInTheDocument();
    });
    expect(screen.getByTestId("reading-tile-soil_moisture_pct")).toBeInTheDocument();
    expect(screen.getByTestId("reading-tile-rain_detected")).toBeInTheDocument();
    expect(screen.getByTestId("reading-tile-illuminance_lux")).toBeInTheDocument();
  });

  it("shows the latest value and unit for a known reading", async () => {
    mockReadings();
    renderWithQueryClient(<LiveReadings />);
    const tile = await screen.findByTestId("reading-tile-air_temperature_c");
    await waitFor(() => expect(tile).toHaveTextContent("22.5"));
    expect(tile).toHaveTextContent("°C");
  });

  it("shows 'Waiting for data...' for sensor types without readings", async () => {
    mockReadings();
    renderWithQueryClient(<LiveReadings />);
    const lightTile = await screen.findByTestId("reading-tile-illuminance_lux");
    await waitFor(() => expect(lightTile).toHaveTextContent(/waiting for data/i));
  });

  it("shows an error message when the backend rejects", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(
        async () =>
          new Response(JSON.stringify({ detail: "boom" }), {
            status: 500,
            headers: { "content-type": "application/json" },
          }),
      ),
    );
    renderWithQueryClient(<LiveReadings />);
    await waitFor(() => {
      expect(screen.getByText(/failed to connect to sensor network/i)).toBeInTheDocument();
    });
  });

  it("displays LIVE and SIMULATED badges appropriately", async () => {
    mockReadings();
    renderWithQueryClient(<LiveReadings />);
    const liveTile = await screen.findByTestId("reading-tile-air_temperature_c");
    await waitFor(() => expect(liveTile).toHaveTextContent("LIVE"));
    
    const simTile = await screen.findByTestId("reading-tile-soil_moisture_pct");
    await waitFor(() => expect(simTile).toHaveTextContent("SIMULATED"));
  });

  it("displays API (OPEN-METEO) badge and rainfall value for rainfall_mm", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(
        async () =>
          new Response(
            JSON.stringify([
              {
                id: 10,
                sensor_id: "esp32-sim-01",
                type: "rainfall_mm",
                value: 3.5,
                unit: "mm",
                timestamp: new Date().toISOString(),
                retrieved_at: new Date().toISOString(),
                source: "open-meteo",
                kind: "observed",
                quality: "good",
                is_simulated: false,
              },
            ]),
            { status: 200, headers: { "content-type": "application/json" } },
          ),
      ),
    );
    renderWithQueryClient(<LiveReadings />);
    const rainTile = await screen.findByTestId("reading-tile-rainfall_mm");
    await waitFor(() => {
      expect(rainTile).toHaveTextContent("3.5");
      expect(rainTile).toHaveTextContent("API (OPEN-METEO)");
    });
  });

  it("marks soil moisture as Stale Data when reading is older than 15 minutes", async () => {
    const twentyMinsAgo = new Date(Date.now() - 20 * 60 * 1000).toISOString();
    vi.stubGlobal(
      "fetch",
      vi.fn(
        async () =>
          new Response(
            JSON.stringify([
              {
                id: 11,
                sensor_id: "esp32-sim-01",
                type: "soil_moisture_pct",
                value: 52.0,
                unit: "%",
                timestamp: twentyMinsAgo,
                source: "simulator",
                kind: "simulated",
                quality: "good",
                is_simulated: true,
              },
            ]),
            { status: 200, headers: { "content-type": "application/json" } },
          ),
      ),
    );
    renderWithQueryClient(<LiveReadings />);
    const simTile = await screen.findByTestId("reading-tile-soil_moisture_pct");
    await waitFor(() => {
      expect(simTile).toHaveTextContent("Stale Data");
      expect(simTile).toHaveTextContent("SIMULATED");
    });
  });

  it("marks weather as Stale Data when observation is older than 60 minutes", async () => {
    const seventyMinsAgo = new Date(Date.now() - 70 * 60 * 1000).toISOString();
    vi.stubGlobal(
      "fetch",
      vi.fn(
        async () =>
          new Response(
            JSON.stringify([
              {
                id: 12,
                sensor_id: "esp32-sim-01",
                type: "rainfall_mm",
                value: 0.0,
                unit: "mm",
                timestamp: seventyMinsAgo,
                retrieved_at: new Date().toISOString(),
                source: "open-meteo",
                kind: "observed",
                quality: "good",
                is_simulated: false,
              },
            ]),
            { status: 200, headers: { "content-type": "application/json" } },
          ),
      ),
    );
    renderWithQueryClient(<LiveReadings />);
    const rainTile = await screen.findByTestId("reading-tile-rainfall_mm");
    await waitFor(() => {
      expect(rainTile).toHaveTextContent("Stale Data");
      expect(rainTile).toHaveTextContent("API (OPEN-METEO)");
    });
  });

  it("shows Unavailable when reading quality is missing", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(
        async () =>
          new Response(
            JSON.stringify([
              {
                id: 13,
                sensor_id: "esp32-sim-01",
                type: "rainfall_mm",
                value: 0.0,
                unit: "mm",
                timestamp: new Date().toISOString(),
                source: "open-meteo",
                kind: "observed",
                quality: "missing",
                is_simulated: false,
              },
            ]),
            { status: 200, headers: { "content-type": "application/json" } },
          ),
      ),
    );
    renderWithQueryClient(<LiveReadings />);
    const rainTile = await screen.findByTestId("reading-tile-rainfall_mm");
    await waitFor(() => {
      expect(rainTile).toHaveTextContent("Unavailable");
    });
  });
});
