import { useState, type FormEvent } from "react";
import { useAuth } from "../auth/AuthContext";
import { ApiError } from "../api/client";
import { RegisterForm } from "./RegisterForm";

export function LoginForm() {
  const { login } = useAuth();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState<string | undefined>();
  const [successNotice, setSuccessNotice] = useState<string | undefined>();
  const [submitting, setSubmitting] = useState(false);

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setError(undefined);
    setSuccessNotice(undefined);
    setSubmitting(true);
    try {
      await login(username, password);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Invalid username or password");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="relative min-h-screen w-full bg-warm-100 dark:bg-[#0e1411] font-body text-body-md text-on-surface antialiased flex flex-col justify-between selection:bg-forest-100 selection:text-forest-900">
      {/* Top Header Strip */}
      <header className="w-full bg-white/90 dark:bg-[#121814]/90 backdrop-blur-sm border-b border-warm-400/80 dark:border-[#222d26] px-6 py-3.5 shadow-xs">
        <div className="max-w-6xl mx-auto flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 rounded-md bg-forest-50 dark:bg-forest-900/40 border border-forest-200 dark:border-forest-800 flex items-center justify-center text-forest-700 dark:text-forest-300">
              <span className="material-symbols-outlined text-[20px]">potted_plant</span>
            </div>
            <div className="flex flex-col">
              <span className="font-headline text-sm font-semibold tracking-tight text-forest-800 dark:text-forest-200">
                Agricultural Intelligence Platform
              </span>
              <span className="font-mono text-[10px] text-on-surface-variant uppercase tracking-wider">
                Smart Greenhouse IoT &amp; Crop Risk System
              </span>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-forest-50 dark:bg-forest-950/40 border border-forest-200 dark:border-forest-800/60 font-mono text-[11px] text-forest-700 dark:text-forest-300">
              <span className="w-1.5 h-1.5 rounded-full bg-forest-600 dark:bg-forest-400"></span>
              Gateway Online
            </span>
          </div>
        </div>
      </header>

      {/* Main Split-Pane Layout */}
      <main className="flex-1 flex items-center justify-center px-4 sm:px-6 py-8 sm:py-12">
        <div className="w-full max-w-5xl mx-auto grid grid-cols-1 lg:grid-cols-12 gap-6 lg:gap-8 items-stretch">
          {/* LEFT PANE: Premium Agronomic Showcase (7 cols) */}
          <div className="lg:col-span-7 flex flex-col justify-between rounded-lg border border-warm-400/80 dark:border-[#243027] bg-white dark:bg-[#141c17] p-6 sm:p-8 shadow-xs">
            <div className="space-y-6">
              {/* Sector Title & Tag */}
              <div>
                <div className="inline-flex items-center gap-2 px-2.5 py-1 rounded-md bg-warm-200/80 dark:bg-[#1c2620] border border-warm-300 dark:border-[#2b382f] font-mono text-[11px] text-forest-700 dark:text-sage-300 mb-3">
                  <span className="material-symbols-outlined text-[15px] text-forest-600 dark:text-forest-400">
                    location_on
                  </span>
                  <span>Canopy Sector 04 · Hydro-Grid Node</span>
                </div>
                <h1 className="font-headline text-2xl sm:text-3xl font-semibold tracking-tight text-forest-900 dark:text-warm-100">
                  Precision Crop Health &amp; In-situ Monitoring
                </h1>
                <p className="mt-2 text-sm text-on-surface-variant leading-relaxed">
                  Continuous atmospheric analysis, soil telemetry, automated pathogen risk evaluation, and multi-sensor synchronisation.
                </p>
              </div>

              {/* Minimalist Topographic & Contour Map Vector */}
              <div className="relative rounded-md border border-warm-300 dark:border-[#253229] bg-warm-50 dark:bg-[#111713] p-4 overflow-hidden">
                <svg
                  className="w-full h-44 sm:h-52 opacity-85"
                  preserveAspectRatio="xMidYMid meet"
                  viewBox="0 0 500 220"
                >
                  {/* Subtle Grid Lines */}
                  <line stroke="#d8dcd3" strokeDasharray="3,3" strokeWidth="0.8" x1="0" x2="500" y1="55" y2="55" />
                  <line stroke="#d8dcd3" strokeDasharray="3,3" strokeWidth="0.8" x1="0" x2="500" y1="110" y2="110" />
                  <line stroke="#d8dcd3" strokeDasharray="3,3" strokeWidth="0.8" x1="0" x2="500" y1="165" y2="165" />
                  <line stroke="#d8dcd3" strokeDasharray="3,3" strokeWidth="0.8" x1="125" x2="125" y1="0" y2="220" />
                  <line stroke="#d8dcd3" strokeDasharray="3,3" strokeWidth="0.8" x1="250" x2="250" y1="0" y2="220" />
                  <line stroke="#d8dcd3" strokeDasharray="3,3" strokeWidth="0.8" x1="375" x2="375" y1="0" y2="220" />

                  {/* Topographic Isolines */}
                  <path
                    d="M 20,180 C 100,140 180,200 270,160 C 360,120 420,150 480,110"
                    fill="none"
                    stroke="#52796f"
                    strokeWidth="1.2"
                  />
                  <path
                    d="M 20,140 C 110,100 190,160 280,120 C 370,80 430,120 480,70"
                    fill="none"
                    stroke="#2d6a4f"
                    strokeWidth="1.4"
                  />
                  <path
                    d="M 20,100 C 110,60 190,120 290,80 C 380,40 430,80 480,40"
                    fill="none"
                    stroke="#84a98c"
                    strokeDasharray="2,2"
                    strokeWidth="1"
                  />

                  {/* Parcel Polygon & Station Marker */}
                  <polygon
                    points="140,70 230,50 270,110 180,130"
                    fill="#2d6a4f"
                    fillOpacity="0.08"
                    stroke="#2d6a4f"
                    strokeWidth="1.2"
                  />

                  {/* Active Sensor Node Pin */}
                  <circle cx="210" cy="85" r="4" fill="#1b4332" />
                  <circle cx="210" cy="85" r="8" fill="#1b4332" fillOpacity="0.2" />
                  <text x="225" y="89" fill="#1b4332" fontFamily="JetBrains Mono" fontSize="9" fontWeight="600">
                    STATION #04 [IN-SITU]
                  </text>

                  {/* Elevation Markers */}
                  <text x="40" y="174" fill="#52796f" fontFamily="JetBrains Mono" fontSize="8">
                    320m
                  </text>
                  <text x="40" y="134" fill="#2d6a4f" fontFamily="JetBrains Mono" fontSize="8">
                    340m
                  </text>
                  <text x="40" y="94" fill="#84a98c" fontFamily="JetBrains Mono" fontSize="8">
                    360m
                  </text>
                </svg>

                <div className="mt-3 flex items-center justify-between font-mono text-[10px] text-on-surface-variant border-t border-warm-300 dark:border-[#253229] pt-2">
                  <span>Coordinates: 20.5937° N, 78.9629° E</span>
                  <span>Elevation: 342m MSL</span>
                  <span>Mesh: ESP32 + LoRa</span>
                </div>
              </div>

              {/* Information-Rich Key Telemetry Strip */}
              <div className="grid grid-cols-3 gap-3">
                <div className="p-3 rounded-md border border-warm-300 dark:border-[#253229] bg-warm-100 dark:bg-[#161e19]">
                  <span className="block font-mono text-[10px] uppercase text-on-surface-variant">
                    Canopy Status
                  </span>
                  <span className="font-headline text-base font-semibold text-forest-800 dark:text-forest-200 mt-0.5 block">
                    Optimal
                  </span>
                  <span className="font-mono text-[10px] text-forest-600 dark:text-forest-400">
                    VPD 0.85 kPa
                  </span>
                </div>
                <div className="p-3 rounded-md border border-warm-300 dark:border-[#253229] bg-warm-100 dark:bg-[#161e19]">
                  <span className="block font-mono text-[10px] uppercase text-on-surface-variant">
                    Disease Risk
                  </span>
                  <span className="font-headline text-base font-semibold text-forest-800 dark:text-forest-200 mt-0.5 block">
                    Low
                  </span>
                  <span className="font-mono text-[10px] text-on-surface-variant">
                    Rice Blast: Nominal
                  </span>
                </div>
                <div className="p-3 rounded-md border border-warm-300 dark:border-[#253229] bg-warm-100 dark:bg-[#161e19]">
                  <span className="block font-mono text-[10px] uppercase text-on-surface-variant">
                    Synoptic Link
                  </span>
                  <span className="font-headline text-base font-semibold text-forest-800 dark:text-forest-200 mt-0.5 block">
                    Active
                  </span>
                  <span className="font-mono text-[10px] text-on-surface-variant">
                    +72h Forecast Sync
                  </span>
                </div>
              </div>
            </div>

            {/* Bottom Citation */}
            <div className="mt-6 pt-4 border-t border-warm-300 dark:border-[#243027] flex items-center justify-between text-xs text-on-surface-variant font-mono">
              <span>Smart Greenhouse Node v0.1.0</span>
              <span>Validated Agronomic Rules</span>
            </div>
          </div>

          {/* RIGHT PANE: Clean Minimalist Sign In / Registration Form (5 cols) */}
          <div className="lg:col-span-5 flex flex-col justify-between rounded-lg border border-warm-400/80 dark:border-[#243027] bg-white dark:bg-[#141c17] p-6 sm:p-8 shadow-xs">
            {mode === "register" ? (
              <RegisterForm
                onSwitchToLogin={() => {
                  setError(undefined);
                  setMode("login");
                }}
                onRegistered={(regUser) => {
                  setUsername(regUser);
                  setSuccessNotice("Account created successfully! Please sign in with your credentials.");
                }}
              />
            ) : (
              <div className="space-y-6">
                <div>
                  <h2 className="font-headline text-xl font-semibold tracking-tight text-forest-900 dark:text-warm-100">
                    Sign In
                  </h2>
                  <p className="mt-1 text-xs text-on-surface-variant">
                    Authenticate to view real-time readings, manage thresholds, and inspect crop risk models.
                  </p>
                </div>

                {successNotice && (
                  <div
                    role="status"
                    className="p-3 rounded-md bg-forest-50 dark:bg-forest-950/40 border border-forest-200 dark:border-forest-900/60 text-forest-800 dark:text-forest-200 text-xs flex items-center gap-2"
                  >
                    <span className="material-symbols-outlined text-[16px] text-forest-600 dark:text-forest-400">
                      check_circle
                    </span>
                    <span>{successNotice}</span>
                  </div>
                )}

                {/* Form */}
                <form onSubmit={onSubmit} className="space-y-4" data-testid="login-form">
                  {/* Field 1: Username */}
                  <div>
                    <label
                      htmlFor="workstationUsername"
                      className="block text-xs font-medium text-on-surface mb-1"
                    >
                      Username
                    </label>
                    <div className="relative">
                      <input
                        id="workstationUsername"
                        type="text"
                        autoComplete="username"
                        required
                        value={username}
                        onChange={(e) => setUsername(e.target.value)}
                        aria-label="Username"
                        placeholder="e.g. operator or analyst"
                        className="w-full rounded-md border border-warm-400/80 dark:border-[#2f3c34] bg-white dark:bg-[#101713] px-3 py-2 text-xs font-mono text-on-surface placeholder:text-warm-500/70 focus:border-forest-600 focus:outline-none focus:ring-1 focus:ring-forest-600 transition-colors shadow-xs"
                      />
                    </div>
                  </div>

                  {/* Field 2: Password */}
                  <div>
                    <div className="flex items-center justify-between mb-1">
                      <label
                        htmlFor="userPassword"
                        className="block text-xs font-medium text-on-surface"
                      >
                        Password
                      </label>
                      <span
                        className="text-[11px] text-warm-500 cursor-not-allowed select-none"
                        title="Self-service password recovery is disabled. Please contact the administrator."
                      >
                        Forgot password?
                      </span>
                    </div>
                    <div className="relative">
                      <input
                        id="userPassword"
                        type={showPassword ? "text" : "password"}
                        autoComplete="current-password"
                        required
                        value={password}
                        onChange={(e) => setPassword(e.target.value)}
                        aria-label="Password"
                        placeholder="••••••••••••"
                        className="w-full rounded-md border border-warm-400/80 dark:border-[#2f3c34] bg-white dark:bg-[#101713] pl-3 pr-9 py-2 text-xs font-mono text-on-surface placeholder:text-warm-500/70 focus:border-forest-600 focus:outline-none focus:ring-1 focus:ring-forest-600 transition-colors shadow-xs"
                      />
                      <button
                        type="button"
                        id="togglePasswordBtn"
                        aria-label="Toggle visibility"
                        onClick={() => setShowPassword((prev) => !prev)}
                        className="absolute right-2.5 top-1/2 -translate-y-1/2 text-warm-500 hover:text-on-surface transition-colors cursor-pointer"
                      >
                        <span className="material-symbols-outlined text-[17px]">
                          {showPassword ? "visibility_off" : "visibility"}
                        </span>
                      </button>
                    </div>
                  </div>

                  {/* Field 3: Remember workstation */}
                  <div className="flex items-center gap-2 pt-1">
                    <input
                      type="checkbox"
                      id="rememberDevice"
                      className="w-3.5 h-3.5 rounded border-warm-400 text-forest-600 focus:ring-forest-500 cursor-pointer"
                    />
                    <label htmlFor="rememberDevice" className="text-xs text-on-surface-variant cursor-pointer">
                      Remember this workstation
                    </label>
                  </div>

                  {/* Primary CTA Submit Button */}
                  <button
                    type="submit"
                    disabled={submitting}
                    className="w-full mt-2 bg-forest-600 hover:bg-forest-500 text-white text-xs font-semibold py-2.5 px-4 rounded-md shadow-xs border border-forest-700 flex items-center justify-center gap-2 transition-all active:scale-[0.99] disabled:opacity-50 cursor-pointer"
                  >
                    {submitting ? (
                      <>
                        <span className="material-symbols-outlined text-[16px] animate-spin">
                          progress_activity
                        </span>
                        <span>Authenticating...</span>
                      </>
                    ) : (
                      <>
                        <span className="material-symbols-outlined text-[16px]">login</span>
                        <span>Sign In</span>
                      </>
                    )}
                  </button>

                  {/* Error Alert Display */}
                  {error && (
                    <div
                      role="alert"
                      className="p-3 rounded-md bg-red-50 dark:bg-red-950/40 border border-red-200 dark:border-red-900/60 text-red-700 dark:text-red-300 text-xs flex items-center gap-2 mt-2"
                    >
                      <span className="material-symbols-outlined text-[16px] text-red-600 dark:text-red-400">
                        error
                      </span>
                      <span>{error}</span>
                    </div>
                  )}
                </form>

                {/* Registration notice */}
                <div className="pt-2 text-center text-xs text-on-surface-variant">
                  <span>Need an account? </span>
                  <button
                    type="button"
                    onClick={() => {
                      setError(undefined);
                      setSuccessNotice(undefined);
                      setMode("register");
                    }}
                    className="text-forest-700 dark:text-forest-400 font-medium hover:underline focus:outline-none cursor-pointer"
                  >
                    Create an account
                  </button>
                </div>
              </div>
            )}

            {/* Bottom Compliance Box */}
            <div className="mt-8 pt-4 border-t border-warm-300 dark:border-[#243027] text-[11px] text-on-surface-variant flex items-center justify-between font-mono">
              <span>Security: TLS 1.3 / JWT</span>
              <span>Station: SEC-04</span>
            </div>
          </div>
        </div>
      </main>

      {/* Footer */}
      <footer className="w-full py-4 text-center text-xs text-on-surface-variant font-mono border-t border-warm-400/60 dark:border-[#222d26]">
        Agricultural Intelligence Platform · Precision Field Telemetry &amp; Crop Analysis
      </footer>
    </div>
  );
}
