import { useEffect, useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useAuth } from "../auth/AuthContext";
import { api } from "../api/endpoints";
import { useGreenhouseSocket } from "../hooks/useGreenhouseSocket";
import { ConnectionBadge } from "../components/ConnectionBadge";
import { UsbSerialBadge } from "../components/UsbSerialBadge";
import { ThemeToggle } from "../components/ThemeToggle";
import { AgroPredictMark } from "../components/ui/AgroPredictMark";
import { Button } from "../components/ui/Button";
import { formatRelativeTime, formatShortTimestamp } from "../utils/time";

// Section Components
import { LiveReadings } from "../components/LiveReadings";
import { LiveSensorHistoryGraph } from "../components/LiveSensorHistoryGraph";
import { WeatherAndForecast } from "../components/WeatherAndForecast";
import { CropIntelligencePanel } from "../components/CropIntelligencePanel";
import { ForecastSection } from "../components/ForecastSection";
import { IrrigationWorkspace } from "../components/IrrigationWorkspace";
import { RecommendationsAndAlertsSection } from "../components/RecommendationsAndAlertsSection";
import { HistoryChart } from "../components/HistoryChart";
import { AiInsightsPanel } from "../components/AiInsightsPanel";
import { AiChatbotSection } from "../components/AiChatbotSection";
import { ExportPanel } from "../components/ExportPanel";
import { ThresholdsForm } from "../components/ThresholdsForm";
import type { CropId } from "../types/api";

const CROP_OPTIONS = [
  { id: "rice", label: "Rice / Paddy" },
  { id: "wheat", label: "Wheat" },
  { id: "maize", label: "Maize" },
  { id: "sugarcane", label: "Sugarcane" },
];

const CROP_STAGES: Record<string, string[]> = {
  rice: ["seedling", "tillering", "booting", "heading", "ripening"],
  wheat: ["seedling", "tillering", "jointing", "heading", "grain-fill", "harvest"],
  maize: ["seedling", "vegetative", "tasselling", "silking", "grain-fill", "maturity"],
  sugarcane: ["germination", "tillering", "grand_growth", "ripening"],
};

interface NavItem {
  id: string;
  label: string;
  icon: string;
}

const NAV_ITEMS: NavItem[] = [
  { id: "section-overview", label: "Overview", icon: "dashboard" },
  { id: "section-sensors", label: "Sensors & Monitoring", icon: "sensors" },
  { id: "section-weather", label: "Weather", icon: "partly_cloudy_day" },
  { id: "section-crop-health", label: "Crop Intelligence", icon: "eco" },
  { id: "section-forecast", label: "Forecasts", icon: "timeline" },
  { id: "section-irrigation", label: "Irrigation & Water", icon: "water_drop" },
  { id: "section-alerts", label: "Alerts & Guidance", icon: "warning" },
  { id: "section-history", label: "Historical Analytics", icon: "analytics" },
  { id: "section-ai-insights", label: "AI Insights", icon: "auto_awesome" },
  { id: "section-ai-chatbot", label: "AI Assistant", icon: "forum" },
  { id: "section-settings", label: "Settings & Devices", icon: "settings" },
];

function formatStageLabel(stage: string): string {
  return stage
    .replace(/[_-]+/g, " ")
    .replace(/\b\w/g, (ch) => ch.toUpperCase());
}

function SectionHeading({
  headingId,
  title,
  subtitle,
  badge,
  badgeTone = "neutral",
}: {
  headingId?: string;
  title: string;
  subtitle: string;
  badge?: string;
  badgeTone?: "neutral" | "info" | "success" | "warning";
}) {
  const toneClass = {
    neutral:
      "bg-light-surface-section text-light-text-secondary border-light-border dark:bg-dark-surface-section dark:text-dark-text-secondary dark:border-dark-border",
    info: "bg-info-container text-on-info-container border-information/25 dark:bg-information/20 dark:text-sky-200 dark:border-information/40",
    success:
      "bg-success-container text-on-success-container border-success/25 dark:bg-success/20 dark:text-emerald-200 dark:border-success/40",
    warning:
      "bg-warning-container text-on-warning-container border-warning/25 dark:bg-warning/20 dark:text-amber-200 dark:border-warning/40",
  }[badgeTone];

  return (
    <div className="flex flex-wrap items-end justify-between gap-3">
      <div>
        <h2
          id={headingId}
          className="font-headline text-headline-md text-light-on-surface dark:text-dark-on-surface text-balance"
        >
          {title}
        </h2>
        <p className="font-body text-body-sm text-light-text-secondary dark:text-dark-text-secondary mt-0.5 text-pretty">
          {subtitle}
        </p>
      </div>
      {badge && (
        <span className={`font-mono text-mono-sm px-2.5 py-1 rounded border shrink-0 ${toneClass}`}>
          {badge}
        </span>
      )}
    </div>
  );
}

export function Dashboard() {
  const queryClient = useQueryClient();
  const { token, username, role, apiKey, logout } = useAuth();
  const { status: wsStatus } = useGreenhouseSocket(token ?? "");

  const [activeSection, setActiveSection] = useState<string>("section-overview");
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const { data: serialStatus } = useQuery({
    queryKey: ["serial", "status"],
    queryFn: ({ signal }) => api.serialStatus(signal),
    refetchInterval: 3_000,
    staleTime: 1_000,
  });

  const { data: cropConfig, isLoading: configLoading } = useQuery({
    queryKey: ["cropConfig", "default"],
    queryFn: ({ signal }) => api.getCropConfig("default", signal),
  });

  const { data: latestReadings } = useQuery({
    queryKey: ["readings", "latest"],
    queryFn: ({ signal }) => api.latestReadings(signal),
    refetchInterval: 3_000,
    staleTime: 1_000,
  });

  const [activeCropId, setActiveCropId] = useState<string | null>(null);
  const [activeGrowthStage, setActiveGrowthStage] = useState<string | null>(null);

  const selectedCropId = activeCropId ?? (cropConfig?.crop_id || "rice");
  const selectedGrowthStage =
    activeGrowthStage ??
    cropConfig?.growth_stage ??
    (CROP_STAGES[selectedCropId]?.[0] || "vegetative");

  // Overview summary queries (sharing cache cleanly with sub-sections)
  const { data: riskSummary } = useQuery({
    queryKey: ["cropRisk", selectedCropId, selectedGrowthStage, "default"],
    queryFn: ({ signal }) =>
      api.getCropRisk(selectedCropId, "default", selectedGrowthStage, signal),
    refetchInterval: 30_000,
    staleTime: 10_000,
  });

  const { data: weatherCurrent } = useQuery({
    queryKey: ["weather", "current", cropConfig?.latitude, cropConfig?.longitude],
    queryFn: ({ signal }) =>
      api.getWeatherCurrent(cropConfig!.latitude, cropConfig!.longitude, signal),
    enabled: !!cropConfig,
    refetchInterval: 60_000,
  });

  const { data: irrigationSummary } = useQuery({
    queryKey: ["irrigationAdvisory", selectedCropId, selectedGrowthStage, "default"],
    queryFn: ({ signal }) =>
      api.getIrrigationAdvisory(selectedCropId, selectedGrowthStage, "default", signal),
    refetchInterval: 30_000,
    staleTime: 10_000,
  });

  const { data: alertsList } = useQuery({
    queryKey: ["alerts"],
    queryFn: ({ signal }) => api.listAlerts(20, signal),
    refetchInterval: 10_000,
    staleTime: 5_000,
  });

  const { data: aiStatus } = useQuery({
    queryKey: ["ai", "status"],
    queryFn: ({ signal }) => api.getAiStatus(signal),
    staleTime: 60_000,
  });

  // Mutations to update Global Crop & Growth Stage across the continuous dashboard
  const updateCropMutation = useMutation({
    mutationFn: ({ crop_id, growth_stage }: { crop_id: string; growth_stage: string }) =>
      api.updateCropConfig("default", {
        crop_id: crop_id as CropId,
        latitude: cropConfig?.latitude || 20.5937,
        longitude: cropConfig?.longitude || 78.9629,
        location_name: cropConfig?.location_name || "Greenhouse Sector Alpha",
        growth_stage,
      }),
    onSuccess: (data) => {
      if (data?.crop_id) setActiveCropId(data.crop_id);
      if (data?.growth_stage) setActiveGrowthStage(data.growth_stage);
      queryClient.invalidateQueries({ queryKey: ["cropConfig", "default"] });
      queryClient.invalidateQueries({ queryKey: ["cropRisk"] });
      queryClient.invalidateQueries({ queryKey: ["cropRiskForecast"] });
      queryClient.invalidateQueries({ queryKey: ["irrigationAdvisory"] });
    },
    onError: () => {
      setActiveCropId(null);
      setActiveGrowthStage(null);
    },
  });

  const handleCropChange = (newCrop: string) => {
    const defaultStage = CROP_STAGES[newCrop]?.[0] || "vegetative";
    setActiveCropId(newCrop);
    setActiveGrowthStage(defaultStage);
    updateCropMutation.mutate({
      crop_id: newCrop,
      growth_stage: defaultStage,
    });
  };

  const handleStageChange = (newStage: string) => {
    setActiveGrowthStage(newStage);
    updateCropMutation.mutate({
      crop_id: selectedCropId,
      growth_stage: newStage,
    });
  };

  // Device API Key state & operations
  const [deviceKey, setDeviceKey] = useState<string | null>(apiKey ?? null);
  const [copiedKey, setCopiedKey] = useState(false);
  const [isRotatingKey, setIsRotatingKey] = useState(false);

  useEffect(() => {
    if (!deviceKey && token) {
      api.me()
        .then((profile) => {
          if (profile.api_key) setDeviceKey(profile.api_key);
        })
        .catch(() => { });
    }
  }, [deviceKey, token]);

  // IntersectionObserver Scroll-Spy for Sidebar Active Highlight
  useEffect(() => {
    if (typeof IntersectionObserver === "undefined") return;
    const observer = new IntersectionObserver(
      (entries) => {
        const visible = entries
          .filter((entry) => entry.isIntersecting)
          .sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top);
        if (visible[0]?.target?.id) {
          setActiveSection(visible[0].target.id);
        }
      },
      { rootMargin: "-90px 0px -65% 0px", threshold: 0.01 },
    );

    NAV_ITEMS.forEach((item) => {
      const el = document.getElementById(item.id);
      if (el) observer.observe(el);
    });

    return () => observer.disconnect();
  }, []);

  const handleCopyKey = () => {
    if (deviceKey) {
      navigator.clipboard.writeText(deviceKey);
      setCopiedKey(true);
      setTimeout(() => setCopiedKey(false), 2000);
    }
  };

  const handleRotateKey = async () => {
    const confirmed = window.confirm(
      "Warning: Rotating your Device Key will disconnect your physical ESP32 station until reconfigured with the new key in the setup portal. Continue?",
    );
    if (!confirmed) return;

    try {
      setIsRotatingKey(true);
      const res = await api.rotateApiKey();
      if (res.api_key) {
        setDeviceKey(res.api_key);
      }
    } catch {
      alert("Failed to rotate device key. Please try again.");
    } finally {
      setIsRotatingKey(false);
    }
  };

  const scrollTo = (elementId: string) => {
    setActiveSection(elementId);
    setMobileMenuOpen(false);
    const element = document.getElementById(elementId);
    if (element) {
      const yOffset = -76;
      const y = element.getBoundingClientRect().top + window.pageYOffset + yOffset;
      window.scrollTo({ top: y, behavior: "smooth" });
    }
  };

  const activeNavTitle =
    NAV_ITEMS.find((item) => item.id === activeSection)?.label || "Overview";

  const latestSyncRaw = latestReadings?.[0]?.timestamp;
  const activeAlertsCount = alertsList?.length ?? 0;
  const criticalAlertsCount =
    alertsList?.filter((a) => a.severity === "critical").length ?? 0;
  const warningAlertsCount =
    alertsList?.filter((a) => a.severity === "warning").length ?? 0;

  return (
    <div className="min-h-screen flex bg-light-background dark:bg-dark-background text-light-on-background dark:text-dark-on-background font-body antialiased">
      {/* Mobile Sidebar Backdrop */}
      {mobileMenuOpen && (
        <div
          aria-hidden="true"
          onClick={() => setMobileMenuOpen(false)}
          className="fixed inset-0 bg-deep-green/45 z-40 lg:hidden"
        />
      )}

      {/* Persistent Collapsible Left Sidebar */}
      <aside
        aria-label="AgroPredict Primary Navigation"
        className={`fixed lg:sticky top-0 left-0 z-50 h-screen bg-light-surface dark:bg-dark-surface border-r border-light-border dark:border-dark-border flex flex-col shrink-0 transition-all duration-drawer-enter ease-drawer-enter ${sidebarCollapsed ? "lg:w-[68px]" : "lg:w-64"
          } w-64 ${mobileMenuOpen ? "translate-x-0" : "-translate-x-full lg:translate-x-0"}`}
      >
        {/* Brand Header */}
        <div className="h-16 px-4 border-b border-light-border dark:border-dark-border flex items-center justify-between gap-2 shrink-0">
          <button
            type="button"
            onClick={() => scrollTo("section-overview")}
            className="flex items-center gap-2.5 min-w-0 cursor-pointer text-left"
          >
            <AgroPredictMark size={28} />
            {!sidebarCollapsed && (
              <span className="font-headline text-headline-sm text-light-on-surface dark:text-dark-on-surface tracking-tight truncate">
                AgroPredict
              </span>
            )}
          </button>

          <button
            type="button"
            onClick={() => setSidebarCollapsed((prev) => !prev)}
            aria-label={sidebarCollapsed ? "Expand sidebar" : "Collapse sidebar"}
            title={sidebarCollapsed ? "Expand navigation" : "Collapse navigation"}
            className="hidden lg:inline-flex items-center justify-center w-8 h-8 rounded hover:bg-light-surface-subtle dark:hover:bg-dark-surface-subtle text-light-text-secondary dark:text-dark-text-secondary transition-colors cursor-pointer shrink-0"
          >
            <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
              {sidebarCollapsed ? "dock_to_right" : "dock_to_left"}
            </span>
          </button>

          <button
            type="button"
            onClick={() => setMobileMenuOpen(false)}
            aria-label="Close navigation"
            className="lg:hidden inline-flex items-center justify-center w-8 h-8 rounded hover:bg-light-surface-subtle dark:hover:bg-dark-surface-subtle text-light-text-secondary dark:text-dark-text-secondary cursor-pointer"
          >
            <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
              close
            </span>
          </button>
        </div>

        {/* Navigation Links */}
        <nav aria-label="Dashboard sections" className="flex-1 overflow-y-auto px-2.5 py-4 flex flex-col gap-1">
          {NAV_ITEMS.map((item) => {
            const isActive = activeSection === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => scrollTo(item.id)}
                title={item.label}
                aria-current={isActive ? "page" : undefined}
                className={`w-full flex items-center ${sidebarCollapsed ? "lg:justify-center lg:px-2" : "justify-between px-3"
                  } gap-3 py-2 rounded text-left transition-colors duration-state-change cursor-pointer ${isActive
                    ? "bg-light-primary-container dark:bg-dark-primary-container text-light-on-primary-container dark:text-dark-on-primary-container font-label text-label-md"
                    : "text-light-text-secondary dark:text-dark-text-secondary hover:bg-light-surface-subtle dark:hover:bg-dark-surface-subtle hover:text-light-on-surface dark:hover:text-dark-on-surface font-body text-body-md"
                  }`}
              >
                <span className="flex items-center gap-3 min-w-0">
                  <span
                    className={`material-symbols-outlined text-[19px] shrink-0 ${isActive ? "material-symbol-filled" : ""
                      }`}
                    aria-hidden="true"
                  >
                    {item.icon}
                  </span>
                  {!sidebarCollapsed && <span className="truncate">{item.label}</span>}
                </span>
                {item.id === "section-alerts" && activeAlertsCount > 0 && !sidebarCollapsed && (
                  <span className="inline-flex items-center justify-center min-w-[20px] h-5 px-1.5 rounded-full bg-critical text-on-critical font-label text-label-sm tabular-nums shrink-0">
                    {activeAlertsCount}
                  </span>
                )}
              </button>
            );
          })}
        </nav>

        {/* Sidebar Footer: Live ESP32 Hardware Status */}
        {!sidebarCollapsed && (
          <div className="p-3 border-t border-light-border dark:border-dark-border shrink-0">
            <div className="px-3 py-2.5 rounded bg-light-surface-section dark:bg-dark-surface-section border border-light-border dark:border-dark-border">
              <div className="flex items-center gap-2">
                <span
                  className={`inline-block w-2 h-2 rounded-full shrink-0 ${serialStatus?.connected ? "bg-success" : "bg-warning"
                    }`}
                  aria-hidden="true"
                />
                <span className="font-label text-label-sm text-light-on-surface dark:text-dark-on-surface truncate">
                  ESP32 DevKit V1
                </span>
              </div>
              <p className="font-mono text-mono-sm text-light-text-secondary dark:text-dark-text-secondary mt-0.5 tabular-nums truncate">
                {serialStatus?.connected
                  ? `Serial ${serialStatus.port} · ${serialStatus.baud_rate}`
                  : serialStatus?.enabled
                    ? `Port ${serialStatus.port} · ${serialStatus.status}`
                    : "HTTP / Simulated Bridge"}
              </p>
            </div>
          </div>
        )}
      </aside>

      {/* Main Content Column */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Sticky 64px Top Context Bar */}
        <header className="sticky top-0 z-30 h-16 bg-light-surface dark:bg-dark-surface border-b border-light-border dark:border-dark-border px-4 lg:px-6 flex items-center justify-between gap-3">
          <div className="flex items-center gap-3 min-w-0">
            <button
              type="button"
              onClick={() => setMobileMenuOpen(true)}
              aria-label="Open navigation"
              className="lg:hidden inline-flex items-center justify-center w-9 h-9 rounded border border-light-border dark:border-dark-border text-light-on-surface dark:text-dark-on-surface hover:bg-light-surface-subtle cursor-pointer shrink-0"
            >
              <span className="material-symbols-outlined text-[20px]" aria-hidden="true">
                menu
              </span>
            </button>
            <div className="min-w-0">
              <h1 className="font-headline text-headline-md text-light-on-surface dark:text-dark-on-surface truncate">
                {activeNavTitle}
              </h1>
              <p className="hidden md:block font-mono text-mono-sm text-light-text-secondary dark:text-dark-text-secondary truncate tabular-nums">
                {cropConfig?.location_name || "Default Field"} ·{" "}
                {(cropConfig?.latitude ?? 20.5937).toFixed(4)}° N,{" "}
                {(cropConfig?.longitude ?? 78.9629).toFixed(4)}° E
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2 sm:gap-3 flex-wrap justify-end shrink-0">
            {/* Global Crop Selector */}
            <label className="hidden sm:flex items-center gap-1.5">
              <span className="font-label text-label-sm text-light-text-secondary dark:text-dark-text-secondary">
                Crop
              </span>
              <select
                value={selectedCropId}
                onChange={(e) => handleCropChange(e.target.value)}
                disabled={configLoading || updateCropMutation.isPending}
                aria-label="Select crop"
                className="rounded border border-light-border dark:border-dark-border bg-light-surface dark:bg-dark-surface text-light-on-surface dark:text-dark-on-surface font-label text-label-md py-1.5 pl-2.5 pr-7 focus:border-light-primary focus:ring-1 focus:ring-light-primary cursor-pointer"
              >
                {CROP_OPTIONS.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.label}
                  </option>
                ))}
              </select>
            </label>

            {/* Global Growth-Stage Selector */}
            <label className="hidden md:flex items-center gap-1.5">
              <span className="font-label text-label-sm text-light-text-secondary dark:text-dark-text-secondary">
                Stage
              </span>
              <select
                value={selectedGrowthStage}
                onChange={(e) => handleStageChange(e.target.value)}
                disabled={configLoading || updateCropMutation.isPending}
                aria-label="Select growth stage"
                className="rounded border border-light-border dark:border-dark-border bg-light-surface dark:bg-dark-surface text-light-on-surface dark:text-dark-on-surface font-label text-label-md py-1.5 pl-2.5 pr-7 focus:border-light-primary focus:ring-1 focus:ring-light-primary cursor-pointer capitalize"
              >
                {(CROP_STAGES[selectedCropId] || ["vegetative"]).map((stg) => (
                  <option key={stg} value={stg}>
                    {formatStageLabel(stg)}
                  </option>
                ))}
              </select>
            </label>

            <div className="hidden xl:flex items-center gap-2">
              <ConnectionBadge status={wsStatus} />
              <UsbSerialBadge serial={serialStatus} />
            </div>

            <div className="hidden lg:flex items-center gap-1.5 px-2.5 py-1 rounded bg-light-surface-section dark:bg-dark-surface-section border border-light-border dark:border-dark-border font-mono text-mono-sm text-light-on-surface dark:text-dark-on-surface">
              <span className="material-symbols-outlined text-[15px] text-light-primary dark:text-dark-primary" aria-hidden="true">
                person
              </span>
              <span>{username}</span>
              <span className="text-light-text-secondary dark:text-dark-text-secondary">({role})</span>
            </div>

            <ThemeToggle />

            <Button
              variant="secondary"
              onClick={logout}
              className="h-9 px-2.5 text-label-md"
              title="Sign out of AgroPredict"
            >
              <span className="material-symbols-outlined text-[17px]" aria-hidden="true">
                logout
              </span>
              <span className="hidden sm:inline">Sign out</span>
            </Button>
          </div>
        </header>

        {/* Mobile Global Crop & Stage Bar */}
        <div className="sm:hidden bg-light-surface-section dark:bg-dark-surface-section border-b border-light-border dark:border-dark-border px-4 py-2.5 flex items-center justify-between gap-2">
          <label className="flex-1">
            <span className="sr-only">Select crop</span>
            <select
              value={selectedCropId}
              onChange={(e) => handleCropChange(e.target.value)}
              disabled={configLoading || updateCropMutation.isPending}
              className="w-full rounded border border-light-border dark:border-dark-border bg-light-surface dark:bg-dark-surface font-label text-label-md py-1.5 px-2"
            >
              {CROP_OPTIONS.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.label}
                </option>
              ))}
            </select>
          </label>
          <label className="flex-1">
            <span className="sr-only">Select growth stage</span>
            <select
              value={selectedGrowthStage}
              onChange={(e) => handleStageChange(e.target.value)}
              disabled={configLoading || updateCropMutation.isPending}
              className="w-full rounded border border-light-border dark:border-dark-border bg-light-surface dark:bg-dark-surface font-label text-label-md py-1.5 px-2 capitalize"
            >
              {(CROP_STAGES[selectedCropId] || ["vegetative"]).map((stg) => (
                <option key={stg} value={stg}>
                  {formatStageLabel(stg)}
                </option>
              ))}
            </select>
          </label>
        </div>

        {/* Continuous Unified Workspace */}
        <main className="flex-1 p-4 lg:p-6 max-w-[1440px] w-full mx-auto flex flex-col gap-section-md pb-16">
          {/* =====================================================================
              SECTION 1: OVERVIEW / COMMAND CENTER
             ===================================================================== */}
          <section id="section-overview" aria-labelledby="overview-heading" className="flex flex-col gap-gutter-md">
            <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-2">
              <div>
                <h2
                  id="overview-heading"
                  className="font-headline text-headline-lg text-light-on-surface dark:text-dark-on-surface text-balance"
                >
                  AgroPredict Command Center
                </h2>
                <p className="font-body text-body-md text-light-text-secondary dark:text-dark-text-secondary mt-0.5 text-pretty">
                  Unified physical ESP32 telemetry, external weather intelligence, crop disease suitability, and FAO-56 water balance.
                </p>
              </div>
              <div className="flex items-center gap-2 flex-wrap">
                <div className="xl:hidden flex items-center gap-2">
                  <ConnectionBadge status={wsStatus} />
                  <UsbSerialBadge serial={serialStatus} />
                </div>
                <span className="font-mono text-mono-sm text-light-text-secondary dark:text-dark-text-secondary tabular-nums">
                  {latestSyncRaw ? `Last sync: ${formatShortTimestamp(latestSyncRaw)}` : "Awaiting telemetry sync"}
                </span>
              </div>
            </div>

            {/* Emergency Heat-Shock Alert if Active */}
            {riskSummary?.heat_stress === "lethal_heat_shock" && (
              <div
                role="alert"
                className="rounded-lg border border-critical bg-critical-container text-on-critical-container p-4 flex flex-wrap items-center justify-between gap-3"
              >
                <div className="flex items-start gap-3">
                  <span className="material-symbols-outlined text-[22px] text-critical shrink-0 mt-0.5" aria-hidden="true">
                    warning
                  </span>
                  <div>
                    <div className="font-label text-label-lg">
                      Critical Crop Heat Stress Threshold Exceeded
                    </div>
                    <p className="font-body text-body-sm mt-0.5">
                      {riskSummary.heat_stress_detail}
                    </p>
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => scrollTo("section-crop-health")}
                  className="px-3.5 py-1.5 rounded bg-critical text-on-critical font-label text-label-md hover:opacity-90 cursor-pointer shrink-0"
                >
                  Inspect Crop Health
                </button>
              </div>
            )}

            {/* Executive 4-Card KPI Strip */}
            <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-gutter-md">
              {/* 1. Active Crop & Stage */}
              <article
                onClick={() => scrollTo("section-crop-health")}
                className="rounded-lg border border-light-border dark:border-dark-border bg-light-surface dark:bg-dark-surface p-gutter-md flex flex-col justify-between gap-2 hover:border-light-primary/50 transition-colors cursor-pointer"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-label text-label-sm uppercase text-light-text-secondary dark:text-dark-text-secondary">
                    Active Crop &amp; Stage
                  </span>
                  <span className="material-symbols-outlined text-[18px] text-light-primary dark:text-dark-primary" aria-hidden="true">
                    eco
                  </span>
                </div>
                <div className="font-headline text-headline-md text-light-on-surface dark:text-dark-on-surface capitalize">
                  {selectedCropId} · {formatStageLabel(selectedGrowthStage)}
                </div>
                <div className="flex items-center justify-between gap-2 text-body-sm text-light-text-secondary dark:text-dark-text-secondary">
                  <span>
                    {riskSummary?.diseases?.length
                      ? `${riskSummary.diseases.length} suitability profiles`
                      : "Evaluating profiles"}
                  </span>
                  <span className="font-mono text-mono-sm capitalize font-semibold text-light-primary dark:text-dark-primary">
                    {riskSummary?.overall_risk ? riskSummary.overall_risk.replace(/_/g, " ") : "—"}
                  </span>
                </div>
              </article>

              {/* 2. ESP32 Hardware & Mesh */}
              <article
                onClick={() => scrollTo("section-sensors")}
                className="rounded-lg border border-light-border dark:border-dark-border bg-light-surface dark:bg-dark-surface p-gutter-md flex flex-col justify-between gap-2 hover:border-light-primary/50 transition-colors cursor-pointer"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-label text-label-sm uppercase text-light-text-secondary dark:text-dark-text-secondary">
                    ESP32 Serial &amp; Mesh
                  </span>
                  <span className="font-mono text-mono-sm px-2 py-0.5 rounded-xs bg-success-container text-on-success-container">
                    HARDWARE
                  </span>
                </div>
                <div className="flex items-center gap-2">
                  <span
                    className={`inline-block w-2.5 h-2.5 rounded-full shrink-0 ${serialStatus?.connected ? "bg-success" : "bg-warning"
                      }`}
                    aria-hidden="true"
                  />
                  <span className="font-headline text-headline-md text-light-on-surface dark:text-dark-on-surface">
                    {serialStatus?.connected
                      ? "Connected"
                      : serialStatus?.status === "port_busy"
                        ? "Port Busy"
                        : serialStatus?.enabled
                          ? "Disconnected"
                          : "HTTP Mode"}
                  </span>
                </div>
                <div className="font-mono text-mono-sm text-light-text-secondary dark:text-dark-text-secondary tabular-nums truncate">
                  {serialStatus?.port || "COM9"} · {serialStatus?.baud_rate || 115200} baud ·{" "}
                  {serialStatus?.readings_count ?? 0} rx
                </div>
              </article>

              {/* 3. External Weather & VPD Estimate */}
              <article
                onClick={() => scrollTo("section-weather")}
                className="rounded-lg border border-light-border dark:border-dark-border bg-light-surface dark:bg-dark-surface p-gutter-md flex flex-col justify-between gap-2 hover:border-light-primary/50 transition-colors cursor-pointer"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-label text-label-sm uppercase text-light-text-secondary dark:text-dark-text-secondary">
                    External Weather &amp; VPD
                  </span>
                  <span className="font-mono text-mono-sm px-2 py-0.5 rounded-xs bg-info-container text-on-info-container">
                    EXTERNAL
                  </span>
                </div>
                <div className="font-headline text-headline-md text-light-on-surface dark:text-dark-on-surface tabular-nums">
                  {weatherCurrent?.temperature_2m != null
                    ? `${weatherCurrent.temperature_2m.toFixed(1)} °C`
                    : "-- °C"}{" "}
                  ·{" "}
                  {weatherCurrent?.relative_humidity_2m != null
                    ? `${weatherCurrent.relative_humidity_2m}% RH`
                    : "--% RH"}
                </div>
                <div className="font-mono text-mono-sm text-light-text-secondary dark:text-dark-text-secondary tabular-nums truncate">
                  {riskSummary?.vpd_kpa != null
                    ? `Est. VPD ${riskSummary.vpd_kpa.toFixed(2)} kPa (mixed)`
                    : "Open-Meteo weather grid"}
                </div>
              </article>

              {/* 4. Active Alerts & Water Demand */}
              <article
                onClick={() => scrollTo("section-alerts")}
                className="rounded-lg border border-light-border dark:border-dark-border bg-light-surface dark:bg-dark-surface p-gutter-md flex flex-col justify-between gap-2 hover:border-light-primary/50 transition-colors cursor-pointer"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-label text-label-sm uppercase text-light-text-secondary dark:text-dark-text-secondary">
                    Alerts &amp; Water Balance
                  </span>
                  <span className="material-symbols-outlined text-[18px] text-light-primary dark:text-dark-primary" aria-hidden="true">
                    water_drop
                  </span>
                </div>
                <div
                  className={`font-headline text-headline-md tabular-nums ${criticalAlertsCount > 0
                      ? "text-critical"
                      : activeAlertsCount > 0
                        ? "text-warning"
                        : "text-success dark:text-dark-primary"
                    }`}
                >
                  {activeAlertsCount} {activeAlertsCount === 1 ? "Active Alert" : "Active Alerts"}
                </div>
                <div className="font-mono text-mono-sm text-light-text-secondary dark:text-dark-text-secondary tabular-nums truncate">
                  {criticalAlertsCount} Critical · {warningAlertsCount} Warn ·{" "}
                  {irrigationSummary
                    ? `ETc ${irrigationSummary.etc_today_mm.toFixed(1)} mm/d`
                    : "ETc pending"}
                </div>
              </article>
            </div>
          </section>

          {/* =====================================================================
              SECTION 2: SENSORS & FIELD TELEMETRY
             ===================================================================== */}
          <section id="section-sensors" aria-labelledby="sensors-section-heading" className="flex flex-col gap-gutter-md pt-2 border-t border-light-border dark:border-dark-border">
            <SectionHeading
              headingId="sensors-section-heading"
              title="Sensors & Field Telemetry"
              subtitle="Live ESP32 DevKit V1 hardware channels, external precipitation, and clearly labelled simulated soil moisture."
              badge={wsStatus === "open" ? "WebSocket Streaming" : `Stream: ${wsStatus}`}
              badgeTone={wsStatus === "open" ? "success" : "neutral"}
            />
            <div role="note" className="flex items-start gap-2.5 p-3.5 rounded-lg bg-info-container text-on-info-container border border-information/25 dark:bg-information/15 dark:text-sky-200 dark:border-information/35">
              <span className="material-symbols-outlined text-[20px] shrink-0 mt-0.5" aria-hidden="true">
                info
              </span>
              <p className="font-body text-body-sm text-pretty">
                <strong>Hardware Provenance:</strong> ESP32 provides physical BMP280 (temperature &amp; barometric pressure), BH1750 (ambient light), HW-103 (surface wetness conductance — not a validated leaf-wetness-duration instrument), and provisional Water-Level readings. Relative humidity and rainfall come from Open-Meteo, while Soil Moisture is <strong>SIMULATED</strong> while the physical probe is offline.
              </p>
            </div>
            <LiveReadings />
            <LiveSensorHistoryGraph />
          </section>

          {/* =====================================================================
              SECTION 3: WEATHER INTELLIGENCE
             ===================================================================== */}
          <section id="section-weather" aria-labelledby="weather-section-heading" className="flex flex-col gap-gutter-md pt-4 border-t border-light-border dark:border-dark-border">
            <SectionHeading
              headingId="weather-section-heading"
              title="Weather Intelligence"
              subtitle="External synoptic meteorological observations and hourly projections from Open-Meteo, kept separate from physical ESP32 measurements."
              badge="EXTERNAL DATA · OPEN-METEO"
              badgeTone="info"
            />
            <WeatherAndForecast />
          </section>

          {/* =====================================================================
              SECTION 4: CROP HEALTH & DISEASE INTELLIGENCE
             ===================================================================== */}
          <section id="section-crop-health" aria-labelledby="crop-health-heading" className="flex flex-col gap-gutter-md pt-4 border-t border-light-border dark:border-dark-border">
            <SectionHeading
              headingId="crop-health-heading"
              title="Crop Intelligence & Disease Management"
              subtitle="Physiological heat-stress bounds, mixed-source VPD estimation, cardinal pathogen suitability profiles, and 4-tier IPM management guidance."
              badge="Environmental Suitability ≠ Diagnosis"
              badgeTone="warning"
            />
            <CropIntelligencePanel
              cropId={selectedCropId}
              growthStage={selectedGrowthStage}
              onCropChange={handleCropChange}
              onStageChange={handleStageChange}
            />
          </section>

          {/* =====================================================================
              SECTION 5: FORECASTS (+24h / +48h / +72h)
             ===================================================================== */}
          <section id="section-forecast" aria-labelledby="forecast-section-heading" className="flex flex-col gap-gutter-md pt-4 border-t border-light-border dark:border-dark-border">
            <SectionHeading
              headingId="forecast-section-heading"
              title="Forecast & Predictive Horizons"
              subtitle="Forward weather inputs and projected pathogen environmental suitability across selectable 24-hour, 48-hour, and 72-hour horizons."
              badge="FORECAST MODELING"
              badgeTone="info"
            />
            <ForecastSection
              cropId={selectedCropId}
              latitude={cropConfig?.latitude}
              longitude={cropConfig?.longitude}
            />
          </section>

          {/* =====================================================================
              SECTION 6: IRRIGATION & WATER INTELLIGENCE
             ===================================================================== */}
          <section id="section-irrigation" aria-labelledby="irrigation-section-heading" className="flex flex-col gap-gutter-md pt-4 border-t border-light-border dark:border-dark-border">
            <SectionHeading
              headingId="irrigation-section-heading"
              title="Irrigation & Water Intelligence"
              subtitle="FAO-56 Penman-Monteith evapotranspiration (ET0 × Kc), 3-day net water balance, storage monitoring, and relay controls."
              badge="FAO-56 WATER BALANCE"
              badgeTone="success"
            />
            <IrrigationWorkspace
              cropId={selectedCropId}
              growthStage={selectedGrowthStage}
            />
          </section>

          {/* =====================================================================
              SECTION 7: RECOMMENDATIONS & ALERTS
             ===================================================================== */}
          <section id="section-alerts" aria-labelledby="alerts-section-heading" className="flex flex-col gap-gutter-md pt-4 border-t border-light-border dark:border-dark-border">
            <SectionHeading
              headingId="alerts-section-heading"
              title="Alerts & Agronomic Recommendations"
              subtitle="Severity-filtered threshold notifications paired with evidence-based monitoring and intervention guidance."
              badge={activeAlertsCount > 0 ? `${activeAlertsCount} Active Alerts` : "All Nominal"}
              badgeTone={criticalAlertsCount > 0 ? "warning" : "success"}
            />
            <RecommendationsAndAlertsSection
              cropId={selectedCropId}
              growthStage={selectedGrowthStage}
            />
          </section>

          {/* =====================================================================
              SECTION 8: HISTORICAL ANALYTICS & CSV EXPORT
             ===================================================================== */}
          <section id="section-history" aria-labelledby="history-section-heading" className="flex flex-col gap-gutter-md pt-4 border-t border-light-border dark:border-dark-border">
            <SectionHeading
              headingId="history-section-heading"
              title="Historical Analytics & Data Export"
              subtitle="Time-range telemetry curves, per-channel statistical summaries, and raw CSV download with UTC timestamps."
              badge="SQLITE ARCHIVE"
            />
            <div className="grid grid-cols-1 xl:grid-cols-12 gap-gutter-lg items-start">
              <div className="xl:col-span-8">
                <HistoryChart />
              </div>
              <div className="xl:col-span-4">
                <ExportPanel />
              </div>
            </div>
          </section>

          {/* =====================================================================
              SECTION 9: AI-POWERED AGRICULTURAL INSIGHTS
             ===================================================================== */}
          <section id="section-ai-insights" aria-labelledby="ai-insights-heading" className="flex flex-col gap-gutter-md pt-4 border-t border-light-border dark:border-dark-border">
            <SectionHeading
              headingId="ai-insights-heading"
              title="AI Insights"
              subtitle="Synthesized agronomic interpretation strictly grounded in recorded measurements and deterministic calculations, with non-AI fallback."
              badge="AI-GENERATED"
              badgeTone="success"
            />
            <AiInsightsPanel
              cropId={selectedCropId}
              growthStage={selectedGrowthStage}
              fieldId="default"
            />
          </section>

          {/* =====================================================================
              SECTION 10: AI ASSISTANT (MANUAL TWO-MODEL CHATBOT)
             ===================================================================== */}
          <section id="section-ai-chatbot" aria-labelledby="ai-assistant-heading" className="flex flex-col gap-gutter-md pt-4 border-t border-light-border dark:border-dark-border">
            <SectionHeading
              headingId="ai-assistant-heading"
              title="AI Assistant"
              subtitle="Context-aware agricultural advisor with shared conversation history and strict manual Gemini model selection (never auto-switched)."
              badge="MANUAL 2-MODEL"
              badgeTone="info"
            />
            <AiChatbotSection
              cropId={selectedCropId}
              growthStage={selectedGrowthStage}
              locationName={cropConfig?.location_name || "Greenhouse Sector Alpha"}
              fieldId="default"
            />
          </section>

          {/* =====================================================================
              SECTION 11: SETTINGS & DEVICE MANAGEMENT
             ===================================================================== */}
          <section id="section-settings" aria-labelledby="settings-section-heading" className="flex flex-col gap-gutter-md pt-4 border-t border-light-border dark:border-dark-border">
            <SectionHeading
              headingId="settings-section-heading"
              title="Settings & Device Management"
              subtitle="Operational alert envelopes, ESP32 USB serial status, station provisioning API keys, and backend AI configuration status."
              badge="ADMINISTRATION"
            />

            <div className="grid grid-cols-1 lg:grid-cols-12 gap-gutter-lg items-start">
              <div className="lg:col-span-7">
                <ThresholdsForm />
              </div>

              <div className="lg:col-span-5 flex flex-col gap-gutter-md">
                {/* Hardware & Device API Key Governance */}
                <section className="rounded-lg border border-light-border dark:border-dark-border bg-light-surface dark:bg-dark-surface p-5 flex flex-col gap-4">
                  <div className="flex items-center justify-between gap-2 border-b border-light-border dark:border-dark-border pb-3">
                    <div className="flex items-center gap-2">
                      <span className="material-symbols-outlined text-[20px] text-light-primary dark:text-dark-primary" aria-hidden="true">
                        memory
                      </span>
                      <h3 className="font-headline text-headline-sm text-light-on-surface dark:text-dark-on-surface">
                        ESP32 Serial &amp; Provisioning Key
                      </h3>
                    </div>
                    <UsbSerialBadge serial={serialStatus} />
                  </div>

                  <p className="font-body text-body-sm text-light-text-secondary dark:text-dark-text-secondary leading-relaxed">
                    Edge telemetry ingestion requires your station API key. Enter this key in the ESP32 setup portal (<code>AgriIntel-Setup</code>) or pair over USB serial.
                  </p>

                  <div className="rounded border border-light-border dark:border-dark-border bg-light-surface-section dark:bg-dark-surface-section p-3 font-mono">
                    <div className="text-mono-sm uppercase text-light-text-secondary dark:text-dark-text-secondary mb-1.5">
                      Station Provisioning Token
                    </div>
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-mono-md font-semibold text-light-on-surface dark:text-dark-on-surface truncate">
                        {deviceKey
                          ? `${deviceKey.slice(0, 10)}••••••••${deviceKey.slice(-6)}`
                          : "No key provisioned"}
                      </span>
                      <div className="flex items-center gap-1.5 shrink-0">
                        <Button
                          type="button"
                          variant="secondary"
                          onClick={handleCopyKey}
                          disabled={!deviceKey}
                          className="py-1 px-2.5 text-label-sm"
                        >
                          {copiedKey ? "Copied" : "Copy Key"}
                        </Button>
                        {role === "operator" && (
                          <Button
                            type="button"
                            variant="secondary"
                            onClick={handleRotateKey}
                            disabled={isRotatingKey}
                            className="py-1 px-2.5 text-label-sm text-warning"
                          >
                            {isRotatingKey ? "Rotating..." : "Rotate"}
                          </Button>
                        )}
                      </div>
                    </div>
                  </div>

                  <dl className="pt-2 border-t border-light-border dark:border-dark-border font-mono text-mono-sm space-y-2">
                    <div className="flex items-center justify-between gap-2">
                      <dt className="text-light-text-secondary dark:text-dark-text-secondary">Serial Port</dt>
                      <dd className="text-light-on-surface dark:text-dark-on-surface font-semibold">
                        {serialStatus?.port || "Auto-detect"}
                      </dd>
                    </div>
                    <div className="flex items-center justify-between gap-2">
                      <dt className="text-light-text-secondary dark:text-dark-text-secondary">Baud Rate</dt>
                      <dd className="text-light-on-surface dark:text-dark-on-surface tabular-nums">
                        {serialStatus?.baud_rate ?? 115200}
                      </dd>
                    </div>
                    <div className="flex items-center justify-between gap-2">
                      <dt className="text-light-text-secondary dark:text-dark-text-secondary">Last Packet</dt>
                      <dd className="text-light-on-surface dark:text-dark-on-surface tabular-nums">
                        {serialStatus?.last_reading_time
                          ? formatRelativeTime(serialStatus.last_reading_time)
                          : "None yet"}
                      </dd>
                    </div>
                    <div className="flex items-center justify-between gap-2">
                      <dt className="text-light-text-secondary dark:text-dark-text-secondary">Packets Accepted</dt>
                      <dd className="text-light-on-surface dark:text-dark-on-surface tabular-nums">
                        {serialStatus?.readings_count ?? 0}
                      </dd>
                    </div>
                  </dl>
                </section>

                {/* Backend AI & Account Governance */}
                <section className="rounded-lg border border-light-border dark:border-dark-border bg-light-surface dark:bg-dark-surface p-5 flex flex-col gap-3">
                  <div className="flex items-center justify-between gap-2 border-b border-light-border dark:border-dark-border pb-3">
                    <div className="flex items-center gap-2">
                      <span className="material-symbols-outlined text-[20px] text-light-primary dark:text-dark-primary" aria-hidden="true">
                        key
                      </span>
                      <h3 className="font-headline text-headline-sm text-light-on-surface dark:text-dark-on-surface">
                        AI Provider &amp; Account Session
                      </h3>
                    </div>
                    <span
                      className={`font-mono text-mono-sm px-2 py-0.5 rounded-xs ${aiStatus?.available
                          ? "bg-success-container text-on-success-container"
                          : "bg-warning-container text-on-warning-container"
                        }`}
                    >
                      {aiStatus?.available ? "CONFIGURED" : "UNCONFIGURED"}
                    </span>
                  </div>

                  <p className="font-body text-body-sm text-light-text-secondary dark:text-dark-text-secondary leading-relaxed">
                    Google Gemini credentials remain server-side only in <code>backend/.env</code> (<code>AI_PROVIDER=gemini</code>, <code>AI_API_KEY</code>) and are never stored in browser code.
                  </p>

                  <div className="pt-3 border-t border-light-border dark:border-dark-border flex items-center justify-between gap-3 flex-wrap">
                    <span className="font-mono text-mono-sm text-light-text-secondary dark:text-dark-text-secondary">
                      Signed in as <strong>{username}</strong> ({role})
                    </span>
                    <Button variant="danger" onClick={logout}>
                      Sign Out
                    </Button>
                  </div>
                </section>
              </div>
            </div>
          </section>

          {/* Footer */}
          <footer className="pt-6 border-t border-light-border dark:border-dark-border flex flex-col sm:flex-row items-center justify-between gap-2 text-body-sm text-light-text-secondary dark:text-dark-text-secondary">
            <div className="flex items-center gap-2">
              <AgroPredictMark size={20} />
              <span className="font-headline font-semibold text-light-on-surface dark:text-dark-on-surface">
                AgroPredict
              </span>
              <span>· Precision Agriculture &amp; Telemetry Platform</span>
            </div>
            <div className="font-mono text-mono-sm">
              Physical, Simulated &amp; External Data Provenance Preserved
            </div>
          </footer>
        </main>
      </div>
    </div>
  );
}
