import { useState, type FormEvent } from "react";
import { useAuth } from "../auth/AuthContext";
import { ApiError } from "../api/client";
import { RegisterForm } from "./RegisterForm";
import { ThemeToggle } from "./ThemeToggle";
import { AgroPredictMark } from "./ui/AgroPredictMark";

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
    <div className="relative min-h-screen w-full bg-light-background dark:bg-dark-background font-body text-body-md text-light-on-background dark:text-dark-on-background antialiased flex flex-col justify-between">
      {/* Sticky Top Header */}
      <header className="w-full h-16 bg-light-surface dark:bg-dark-surface border-b border-light-border dark:border-dark-border px-4 sm:px-6 flex items-center">
        <div className="max-w-6xl w-full mx-auto flex items-center justify-between gap-4">
          <div className="flex items-center gap-2.5 min-w-0">
            <AgroPredictMark size={30} />
            <div className="flex flex-col min-w-0">
              <span className="font-headline text-headline-sm text-light-on-surface dark:text-dark-on-surface tracking-tight truncate">
                AgroPredict
              </span>
              <span className="font-mono text-mono-sm text-light-text-secondary dark:text-dark-text-secondary truncate">
                Precision Agriculture &amp; Telemetry Platform
              </span>
            </div>
          </div>

          <div className="flex items-center gap-2.5 shrink-0">
            <span className="hidden sm:inline-flex items-center gap-1.5 px-2.5 py-1 rounded bg-success-container text-on-success-container font-mono text-mono-sm">
              <span className="w-2 h-2 rounded-full bg-success" aria-hidden="true" />
              <span>Gateway Ready</span>
            </span>
            <ThemeToggle />
          </div>
        </div>
      </header>

      {/* Main Two-Column Auth Workspace */}
      <main className="flex-1 flex items-center justify-center px-4 sm:px-6 py-8 sm:py-12">
        <div className="w-full max-w-5xl mx-auto grid grid-cols-1 lg:grid-cols-12 gap-6 lg:gap-8 items-stretch">
          {/* LEFT PANE: Scientific Platform Overview (7 cols) */}
          <section className="lg:col-span-7 flex flex-col justify-between rounded-lg border border-light-border dark:border-dark-border bg-light-surface dark:bg-dark-surface p-6 sm:p-8">
            <div className="space-y-6">
              <div>
                <div className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded bg-light-primary-container dark:bg-dark-primary-container text-light-on-primary-container dark:text-dark-on-primary-container font-mono text-mono-sm mb-3">
                  <span className="material-symbols-outlined text-[15px]" aria-hidden="true">
                    sensors
                  </span>
                  <span>ESP32 Telemetry · Open-Meteo · Deterministic Modeling</span>
                </div>
                <h1 className="font-headline text-headline-lg sm:text-[28px] sm:leading-[36px] text-light-on-surface dark:text-dark-on-surface text-balance">
                  Field Telemetry, Crop Disease Suitability &amp; Irrigation Decision Support
                </h1>
                <p className="mt-2.5 text-body-md text-light-text-secondary dark:text-dark-text-secondary text-pretty">
                  Monitor in-situ hardware measurements alongside synoptic weather forecasts, transparent environmental disease suitability scoring, and FAO-56 evapotranspiration modeling.
                </p>
              </div>

              {/* Technical Telemetry Schematic Illustration */}
              <div className="rounded-md border border-light-border dark:border-dark-border bg-light-surface-section dark:bg-dark-surface-section p-4 overflow-hidden">
                <svg
                  className="w-full h-44 sm:h-48"
                  preserveAspectRatio="xMidYMid meet"
                  viewBox="0 0 500 200"
                  aria-label="Field monitoring grid schematic"
                >
                  <line stroke="currentColor" strokeOpacity="0.12" strokeDasharray="3,3" strokeWidth="0.8" x1="0" x2="500" y1="50" y2="50" />
                  <line stroke="currentColor" strokeOpacity="0.12" strokeDasharray="3,3" strokeWidth="0.8" x1="0" x2="500" y1="100" y2="100" />
                  <line stroke="currentColor" strokeOpacity="0.12" strokeDasharray="3,3" strokeWidth="0.8" x1="0" x2="500" y1="150" y2="150" />
                  <line stroke="currentColor" strokeOpacity="0.12" strokeDasharray="3,3" strokeWidth="0.8" x1="125" x2="125" y1="0" y2="200" />
                  <line stroke="currentColor" strokeOpacity="0.12" strokeDasharray="3,3" strokeWidth="0.8" x1="250" x2="250" y1="0" y2="200" />
                  <line stroke="currentColor" strokeOpacity="0.12" strokeDasharray="3,3" strokeWidth="0.8" x1="375" x2="375" y1="0" y2="200" />

                  <path
                    d="M 20,165 C 100,130 180,180 270,145 C 360,110 420,140 480,100"
                    fill="none"
                    stroke="#68736D"
                    strokeWidth="1.25"
                  />
                  <path
                    d="M 20,130 C 110,95 190,145 280,110 C 370,75 430,110 480,65"
                    fill="none"
                    stroke="#245C42"
                    strokeWidth="1.75"
                  />
                  <path
                    d="M 20,90 C 110,55 190,105 290,70 C 380,35 430,70 480,35"
                    fill="none"
                    stroke="#477A91"
                    strokeDasharray="3,3"
                    strokeWidth="1.25"
                  />

                  <polygon
                    points="145,65 235,45 275,100 185,120"
                    fill="#245C42"
                    fillOpacity="0.09"
                    stroke="#245C42"
                    strokeWidth="1.4"
                  />

                  <circle cx="212" cy="80" r="4.5" fill="#245C42" />
                  <circle cx="212" cy="80" r="9" fill="#245C42" fillOpacity="0.18" />
                  <text x="228" y="84" fill="#245C42" fontFamily="Source Code Pro, monospace" fontSize="10" fontWeight="600">
                    ESP32 NODE · DEVKIT V1
                  </text>
                  <text x="28" y="158" fill="#68736D" fontFamily="Source Code Pro, monospace" fontSize="9">
                    BMP280 / BH1750 / HW-103
                  </text>
                  <text x="28" y="54" fill="#477A91" fontFamily="Source Code Pro, monospace" fontSize="9">
                    OPEN-METEO NWP +72H
                  </text>
                </svg>

                <div className="mt-3 pt-2.5 border-t border-light-border dark:border-dark-border flex flex-wrap items-center justify-between gap-2 font-mono text-mono-sm text-light-text-secondary dark:text-dark-text-secondary">
                  <span>Hardware: USB Serial &amp; HTTP Mesh</span>
                  <span>Provenance: Physical vs. Simulated Separated</span>
                </div>
              </div>

              {/* Capability Highlights */}
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                <div className="p-3.5 rounded bg-light-surface-section dark:bg-dark-surface-section border border-light-border dark:border-dark-border">
                  <span className="block font-mono text-mono-sm uppercase text-light-text-secondary dark:text-dark-text-secondary">
                    Crop Profiles
                  </span>
                  <span className="font-headline text-headline-sm text-light-on-surface dark:text-dark-on-surface mt-1 block">
                    4 Crops · 16 Pathogens
                  </span>
                  <span className="font-body text-body-sm text-light-text-secondary dark:text-dark-text-secondary">
                    Rice, Wheat, Maize, Sugarcane
                  </span>
                </div>
                <div className="p-3.5 rounded bg-light-surface-section dark:bg-dark-surface-section border border-light-border dark:border-dark-border">
                  <span className="block font-mono text-mono-sm uppercase text-light-text-secondary dark:text-dark-text-secondary">
                    Water Balance
                  </span>
                  <span className="font-headline text-headline-sm text-light-on-surface dark:text-dark-on-surface mt-1 block">
                    FAO-56 &amp; Kc
                  </span>
                  <span className="font-body text-body-sm text-light-text-secondary dark:text-dark-text-secondary">
                    ET0, ETc &amp; 3-day deficit
                  </span>
                </div>
                <div className="p-3.5 rounded bg-light-surface-section dark:bg-dark-surface-section border border-light-border dark:border-dark-border">
                  <span className="block font-mono text-mono-sm uppercase text-light-text-secondary dark:text-dark-text-secondary">
                    AI Advisor
                  </span>
                  <span className="font-headline text-headline-sm text-light-on-surface dark:text-dark-on-surface mt-1 block">
                    Gemini Dual-Model
                  </span>
                  <span className="font-body text-body-sm text-light-text-secondary dark:text-dark-text-secondary">
                    Controlled DB &amp; chat context
                  </span>
                </div>
              </div>
            </div>

            <div className="mt-6 pt-4 border-t border-light-border dark:border-dark-border flex flex-wrap items-center justify-between gap-2 text-body-sm text-light-text-secondary dark:text-dark-text-secondary font-mono">
              <span>AgroPredict Workbench</span>
              <span>Scientific Suitability ≠ Diagnosis</span>
            </div>
          </section>

          {/* RIGHT PANE: Sign In / Register Card (5 cols) */}
          <section className="lg:col-span-5 flex flex-col justify-between rounded-lg border border-light-border dark:border-dark-border bg-light-surface dark:bg-dark-surface p-6 sm:p-8">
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
                  <h2 className="font-headline text-headline-lg text-light-on-surface dark:text-dark-on-surface">
                    Sign In
                  </h2>
                  <p className="mt-1 text-body-sm text-light-text-secondary dark:text-dark-text-secondary">
                    Authenticate to monitor live ESP32 readings, crop suitability models, and irrigation advisories.
                  </p>
                </div>

                {successNotice && (
                  <div
                    role="status"
                    className="p-3 rounded bg-success-container text-on-success-container border border-light-border dark:border-dark-border text-body-sm flex items-center gap-2"
                  >
                    <span className="material-symbols-outlined text-[18px] shrink-0" aria-hidden="true">
                      check_circle
                    </span>
                    <span>{successNotice}</span>
                  </div>
                )}

                <form onSubmit={onSubmit} className="space-y-4" data-testid="login-form">
                  <div>
                    <label
                      htmlFor="workstationUsername"
                      className="block font-label text-label-md text-light-on-surface dark:text-dark-on-surface mb-1.5"
                    >
                      Username
                    </label>
                    <input
                      id="workstationUsername"
                      type="text"
                      autoComplete="username"
                      required
                      value={username}
                      onChange={(e) => setUsername(e.target.value)}
                      aria-label="Username"
                      placeholder="e.g. operator or analyst"
                      className="w-full rounded border border-light-border dark:border-dark-border bg-light-surface dark:bg-dark-background px-3 py-2.5 font-mono text-mono-md text-light-on-surface dark:text-dark-on-surface placeholder:text-light-text-muted dark:placeholder:text-dark-text-muted focus:border-light-primary dark:focus:border-dark-primary focus:outline-none focus:ring-1 focus:ring-light-primary transition-colors duration-state-change"
                    />
                  </div>

                  <div>
                    <div className="flex items-center justify-between mb-1.5">
                      <label
                        htmlFor="userPassword"
                        className="block font-label text-label-md text-light-on-surface dark:text-dark-on-surface"
                      >
                        Password
                      </label>
                      <span
                        className="font-body text-label-sm text-light-text-muted dark:text-dark-text-muted cursor-not-allowed select-none"
                        title="Self-service password recovery is disabled. Contact the station administrator."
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
                        className="w-full rounded border border-light-border dark:border-dark-border bg-light-surface dark:bg-dark-background pl-3 pr-10 py-2.5 font-mono text-mono-md text-light-on-surface dark:text-dark-on-surface placeholder:text-light-text-muted dark:placeholder:text-dark-text-muted focus:border-light-primary dark:focus:border-dark-primary focus:outline-none focus:ring-1 focus:ring-light-primary transition-colors duration-state-change"
                      />
                      <button
                        type="button"
                        id="togglePasswordBtn"
                        aria-label="Toggle visibility"
                        onClick={() => setShowPassword((prev) => !prev)}
                        className="absolute right-2.5 top-1/2 -translate-y-1/2 text-light-text-secondary dark:text-dark-text-secondary hover:text-light-on-surface dark:hover:text-dark-on-surface cursor-pointer p-1"
                      >
                        <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
                          {showPassword ? "visibility_off" : "visibility"}
                        </span>
                      </button>
                    </div>
                  </div>

                  <div className="flex items-center gap-2 pt-0.5">
                    <input
                      type="checkbox"
                      id="rememberDevice"
                      className="w-4 h-4 rounded border-light-border dark:border-dark-border text-light-primary focus:ring-light-primary cursor-pointer"
                    />
                    <label
                      htmlFor="rememberDevice"
                      className="text-body-sm text-light-text-secondary dark:text-dark-text-secondary cursor-pointer"
                    >
                      Remember this workstation
                    </label>
                  </div>

                  <button
                    type="submit"
                    disabled={submitting}
                    className="w-full mt-2 bg-light-primary hover:bg-deep-green dark:bg-dark-primary dark:hover:bg-dark-primary/90 text-light-on-primary dark:text-dark-on-primary font-label text-label-lg py-2.5 px-4 rounded flex items-center justify-center gap-2 transition-colors duration-state-change disabled:opacity-50 cursor-pointer"
                  >
                    {submitting ? (
                      <>
                        <span className="material-symbols-outlined text-[18px] animate-spin" aria-hidden="true">
                          progress_activity
                        </span>
                        <span>Authenticating...</span>
                      </>
                    ) : (
                      <>
                        <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
                          login
                        </span>
                        <span>Sign In</span>
                      </>
                    )}
                  </button>

                  {error && (
                    <div
                      role="alert"
                      className="p-3 rounded bg-critical-container text-on-critical-container border border-critical/30 text-body-sm flex items-center gap-2"
                    >
                      <span className="material-symbols-outlined text-[18px] shrink-0" aria-hidden="true">
                        error
                      </span>
                      <span>{error}</span>
                    </div>
                  )}
                </form>

                <div className="pt-2 text-center text-body-sm text-light-text-secondary dark:text-dark-text-secondary">
                  <span>Need an account? </span>
                  <button
                    type="button"
                    onClick={() => {
                      setError(undefined);
                      setSuccessNotice(undefined);
                      setMode("register");
                    }}
                    className="text-light-primary dark:text-dark-primary font-label font-semibold hover:underline focus:outline-none cursor-pointer"
                  >
                    Create an account
                  </button>
                </div>
              </div>
            )}

            <div className="mt-8 pt-4 border-t border-light-border dark:border-dark-border text-mono-sm text-light-text-secondary dark:text-dark-text-secondary flex items-center justify-between font-mono">
              <span>Auth: Bearer JWT</span>
              <span>AgroPredict Gateway</span>
            </div>
          </section>
        </div>
      </main>

      <footer className="w-full py-4 px-4 text-center text-body-sm text-light-text-secondary dark:text-dark-text-secondary font-body border-t border-light-border dark:border-dark-border bg-light-surface dark:bg-dark-surface">
        AgroPredict — Precision Agriculture, Physical Telemetry &amp; Crop Suitability Intelligence
      </footer>
    </div>
  );
}
