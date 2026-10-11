import { useState, type FormEvent } from "react";
import { api } from "../api/endpoints";
import { ApiError } from "../api/client";
import { useAuth } from "../auth/AuthContext";

interface RegisterFormProps {
  onSwitchToLogin: () => void;
  onRegistered?: (username: string) => void;
}

export function RegisterForm({ onSwitchToLogin, onRegistered }: RegisterFormProps) {
  const { login } = useAuth();
  const [fullName, setFullName] = useState("");
  const [username, setUsername] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);
  const [termsAccepted, setTermsAccepted] = useState(true);

  const [clientErrors, setClientErrors] = useState<Record<string, string>>({});
  const [serverError, setServerError] = useState<string | undefined>();
  const [successMessage, setSuccessMessage] = useState<string | undefined>();
  const [submitting, setSubmitting] = useState(false);

  // Live password validation checks
  const hasMinLength = password.length >= 8;
  const hasCases = /[a-z]/.test(password) && /[A-Z]/.test(password);
  const hasSymbolOrNum = /[0-9]/.test(password) || /[^a-zA-Z0-9]/.test(password);
  const passwordsMatch = confirmPassword.length > 0 && password === confirmPassword;
  const passwordMismatch = confirmPassword.length > 0 && password !== confirmPassword;

  function validate(): boolean {
    const errors: Record<string, string> = {};

    const cleanUser = username.trim();
    if (!cleanUser) {
      errors.username = "Username is required";
    } else if (cleanUser.length < 3) {
      errors.username = "Username must be at least 3 characters long";
    } else if (!/^[a-zA-Z0-9_\-]+$/.test(cleanUser)) {
      errors.username = "Username can only contain letters, numbers, underscores, and hyphens";
    }

    if (email.trim() && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) {
      errors.email = "Please enter a valid email address";
    }

    if (!password) {
      errors.password = "Password is required";
    } else if (password.length < 8) {
      errors.password = "Password must be at least 8 characters long";
    }

    if (!confirmPassword) {
      errors.confirmPassword = "Please confirm your password";
    } else if (password !== confirmPassword) {
      errors.confirmPassword = "Passwords do not match";
    }

    if (!termsAccepted) {
      errors.terms = "You must acknowledge telemetry governance terms";
    }

    setClientErrors(errors);
    return Object.keys(errors).length === 0;
  }

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setServerError(undefined);
    setSuccessMessage(undefined);

    if (!validate()) {
      return;
    }

    setSubmitting(true);
    try {
      const res = await api.register({
        username: username.trim(),
        password,
        full_name: fullName.trim() || undefined,
        email: email.trim() || undefined,
      });

      setSuccessMessage(res.message || "Account created successfully. Authenticating...");
      if (onRegistered) {
        onRegistered(username.trim());
      }

      // Automatically sign in the user
      try {
        await login(username.trim(), password);
      } catch {
        // If auto-login fails, redirect to sign-in screen
        setSuccessMessage("Account created successfully! Please sign in with your credentials.");
        setTimeout(() => {
          onSwitchToLogin();
        }, 1500);
      }
    } catch (err) {
      if (err instanceof ApiError) {
        setServerError(err.message);
      } else {
        setServerError("Registration failed. Please check your information and try again.");
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="space-y-5" data-testid="register-form">
      <div>
        <div className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded bg-forest-50 dark:bg-forest-950/40 border border-forest-200 dark:border-forest-800/60 font-mono text-[10px] text-forest-700 dark:text-forest-300 mb-2">
          <span className="material-symbols-outlined text-[13px]">person_add</span>
          <span>Public Operator &amp; Viewer Access</span>
        </div>
        <h2 className="font-headline text-xl font-semibold tracking-tight text-forest-900 dark:text-warm-100">
          Create an Account
        </h2>
        <p className="mt-1 text-xs text-on-surface-variant">
          Register to view field telemetry, track microclimate stability, and review automated disease risk models.
        </p>
      </div>

      <form onSubmit={onSubmit} className="space-y-3.5" noValidate>
        {/* Full Name Field */}
        <div>
          <label htmlFor="regFullName" className="block text-xs font-medium text-on-surface mb-1">
            Full Name <span className="text-on-surface-variant text-[11px] font-normal">(optional)</span>
          </label>
          <div className="relative">
            <input
              id="regFullName"
              type="text"
              autoComplete="name"
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              placeholder="e.g. Dr. Sarah Miller"
              className="w-full rounded-md border border-warm-400/80 dark:border-[#2f3c34] bg-white dark:bg-[#101713] px-3 py-2 text-xs font-mono text-on-surface placeholder:text-warm-500/70 focus:border-forest-600 focus:outline-none focus:ring-1 focus:ring-forest-600 transition-colors shadow-xs"
            />
          </div>
        </div>

        {/* Username Field */}
        <div>
          <label htmlFor="regUsername" className="block text-xs font-medium text-on-surface mb-1">
            Username <span className="text-red-500">*</span>
          </label>
          <div className="relative">
            <input
              id="regUsername"
              type="text"
              autoComplete="username"
              required
              value={username}
              onChange={(e) => {
                setUsername(e.target.value);
                if (clientErrors.username) {
                  setClientErrors((prev) => ({ ...prev, username: "" }));
                }
              }}
              placeholder="e.g. sarah_miller"
              className={`w-full rounded-md border ${
                clientErrors.username ? "border-red-500 dark:border-red-500" : "border-warm-400/80 dark:border-[#2f3c34]"
              } bg-white dark:bg-[#101713] px-3 py-2 text-xs font-mono text-on-surface placeholder:text-warm-500/70 focus:border-forest-600 focus:outline-none focus:ring-1 focus:ring-forest-600 transition-colors shadow-xs`}
            />
          </div>
          {clientErrors.username && (
            <p className="mt-1 text-[11px] text-red-600 dark:text-red-400 font-mono">
              {clientErrors.username}
            </p>
          )}
        </div>

        {/* Email Address Field */}
        <div>
          <label htmlFor="regEmail" className="block text-xs font-medium text-on-surface mb-1">
            Email Address <span className="text-on-surface-variant text-[11px] font-normal">(optional)</span>
          </label>
          <div className="relative">
            <input
              id="regEmail"
              type="email"
              autoComplete="email"
              value={email}
              onChange={(e) => {
                setEmail(e.target.value);
                if (clientErrors.email) {
                  setClientErrors((prev) => ({ ...prev, email: "" }));
                }
              }}
              placeholder="e.g. sarah.miller@crop-ai.org"
              className={`w-full rounded-md border ${
                clientErrors.email ? "border-red-500 dark:border-red-500" : "border-warm-400/80 dark:border-[#2f3c34]"
              } bg-white dark:bg-[#101713] px-3 py-2 text-xs font-mono text-on-surface placeholder:text-warm-500/70 focus:border-forest-600 focus:outline-none focus:ring-1 focus:ring-forest-600 transition-colors shadow-xs`}
            />
          </div>
          {clientErrors.email && (
            <p className="mt-1 text-[11px] text-red-600 dark:text-red-400 font-mono">
              {clientErrors.email}
            </p>
          )}
        </div>

        {/* Password Field */}
        <div>
          <label htmlFor="regPassword" className="block text-xs font-medium text-on-surface mb-1">
            Password <span className="text-red-500">*</span>
          </label>
          <div className="relative">
            <input
              id="regPassword"
              type={showPassword ? "text" : "password"}
              autoComplete="new-password"
              required
              value={password}
              onChange={(e) => {
                setPassword(e.target.value);
                if (clientErrors.password) {
                  setClientErrors((prev) => ({ ...prev, password: "" }));
                }
              }}
              placeholder="••••••••••••"
              className={`w-full rounded-md border ${
                clientErrors.password ? "border-red-500 dark:border-red-500" : "border-warm-400/80 dark:border-[#2f3c34]"
              } bg-white dark:bg-[#101713] pl-3 pr-9 py-2 text-xs font-mono text-on-surface placeholder:text-warm-500/70 focus:border-forest-600 focus:outline-none focus:ring-1 focus:ring-forest-600 transition-colors shadow-xs`}
            />
            <button
              type="button"
              id="toggleRegPasswordBtn"
              aria-label="Toggle password visibility"
              onClick={() => setShowPassword((prev) => !prev)}
              className="absolute right-2.5 top-1/2 -translate-y-1/2 text-warm-500 hover:text-on-surface transition-colors cursor-pointer"
            >
              <span className="material-symbols-outlined text-[17px]">
                {showPassword ? "visibility_off" : "visibility"}
              </span>
            </button>
          </div>
          {clientErrors.password && (
            <p className="mt-1 text-[11px] text-red-600 dark:text-red-400 font-mono">
              {clientErrors.password}
            </p>
          )}

          {/* Password complexity checklist */}
          <div className="mt-2 p-2 rounded bg-warm-50 dark:bg-[#111713] border border-warm-300 dark:border-[#243027] text-[10px] font-mono grid grid-cols-3 gap-1">
            <span className={`inline-flex items-center gap-1 ${hasMinLength ? "text-forest-700 dark:text-forest-300 font-medium" : "text-on-surface-variant"}`}>
              <span className="material-symbols-outlined text-[13px]">
                {hasMinLength ? "check_circle" : "radio_button_unchecked"}
              </span>
              ≥ 8 chars
            </span>
            <span className={`inline-flex items-center gap-1 ${hasCases ? "text-forest-700 dark:text-forest-300 font-medium" : "text-on-surface-variant"}`}>
              <span className="material-symbols-outlined text-[13px]">
                {hasCases ? "check_circle" : "radio_button_unchecked"}
              </span>
              A-z cases
            </span>
            <span className={`inline-flex items-center gap-1 ${hasSymbolOrNum ? "text-forest-700 dark:text-forest-300 font-medium" : "text-on-surface-variant"}`}>
              <span className="material-symbols-outlined text-[13px]">
                {hasSymbolOrNum ? "check_circle" : "radio_button_unchecked"}
              </span>
              0-9 / symbol
            </span>
          </div>
        </div>

        {/* Confirm Password Field */}
        <div>
          <div className="flex items-center justify-between mb-1">
            <label htmlFor="regConfirmPassword" className="block text-xs font-medium text-on-surface">
              Confirm Password <span className="text-red-500">*</span>
            </label>
            {confirmPassword.length > 0 && (
              <span
                className={`text-[10px] font-mono ${
                  passwordsMatch
                    ? "text-forest-700 dark:text-forest-400"
                    : "text-red-600 dark:text-red-400"
                }`}
              >
                {passwordsMatch ? "Passwords match" : "Does not match"}
              </span>
            )}
          </div>
          <div className="relative">
            <input
              id="regConfirmPassword"
              type={showConfirmPassword ? "text" : "password"}
              autoComplete="new-password"
              required
              value={confirmPassword}
              onChange={(e) => {
                setConfirmPassword(e.target.value);
                if (clientErrors.confirmPassword) {
                  setClientErrors((prev) => ({ ...prev, confirmPassword: "" }));
                }
              }}
              placeholder="••••••••••••"
              className={`w-full rounded-md border ${
                clientErrors.confirmPassword || passwordMismatch
                  ? "border-red-500 dark:border-red-500"
                  : "border-warm-400/80 dark:border-[#2f3c34]"
              } bg-white dark:bg-[#101713] pl-3 pr-9 py-2 text-xs font-mono text-on-surface placeholder:text-warm-500/70 focus:border-forest-600 focus:outline-none focus:ring-1 focus:ring-forest-600 transition-colors shadow-xs`}
            />
            <button
              type="button"
              id="toggleRegConfirmPasswordBtn"
              aria-label="Toggle confirm visibility"
              onClick={() => setShowConfirmPassword((prev) => !prev)}
              className="absolute right-2.5 top-1/2 -translate-y-1/2 text-warm-500 hover:text-on-surface transition-colors cursor-pointer"
            >
              <span className="material-symbols-outlined text-[17px]">
                {showConfirmPassword ? "visibility_off" : "visibility"}
              </span>
            </button>
          </div>
          {clientErrors.confirmPassword && (
            <p className="mt-1 text-[11px] text-red-600 dark:text-red-400 font-mono">
              {clientErrors.confirmPassword}
            </p>
          )}
        </div>

        {/* Telemetry governance acknowledgment */}
        <div className="flex items-start gap-2 pt-1">
          <input
            type="checkbox"
            id="termsGovernance"
            checked={termsAccepted}
            onChange={(e) => {
              setTermsAccepted(e.target.checked);
              if (clientErrors.terms) {
                setClientErrors((prev) => ({ ...prev, terms: "" }));
              }
            }}
            className="w-3.5 h-3.5 mt-0.5 rounded border-warm-400 text-forest-600 focus:ring-forest-500 cursor-pointer"
          />
          <label htmlFor="termsGovernance" className="text-[11px] text-on-surface-variant cursor-pointer">
            I acknowledge field telemetry data governance and usage policies.
          </label>
        </div>
        {clientErrors.terms && (
          <p className="text-[11px] text-red-600 dark:text-red-400 font-mono">
            {clientErrors.terms}
          </p>
        )}

        {/* Server Error Alert */}
        {serverError && (
          <div
            role="alert"
            className="p-3 rounded-md bg-red-50 dark:bg-red-950/40 border border-red-200 dark:border-red-900/60 text-red-700 dark:text-red-300 text-xs flex items-center gap-2 mt-2"
          >
            <span className="material-symbols-outlined text-[16px] text-red-600 dark:text-red-400">
              error
            </span>
            <span>{serverError}</span>
          </div>
        )}

        {/* Success Alert */}
        {successMessage && (
          <div
            role="status"
            className="p-3 rounded-md bg-forest-50 dark:bg-forest-950/40 border border-forest-200 dark:border-forest-900/60 text-forest-800 dark:text-forest-200 text-xs flex items-center gap-2 mt-2"
          >
            <span className="material-symbols-outlined text-[16px] text-forest-600 dark:text-forest-400">
              check_circle
            </span>
            <span>{successMessage}</span>
          </div>
        )}

        {/* Submit Button */}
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
              <span>Creating account...</span>
            </>
          ) : (
            <>
              <span className="material-symbols-outlined text-[16px]">how_to_reg</span>
              <span>Create Account</span>
            </>
          )}
        </button>
      </form>

      {/* Switch back to Sign In */}
      <div className="pt-2 text-center text-xs text-on-surface-variant">
        <span>Already have an account? </span>
        <button
          type="button"
          onClick={onSwitchToLogin}
          className="text-forest-700 dark:text-forest-400 font-semibold hover:underline focus:outline-none cursor-pointer"
        >
          Sign in
        </button>
      </div>
    </div>
  );
}
