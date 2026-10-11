import { useEffect, useState } from "react";
import { useAuth } from "../auth/AuthContext";
import { api } from "../api/endpoints";
import { useGreenhouseSocket } from "../hooks/useGreenhouseSocket";
import { Actuators } from "../components/Actuators";
import { AlertsPanel } from "../components/AlertsPanel";
import { ConnectionBadge } from "../components/ConnectionBadge";
import { ExportPanel } from "../components/ExportPanel";
import { HistoryChart } from "../components/HistoryChart";
import { LiveReadings } from "../components/LiveReadings";
import { CropIntelligencePanel } from "../components/CropIntelligencePanel";
import { WeatherAndForecast } from "../components/WeatherAndForecast";
import { ThemeToggle } from "../components/ThemeToggle";
import { ThresholdsForm } from "../components/ThresholdsForm";
import { Button } from "../components/ui/Button";

type NavSection = "geo" | "risk" | "array" | "clima" | "history" | "actuators";

export function Dashboard() {
  const { token, username, role, apiKey, logout } = useAuth();
  const { status } = useGreenhouseSocket(token ?? "");
  const [activeNav, setActiveNav] = useState<NavSection>("geo");
  const [deviceKey, setDeviceKey] = useState<string | null>(apiKey ?? null);
  const [copiedKey, setCopiedKey] = useState(false);

  useEffect(() => {
    if (!deviceKey && token) {
      api.me()
        .then((profile) => {
          if (profile.api_key) setDeviceKey(profile.api_key);
        })
        .catch(() => {});
    }
  }, [deviceKey, token]);

  const handleCopyKey = () => {
    if (deviceKey) {
      navigator.clipboard.writeText(deviceKey);
      setCopiedKey(true);
      setTimeout(() => setCopiedKey(false), 2000);
    }
  };

  const [isRotatingKey, setIsRotatingKey] = useState(false);

  const handleRotateKey = async () => {
    const confirmed = window.confirm(
      "Warning: Rotating your Device Key will immediately disconnect your physical ESP32 station until you reconfigure it with the new key in the setup portal. Continue?"
    );
    if (!confirmed) return;

    try {
      setIsRotatingKey(true);
      const res = await api.rotateApiKey();
      if (res.api_key) {
        setDeviceKey(res.api_key);
        alert("Device key rotated successfully! Reconfigure your ESP32 with the new key.");
      }
    } catch {
      alert("Failed to rotate device key. Please try again.");
    } finally {
      setIsRotatingKey(false);
    }
  };

  const scrollToSection = (id: string, navKey: NavSection) => {
    setActiveNav(navKey);
    const element = document.getElementById(id);
    if (element) {
      element.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  };

  return (
    <div className="min-h-screen bg-warm-100 dark:bg-[#0e1411] text-on-surface font-body antialiased relative">
      {/* 1. LEFT PERSISTENT SIDEBAR OPERATIONS DOCK (64px fixed) */}
      <aside className="fixed left-0 top-0 h-full w-16 bg-white dark:bg-[#121814] border-r border-warm-400/80 dark:border-[#222d26] z-50 flex flex-col justify-between items-center py-3 select-none shadow-xs">
        <div className="flex flex-col items-center w-full gap-3">
          {/* Top Logo / Emblem */}
          <div className="h-10 w-full flex items-center justify-center border-b border-warm-300 dark:border-[#222d26] pb-2">
            <div className="w-8 h-8 rounded-md bg-forest-50 dark:bg-forest-900/40 border border-forest-200 dark:border-forest-800 flex items-center justify-center text-forest-700 dark:text-forest-300 shadow-xs">
              <span className="material-symbols-outlined text-[20px]">potted_plant</span>
            </div>
          </div>

          {/* Functional Navigation Icons */}
          <nav className="flex flex-col items-center w-full gap-1">
            <button
              onClick={() => scrollToSection("cockpit-top", "geo")}
              className={`w-full h-11 flex flex-col items-center justify-center transition-colors group cursor-pointer ${
                activeNav === "geo"
                  ? "bg-forest-50 text-forest-700 dark:bg-forest-950/50 dark:text-forest-300 border-l-2 border-forest-600 dark:border-forest-400 font-semibold"
                  : "text-on-surface-variant hover:bg-warm-100 hover:text-on-surface dark:hover:bg-[#1a231e]"
              }`}
              title="Overview & Top"
            >
              <span className="material-symbols-outlined text-[19px]">dashboard</span>
              <span className="font-mono text-[9px] tracking-tight mt-0.5">GEO</span>
            </button>

            <button
              onClick={() => scrollToSection("risk-section", "risk")}
              className={`w-full h-11 flex flex-col items-center justify-center transition-colors group cursor-pointer ${
                activeNav === "risk"
                  ? "bg-forest-50 text-forest-700 dark:bg-forest-950/50 dark:text-forest-300 border-l-2 border-forest-600 dark:border-forest-400 font-semibold"
                  : "text-on-surface-variant hover:bg-warm-100 hover:text-on-surface dark:hover:bg-[#1a231e]"
              }`}
              title="Crop Intelligence Models"
            >
              <span className="material-symbols-outlined text-[19px]">psychology</span>
              <span className="font-mono text-[9px] tracking-tight mt-0.5">RISK</span>
            </button>

            <button
              onClick={() => scrollToSection("telemetry-section", "array")}
              className={`w-full h-11 flex flex-col items-center justify-center transition-colors group cursor-pointer ${
                activeNav === "array"
                  ? "bg-forest-50 text-forest-700 dark:bg-forest-950/50 dark:text-forest-300 border-l-2 border-forest-600 dark:border-forest-400 font-semibold"
                  : "text-on-surface-variant hover:bg-warm-100 hover:text-on-surface dark:hover:bg-[#1a231e]"
              }`}
              title="Live Telemetry Array"
            >
              <span className="material-symbols-outlined text-[19px]">sensors</span>
              <span className="font-mono text-[9px] tracking-tight mt-0.5">ARRAY</span>
            </button>

            <button
              onClick={() => scrollToSection("weather-section", "clima")}
              className={`w-full h-11 flex flex-col items-center justify-center transition-colors group cursor-pointer ${
                activeNav === "clima"
                  ? "bg-forest-50 text-forest-700 dark:bg-forest-950/50 dark:text-forest-300 border-l-2 border-forest-600 dark:border-forest-400 font-semibold"
                  : "text-on-surface-variant hover:bg-warm-100 hover:text-on-surface dark:hover:bg-[#1a231e]"
              }`}
              title="Climatology & Forecast"
            >
              <span className="material-symbols-outlined text-[19px]">cloud_sync</span>
              <span className="font-mono text-[9px] tracking-tight mt-0.5">CLIMA</span>
            </button>

            <button
              onClick={() => scrollToSection("history-section", "history")}
              className={`w-full h-11 flex flex-col items-center justify-center transition-colors group cursor-pointer ${
                activeNav === "history"
                  ? "bg-forest-50 text-forest-700 dark:bg-forest-950/50 dark:text-forest-300 border-l-2 border-forest-600 dark:border-forest-400 font-semibold"
                  : "text-on-surface-variant hover:bg-warm-100 hover:text-on-surface dark:hover:bg-[#1a231e]"
              }`}
              title="Historical Trends"
            >
              <span className="material-symbols-outlined text-[19px]">show_chart</span>
              <span className="font-mono text-[9px] tracking-tight mt-0.5">SERIES</span>
            </button>

            <button
              onClick={() => scrollToSection("actuators-section", "actuators")}
              className={`w-full h-11 flex flex-col items-center justify-center transition-colors group cursor-pointer ${
                activeNav === "actuators"
                  ? "bg-forest-50 text-forest-700 dark:bg-forest-950/50 dark:text-forest-300 border-l-2 border-forest-600 dark:border-forest-400 font-semibold"
                  : "text-on-surface-variant hover:bg-warm-100 hover:text-on-surface dark:hover:bg-[#1a231e]"
              }`}
              title="Controls & Actuators"
            >
              <span className="material-symbols-outlined text-[19px]">tune</span>
              <span className="font-mono text-[9px] tracking-tight mt-0.5">CTRL</span>
            </button>
          </nav>
        </div>

        {/* Bottom Rail Controls */}
        <div className="flex flex-col items-center w-full gap-2.5 pt-2 border-t border-warm-300 dark:border-[#222d26]">
          {/* User profile avatar badge */}
          <div
            className="flex flex-col items-center relative group cursor-default"
            title={`${username} (${role})`}
          >
            <div className="w-8 h-8 rounded-full bg-forest-50 dark:bg-forest-900/40 border border-forest-200 dark:border-forest-800 flex items-center justify-center text-forest-700 dark:text-forest-300 font-mono text-xs font-semibold shadow-xs">
              {username?.slice(0, 2).toUpperCase() || "OP"}
            </div>
            <span className="font-mono text-[8px] text-forest-700 dark:text-forest-400 mt-1 uppercase font-semibold">
              {role}
            </span>
          </div>
        </div>
      </aside>

      {/* 2. MAIN COCKPIT VIEWPORT (Offset by 64px left rail) */}
      <div className="pl-16">
        {/* TOP COCKPIT HEADER BAR (Fixed) */}
        <header className="fixed top-0 left-16 right-0 h-14 bg-white/95 dark:bg-[#121814]/95 backdrop-blur-sm border-b border-warm-400/80 dark:border-[#222d26] z-40 px-6 flex items-center justify-between gap-4 shadow-xs">
          <div className="flex items-center gap-4 min-w-0">
            <div className="flex flex-col justify-center min-w-0">
              <div className="flex items-center gap-2 text-xs font-medium text-forest-900 dark:text-warm-100 truncate">
                <span className="font-semibold text-forest-800 dark:text-forest-200">
                  Sector 04 · Smart Greenhouse Lab
                </span>
                <span className="text-warm-400">/</span>
                <span className="text-on-surface-variant truncate">Parcel Cluster #14B</span>
              </div>
              <div className="font-mono text-[10px] text-on-surface-variant flex items-center gap-2">
                <span>Lat 20.5937° N, Long 78.9629° E</span>
                <span>•</span>
                <span>Elevation 342m MSL</span>
              </div>
            </div>

            <div className="h-5 w-px bg-warm-300 dark:bg-[#222d26] hidden lg:block"></div>

            {/* Quick Section Jump Pills */}
            <div className="hidden xl:flex items-center bg-warm-100 dark:bg-[#161e19] p-1 rounded-md border border-warm-300 dark:border-[#27322a] font-mono text-[11px]">
              <button
                onClick={() => scrollToSection("telemetry-section", "array")}
                className="px-2.5 py-0.5 rounded text-on-surface-variant hover:text-forest-700 dark:hover:text-forest-300 transition-colors cursor-pointer"
              >
                Telemetry
              </button>
              <button
                onClick={() => scrollToSection("risk-section", "risk")}
                className="px-2.5 py-0.5 rounded text-on-surface-variant hover:text-forest-700 dark:hover:text-forest-300 transition-colors cursor-pointer"
              >
                Crop Risk
              </button>
              <button
                onClick={() => scrollToSection("weather-section", "clima")}
                className="px-2.5 py-0.5 rounded text-on-surface-variant hover:text-forest-700 dark:hover:text-forest-300 transition-colors cursor-pointer"
              >
                Synoptic Forecast
              </button>
              <button
                onClick={() => scrollToSection("history-section", "history")}
                className="px-2.5 py-0.5 rounded text-on-surface-variant hover:text-forest-700 dark:hover:text-forest-300 transition-colors cursor-pointer"
              >
                Historical Series
              </button>
            </div>
          </div>

          {/* Right Header Toolbar */}
          <div className="flex items-center gap-2.5 flex-shrink-0">
            <ConnectionBadge status={status} />

            {deviceKey && (
              <div
                className="hidden lg:flex items-center gap-1.5 px-2.5 py-1 bg-forest-50 dark:bg-forest-950/40 rounded-md border border-forest-200 dark:border-forest-800/80 font-mono text-[11px] text-forest-800 dark:text-forest-200"
                title="Enter this key in the ESP32 AgriIntel-Setup portal to pair your hardware station"
              >
                <span className="material-symbols-outlined text-[14px] text-forest-600 dark:text-forest-400">
                  vpn_key
                </span>
                <span className="text-[10px] text-forest-600 dark:text-forest-400 font-semibold tracking-wider uppercase">
                  Device Key:
                </span>
                <span className="font-mono text-xs">{deviceKey.slice(0, 6)}...{deviceKey.slice(-4)}</span>
                <button
                  type="button"
                  onClick={handleCopyKey}
                  className="ml-1 px-1.5 py-0.5 rounded bg-forest-100 dark:bg-forest-900 hover:bg-forest-200 dark:hover:bg-forest-800 text-[10px] text-forest-700 dark:text-forest-300 transition-colors cursor-pointer"
                >
                  {copiedKey ? "Copied" : "Copy"}
                </button>
                <button
                  type="button"
                  onClick={handleRotateKey}
                  disabled={isRotatingKey}
                  className="ml-1 px-1.5 py-0.5 rounded bg-warm-200 dark:bg-[#202b23] hover:bg-amber-100 dark:hover:bg-amber-950/60 hover:text-amber-800 dark:hover:text-amber-300 text-[10px] text-on-surface-variant transition-colors cursor-pointer"
                  title="Rotate Device API Key (invalidates old key)"
                >
                  {isRotatingKey ? "..." : "Rotate"}
                </button>
              </div>
            )}

            <div className="hidden md:flex items-center gap-1.5 px-2.5 py-1 bg-warm-100 dark:bg-[#1a231e] rounded-md border border-warm-300 dark:border-[#2a372f] font-mono text-[11px] text-on-surface">
              <span className="material-symbols-outlined text-[14px] text-forest-600 dark:text-forest-400">
                person
              </span>
              <span>{username}</span>
              <span className="text-on-surface-variant font-normal">({role})</span>
            </div>

            <ThemeToggle />

            <Button
              variant="secondary"
              onClick={logout}
              className="h-8 px-2.5 text-xs text-on-surface-variant hover:text-red-700 hover:bg-red-50 border border-warm-400/80 dark:border-[#2a372f]"
              title="Sign out of station"
            >
              <span className="material-symbols-outlined text-[16px]">logout</span>
              <span className="hidden sm:inline">Sign out</span>
            </Button>
          </div>
        </header>

        {/* MAIN BODY AREA */}
        <main className="relative pt-14 min-h-screen" id="cockpit-top">
          {/* SYSTEM STATUS BANNER */}
          <div className="w-full bg-white dark:bg-[#121814] px-6 py-2 border-b border-warm-400/80 dark:border-[#222d26] flex flex-wrap items-center justify-between gap-3 text-xs font-mono text-on-surface-variant">
            <div className="flex items-center gap-3 flex-wrap">
              <div className="flex items-center gap-1.5 text-forest-800 dark:text-forest-200 font-semibold">
                <span className="inline-block w-2 h-2 rounded-full bg-emerald-600"></span>
                <span>Active Canopy Monitoring Mesh</span>
              </div>
              <div className="hidden md:flex items-center gap-2 px-2 py-0.5 bg-warm-100 dark:bg-[#1a231e] rounded border border-warm-300 dark:border-[#27322a] text-[11px]">
                <span>ESP32 + In-situ Sensors</span>
                <span className="text-warm-400">•</span>
                <span className="text-forest-700 dark:text-forest-300 font-medium">Node Sync Active</span>
              </div>
            </div>
            <div className="flex items-center gap-3 text-[11px]">
              <span className="flex items-center gap-1">
                <span>Forecast Horizon:</span>
                <span className="text-forest-700 dark:text-forest-300 font-semibold">+72h (Open-Meteo)</span>
              </span>
              <span className="text-warm-400">•</span>
              <span>Sampling: 5s</span>
            </div>
          </div>

          {/* MAIN WORKSPACE GRID */}
          <div className="p-6 flex flex-col gap-6 pb-16 max-w-[1500px] mx-auto">
            {/* 1. CROP RISK INTELLIGENCE & FORECASTING */}
            <section id="risk-section">
              <CropIntelligencePanel />
            </section>

            {/* 2. SYNOPTIC CLIMATOLOGY & WEATHER FORECAST */}
            <section id="weather-section">
              <WeatherAndForecast />
            </section>

            {/* 3. IN-SITU TELEMETRY ARRAY */}
            <section id="telemetry-section">
              <LiveReadings />
            </section>

            {/* 4. HISTORICAL SYNTHESIS & RECENT ALERTS */}
            <section id="history-section" className="grid grid-cols-1 xl:grid-cols-12 gap-6">
              <div className="xl:col-span-8">
                <HistoryChart />
              </div>
              <div className="xl:col-span-4">
                <AlertsPanel />
              </div>
            </section>

            {/* 5. ACTUATORS & CSV EXPORT */}
            <section id="actuators-section" className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              <Actuators />
              <ExportPanel />
            </section>

            {/* 6. THRESHOLDS MANAGEMENT */}
            <section id="thresholds-section">
              <ThresholdsForm />
            </section>

            {/* FOOTER */}
            <footer className="pt-4 border-t border-warm-300 dark:border-[#222d26] flex flex-col sm:flex-row items-center justify-between gap-2 text-on-surface-variant font-mono text-[11px]">
              <div className="flex items-center gap-2">
                <span className="font-semibold text-forest-800 dark:text-forest-200">
                  Agricultural Intelligence Platform
                </span>
                <span>•</span>
                <span>v0.1.0 Precision Agriculture System</span>
              </div>
              <div>Autonomous Field Mesh Protocol · Data Provenance Verified</div>
            </footer>
          </div>
        </main>
      </div>
    </div>
  );
}
