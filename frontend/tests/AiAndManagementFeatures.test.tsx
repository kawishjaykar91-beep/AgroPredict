import { fireEvent, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../src/api/endpoints";
import { AiChatbotSection } from "../src/components/AiChatbotSection";
import { AiInsightsPanel } from "../src/components/AiInsightsPanel";
import { CropIntelligencePanel } from "../src/components/CropIntelligencePanel";
import { renderWithProviders } from "./helpers";

vi.mock("../src/api/endpoints", () => ({
  api: {
    getCropConfig: vi.fn(),
    getCropRisk: vi.fn(),
    getCropRiskForecast: vi.fn(),
    updateCropConfig: vi.fn(),
    getIrrigationAdvisory: vi.fn(),
    getAiStatus: vi.fn(),
    generateAiInsights: vi.fn(),
    listAiConversations: vi.fn(),
    createAiConversation: vi.fn(),
    getAiConversation: vi.fn(),
    deleteAiConversation: vi.fn(),
    sendAiChatMessage: vi.fn(),
  },
}));

describe("AI & Disease Management Expansion Features", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders Disease Management & Solution Tiers (A/B/C/D) inside CropIntelligencePanel", async () => {
    vi.mocked(api.getCropConfig).mockResolvedValue({
      field_id: "default",
      crop_id: "wheat",
      latitude: 20.59,
      longitude: 78.96,
      location_name: "Test Field",
      growth_stage: "heading",
      updated_at: "2026-12-11T00:00:00Z",
    });
    vi.mocked(api.getCropRiskForecast).mockResolvedValue([]);
    vi.mocked(api.getIrrigationAdvisory).mockResolvedValue(null as any);
    vi.mocked(api.getCropRisk).mockResolvedValue({
      crop: "wheat",
      crop_name: "Wheat",
      assessed_at: "2026-12-11T10:00:00Z",
      overall_risk: "moderate",
      water_stress: "none",
      heat_stress: "optimal",
      missing_inputs: [],
      data_freshness: "live",
      data_provenance: [],
      provenance_summary: "live",
      historical_trends: [],
      scenario_assumptions: [],
      irrigation_advice: "Normal",
      diseases: [
        {
          disease: "Yellow Rust / Stripe Rust (Puccinia striiformis)",
          crop: "wheat",
          risk_level: "moderate",
          confidence: "high",
          suitability_score: 62.5,
          factors: [],
          limitations: [],
          recommendation: "Continue monitoring canopy.",
          assessed_at: "2026-12-11T10:00:00Z",
          management: {
            disease: "Yellow Rust / Stripe Rust (Puccinia striiformis)",
            crop: "wheat",
            pathogen: "Puccinia striiformis f. sp. tritici — Basidiomycete obligate biotrophic rust fungus",
            overview: "Produces linear stripes of bright yellow pustules along leaf veins.",
            favorable_conditions: "Cool ambient temperatures (10-18 C) and morning dew.",
            scouting_symptoms: ["Bright yellow spore pustules in parallel stripes", "Yellow dust on hands"],
            preventive_management: "Plant APR resistant varieties and eliminate volunteer wheat.",
            recommended_approaches: "Protect the flag leaf via hotspot scouting.",
            when_to_investigate: "Walk fields weekly when cool nights meet morning dew.",
            uncertainty_disclosure:
              "Environmental suitability scores indicate weather favorability only — NOT confirmed field infection.",
            solutions: {
              low_cost: [
                {
                  title: "Volunteer Wheat Elimination",
                  description: "Destroy volunteer wheat 2-4 weeks prior to sowing.",
                  cost_category: "low",
                  expected_benefit: "Delays epidemic onset.",
                  limitations: "Does not stop wind-blown spores.",
                  timing: "preventive",
                  suitable_stages: ["germination"],
                  reference_source: "CIMMYT Wheat Doctor",
                },
              ],
              organic_biological: [
                {
                  title: "Cultivar Mixtures",
                  description: "Grow multi-line mixtures with complementary genes.",
                  cost_category: "moderate",
                  expected_benefit: "Slows spore interception.",
                  limitations: "Must satisfy buyer uniformity.",
                  timing: "preventive",
                  suitable_stages: ["germination"],
                  reference_source: "CIMMYT Organic IPM",
                },
              ],
              chemical: [
                {
                  title: "Registered Rust Fungicides",
                  description: "Only after field scouting confirmation and strictly per local label.",
                  cost_category: "moderate",
                  expected_benefit: "Protects flag leaf.",
                  limitations: "Too late once necrotic.",
                  timing: "scouting_and_intervention",
                  suitable_stages: ["jointing", "heading"],
                  reference_source: "FRAC Guidelines",
                },
              ],
              advanced_professional: [
                {
                  title: "APR Varieties",
                  description: "Adopt durable adult-plant resistance varieties.",
                  cost_category: "moderate",
                  expected_benefit: "Multi-year stability.",
                  limitations: "Regional seed availability.",
                  timing: "preventive",
                  suitable_stages: ["germination"],
                  reference_source: "CIMMYT / ICAR",
                },
              ],
            },
          },
        },
      ],
    });

    renderWithProviders(<CropIntelligencePanel cropId="wheat" growthStage="heading" />);

    const mgmtBtn = await screen.findByRole("button", { name: /Management & Solutions/i });
    fireEvent.click(mgmtBtn);

    expect(await screen.findByText(/NOT confirmed field infection/i)).toBeInTheDocument();
    expect(screen.getByText(/Volunteer Wheat Elimination/i)).toBeInTheDocument();

    // Switch through B, C, D tiers
    fireEvent.click(screen.getByRole("button", { name: /B\. Organic/i }));
    expect(screen.getByText(/Cultivar Mixtures/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /C\. Chemical/i }));
    expect(screen.getByText(/Registered Rust Fungicides/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /D\. Advanced/i }));
    expect(screen.getByText(/APR Varieties/i)).toBeInTheDocument();
  });

  it("displays AI unavailable warning and verified ground truth facts when provider is unconfigured", async () => {
    vi.mocked(api.getAiStatus).mockResolvedValue({
      provider: "none",
      model: "",
      available: false,
      reason: "No external or local AI provider is configured (AI_PROVIDER=none).",
    });
    vi.mocked(api.generateAiInsights).mockResolvedValue({
      status: "unavailable",
      ai_available: false,
      provider: "none",
      model: "",
      error: "No external or local AI provider is configured (AI_PROVIDER=none).",
      crop_id: "wheat",
      growth_stage: "heading",
      focus: "all",
      generated_at: "2026-12-11T15:00:00Z",
      environmental_insight: null,
      crop_health_insight: null,
      forecast_insight: null,
      water_management_insight: null,
      key_takeaways: [],
      deterministic_facts: [
        "Air Temperature (ESP32 BMP280 [LIVE]): 24.5 °C",
        "Soil Moisture [SIMULATED]: 62.0%",
      ],
      data_provenance_notes: ["BMP280 has NO humidity sensor."],
      missing_or_stale_warnings: [],
    });

    renderWithProviders(<AiInsightsPanel cropId="wheat" growthStage="heading" />);

    const genBtn = await screen.findByRole("button", { name: /Generate Insights/i });
    fireEvent.click(genBtn);

    expect(await screen.findByText(/AI Generative Synthesis Unavailable/i)).toBeInTheDocument();
    expect(screen.getByText(/Soil Moisture \[SIMULATED\]: 62.0%/i)).toBeInTheDocument();
  });

  it("enforces manual two-model selection, preserves conversation history across switches, and never auto-switches on quota error", async () => {
    vi.mocked(api.getAiStatus).mockResolvedValue({
      provider: "gemini",
      model: "gemini-3.5-flash-lite",
      available: true,
      reason: null,
      approved_models: [
        {
          id: "gemini-3.8-flash",
          display_name: "Gemini 3.8 Flash",
          badge: "Advanced",
          intended_for: "Complex agricultural analysis",
          usage_today: 2,
          quota_errors_today: 0,
          last_quota_error_at: null,
          usage_note: "Application-tracked today",
        },
        {
          id: "gemini-3.5-flash-lite",
          display_name: "Gemini 3.5 Flash-Lite",
          badge: "Fast & Efficient",
          intended_for: "Routine chat",
          usage_today: 5,
          quota_errors_today: 0,
          last_quota_error_at: null,
          usage_note: "Application-tracked today",
        },
      ],
      quota_disclaimer:
        "Counts reflect application-tracked requests sent today (UTC). Official Google Gemini quota limits are not queried.",
    });
    vi.mocked(api.listAiConversations).mockResolvedValue([]);
    vi.mocked(api.createAiConversation).mockResolvedValue({
      id: 10,
      title: "New Agricultural Consultation",
      crop_id: "wheat",
      growth_stage: "heading",
      field_id: "default",
      created_at: "2026-12-11T15:00:00Z",
      updated_at: "2026-12-11T15:00:00Z",
    });
    vi.mocked(api.getAiConversation).mockResolvedValue({
      conversation: {
        id: 10,
        title: "7-day wheat temperature",
        crop_id: "wheat",
        growth_stage: "heading",
        field_id: "default",
        created_at: "2026-12-11T15:00:00Z",
        updated_at: "2026-12-11T15:01:00Z",
      },
      messages: [
        {
          id: 101,
          conversation_id: 10,
          role: "user",
          content: "How has my wheat crop's temperature changed over the last seven days?",
          transparency: null,
          created_at: "2026-12-11T15:01:00Z",
        },
        {
          id: 102,
          conversation_id: 10,
          role: "assistant",
          content: "Measured ESP32 BMP280 air temperature averaged 23.4 C over the past 7 days.",
          transparency: {
            sources_used: ["SQLite Telemetry Archive (ESP32 + Simulator)"],
            time_period: "2026-12-04T15:00:00Z to 2026-12-11T15:00:00Z (last_7_days)",
            data_classifications: ["measured (ESP32 BMP280)"],
            assumptions_and_missing: ["Soil moisture is simulated."],
            ai_available: true,
            ai_status: "generated",
            provider: "gemini",
            model: "gemini-3.8-flash",
            model_display_name: "Gemini 3.8 Flash",
            error: null,
            error_code: null,
          },
          created_at: "2026-12-11T15:01:02Z",
        },
      ],
    });
    vi.mocked(api.sendAiChatMessage).mockResolvedValueOnce({
      conversation: {
        id: 10,
        title: "7-day wheat temperature",
        crop_id: "wheat",
        growth_stage: "heading",
        field_id: "default",
        created_at: "2026-12-11T15:00:00Z",
        updated_at: "2026-12-11T15:01:02Z",
      },
      user_message: {
        id: 101,
        conversation_id: 10,
        role: "user",
        content: "How has my wheat crop's temperature changed over the last seven days?",
        transparency: null,
        created_at: "2026-12-11T15:01:00Z",
      },
      assistant_message: {
        id: 102,
        conversation_id: 10,
        role: "assistant",
        content: "Measured ESP32 BMP280 air temperature averaged 23.4 C over the past 7 days.",
        transparency: {
          sources_used: ["SQLite Telemetry Archive (ESP32 + Simulator)"],
          time_period: "2026-12-04T15:00:00Z to 2026-12-11T15:00:00Z (last_7_days)",
          data_classifications: ["measured (ESP32 BMP280)"],
          assumptions_and_missing: ["Soil moisture is simulated."],
          ai_available: true,
          ai_status: "generated",
          provider: "gemini",
          model: "gemini-3.8-flash",
          model_display_name: "Gemini 3.8 Flash",
          error: null,
          error_code: null,
        },
        created_at: "2026-12-11T15:01:02Z",
      },
    });

    renderWithProviders(
      <AiChatbotSection cropId="wheat" growthStage="heading" locationName="Sector Alpha" />
    );

    // 1. Clicking suggested query BEFORE choosing a model must warn user and NOT call API
    const suggestedBtn = await screen.findByRole("button", {
      name: /How has my wheat crop's temperature changed over the last seven days/i,
    });
    fireEvent.click(suggestedBtn);
    expect(
      await screen.findByText(/Please manually select a Gemini model/i)
    ).toBeInTheDocument();
    expect(api.sendAiChatMessage).not.toHaveBeenCalled();

    // 2. Select Gemini 3.8 Flash (Advanced) and send
    const flash38Radio = screen.getByRole("radio", { name: /Gemini 3\.8 Flash/i });
    fireEvent.click(flash38Radio);
    expect(flash38Radio).toHaveAttribute("aria-checked", "true");

    fireEvent.click(suggestedBtn);
    await waitFor(() => {
      expect(api.sendAiChatMessage).toHaveBeenCalledWith(
        10,
        expect.objectContaining({
          model: "gemini-3.8-flash",
          crop_id: "wheat",
          growth_stage: "heading",
        })
      );
    });

    const toggleSrc = await screen.findByRole("button", {
      name: /View Data Sources & Transparency/i,
    });
    fireEvent.click(toggleSrc);
    expect(screen.getByText(/last_7_days/i)).toBeInTheDocument();

    // 3. Switch manually to Gemini 3.5 Flash-Lite and simulate HTTP 429 quota error -> MUST stay on 3.5 Flash-Lite
    const flashLiteRadio = screen.getByRole("radio", { name: /Gemini 3\.5 Flash-Lite/i });
    fireEvent.click(flashLiteRadio);
    expect(flashLiteRadio).toHaveAttribute("aria-checked", "true");

    vi.mocked(api.sendAiChatMessage).mockResolvedValueOnce({
      conversation: {
        id: 10,
        title: "7-day wheat temperature",
        crop_id: "wheat",
        growth_stage: "heading",
        field_id: "default",
        created_at: "2026-12-11T15:00:00Z",
        updated_at: "2026-12-11T15:02:00Z",
      },
      user_message: {
        id: 103,
        conversation_id: 10,
        role: "user",
        content: "Follow up on soil moisture",
        transparency: null,
        created_at: "2026-12-11T15:02:00Z",
      },
      assistant_message: {
        id: 104,
        conversation_id: 10,
        role: "assistant",
        content: "AI Assistant Unavailable: Selected model 'gemini-3.5-flash-lite' reached its quota limit.",
        transparency: {
          sources_used: ["SQLite Telemetry Archive (ESP32 + Simulator)"],
          time_period: "last_24_hours",
          data_classifications: ["simulated (soil_moisture_pct)"],
          assumptions_and_missing: [],
          ai_available: false,
          ai_status: "quota_exceeded",
          provider: "gemini",
          model: "gemini-3.5-flash-lite",
          model_display_name: "Gemini 3.5 Flash-Lite",
          error: "Selected model 'gemini-3.5-flash-lite' is temporarily unavailable due to its API usage/quota limit.",
          error_code: "quota_exceeded",
        },
        created_at: "2026-12-11T15:02:01Z",
      },
    });

    const input = screen.getByLabelText("Ask agricultural AI assistant");
    fireEvent.change(input, { target: { value: "Follow up on soil moisture" } });
    fireEvent.submit(input.closest("form") as HTMLFormElement);

    expect(await screen.findByText(/Quota Limit Reached \(gemini-3\.5-flash-lite\)/i)).toBeInTheDocument();
    // Strictly verify selected radio DID NOT auto-switch back to Gemini 3.8 Flash!
    expect(flashLiteRadio).toHaveAttribute("aria-checked", "true");
    expect(flash38Radio).toHaveAttribute("aria-checked", "false");
  });
});
