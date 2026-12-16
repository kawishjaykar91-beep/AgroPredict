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
    } else if (!/^[a-zA-Z0-9_-]+$/.test(cleanUser)) {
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

      try {
        await login(username.trim(), password);
      } catch {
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
        <div className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded bg-light-primary-container dark:bg-dark-primary-container text-light-on-primary-container dark:text-dark-on-primary-container font-mono text-mono-sm mb-2">
          <span className="material-symbols-outlined text-[14px]" aria-hidden="true">
            person_add
          </span>
          <span>AgroPredict Member Access</span>
        </div>
        <h2 className="font-headline text-headline-lg text-light-on-surface dark:text-dark-on-surface">
          Create an Account
        </h2>
        <p className="mt-1 text-body-sm text-light-text-secondary dark:text-dark-text-secondary">
          Register to monitor field telemetry, weather forecasts, and crop suitability assessments.
        </p>
      </div>

      <form onSubmit={onSubmit} className="space-y-3.5" noValidate>
        <div>
          <label
            htmlFor="regFullName"
            className="block font-label text-label-md text-light-on-surface dark:text-dark-on-surface mb-1"
          >
            Full Name{" "}
            <span className="text-light-text-secondary dark:text-dark-text-secondary font-body font-normal">
              (optional)
            </span>
          </label>
          <input
            id="regFullName"
            type="text"
            autoComplete="name"
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
            placeholder="e.g. Dr. Sarah Miller"
            className="w-full rounded border border-light-border dark:border-dark-border bg-light-surface dark:bg-dark-background px-3 py-2 font-mono text-mono-md text-light-on-surface dark:text-dark-on-surface placeholder:text-light-text-muted dark:placeholder:text-dark-text-muted focus:border-light-primary focus:outline-none focus:ring-1 focus:ring-light-primary"
          />
        </div>

        <div>
          <label
            htmlFor="regUsername"
            className="block font-label text-label-md text-light-on-surface dark:text-dark-on-surface mb-1"
          >
            Username <span className="text-critical">*</span>
          </label>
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
            className={`w-full rounded border ${
              clientErrors.username
                ? "border-critical"
                : "border-light-border dark:border-dark-border"
            } bg-light-surface dark:bg-dark-background px-3 py-2 font-mono text-mono-md text-light-on-surface dark:text-dark-on-surface placeholder:text-light-text-muted focus:border-light-primary focus:outline-none focus:ring-1 focus:ring-light-primary`}
          />
          {clientErrors.username && (
            <p className="mt-1 text-mono-sm text-critical font-mono">{clientErrors.username}</p>
          )}
        </div>

        <div>
          <label
            htmlFor="regEmail"
            className="block font-label text-label-md text-light-on-surface dark:text-dark-on-surface mb-1"
          >
            Email Address{" "}
            <span className="text-light-text-secondary dark:text-dark-text-secondary font-body font-normal">
              (optional)
            </span>
          </label>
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
            placeholder="e.g. sarah.miller@agropredict.org"
            className={`w-full rounded border ${
              clientErrors.email
                ? "border-critical"
                : "border-light-border dark:border-dark-border"
            } bg-light-surface dark:bg-dark-background px-3 py-2 font-mono text-mono-md text-light-on-surface dark:text-dark-on-surface placeholder:text-light-text-muted focus:border-light-primary focus:outline-none focus:ring-1 focus:ring-light-primary`}
          />
          {clientErrors.email && (
            <p className="mt-1 text-mono-sm text-critical font-mono">{clientErrors.email}</p>
          )}
        </div>

        <div>
          <label
            htmlFor="regPassword"
            className="block font-label text-label-md text-light-on-surface dark:text-dark-on-surface mb-1"
          >
            Password <span className="text-critical">*</span>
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
              className={`w-full rounded border ${
                clientErrors.password
                  ? "border-critical"
                  : "border-light-border dark:border-dark-border"
              } bg-light-surface dark:bg-dark-background pl-3 pr-10 py-2 font-mono text-mono-md text-light-on-surface dark:text-dark-on-surface placeholder:text-light-text-muted focus:border-light-primary focus:outline-none focus:ring-1 focus:ring-light-primary`}
            />
            <button
              type="button"
              id="toggleRegPasswordBtn"
              aria-label="Toggle password visibility"
              onClick={() => setShowPassword((prev) => !prev)}
              className="absolute right-2.5 top-1/2 -translate-y-1/2 text-light-text-secondary dark:text-dark-text-secondary hover:text-light-on-surface cursor-pointer p-1"
            >
              <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
                {showPassword ? "visibility_off" : "visibility"}
              </span>
            </button>
          </div>
          {clientErrors.password && (
            <p className="mt-1 text-mono-sm text-critical font-mono">{clientErrors.password}</p>
          )}

          <div className="mt-2 p-2 rounded bg-light-surface-section dark:bg-dark-surface-section border border-light-border dark:border-dark-border text-mono-sm font-mono grid grid-cols-3 gap-1">
            <span
              className={`inline-flex items-center gap-1 ${
                hasMinLength
                  ? "text-success dark:text-dark-primary font-semibold"
                  : "text-light-text-secondary dark:text-dark-text-secondary"
              }`}
            >
              <span className="material-symbols-outlined text-[14px]" aria-hidden="true">
                {hasMinLength ? "check_circle" : "radio_button_unchecked"}
              </span>
              ≥ 8 chars
            </span>
            <span
              className={`inline-flex items-center gap-1 ${
                hasCases
                  ? "text-success dark:text-dark-primary font-semibold"
                  : "text-light-text-secondary dark:text-dark-text-secondary"
              }`}
            >
              <span className="material-symbols-outlined text-[14px]" aria-hidden="true">
                {hasCases ? "check_circle" : "radio_button_unchecked"}
              </span>
              A-z cases
            </span>
            <span
              className={`inline-flex items-center gap-1 ${
                hasSymbolOrNum
                  ? "text-success dark:text-dark-primary font-semibold"
                  : "text-light-text-secondary dark:text-dark-text-secondary"
              }`}
            >
              <span className="material-symbols-outlined text-[14px]" aria-hidden="true">
                {hasSymbolOrNum ? "check_circle" : "radio_button_unchecked"}
              </span>
              0-9 / symbol
            </span>
          </div>
        </div>

        <div>
          <div className="flex items-center justify-between mb-1">
            <label
              htmlFor="regConfirmPassword"
              className="block font-label text-label-md text-light-on-surface dark:text-dark-on-surface"
            >
              Confirm Password <span className="text-critical">*</span>
            </label>
            {confirmPassword.length > 0 && (
              <span
                className={`text-mono-sm font-mono ${
                  passwordsMatch ? "text-success dark:text-dark-primary" : "text-critical"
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
              className={`w-full rounded border ${
                clientErrors.confirmPassword || passwordMismatch
                  ? "border-critical"
                  : "border-light-border dark:border-dark-border"
              } bg-light-surface dark:bg-dark-background pl-3 pr-10 py-2 font-mono text-mono-md text-light-on-surface dark:text-dark-on-surface placeholder:text-light-text-muted focus:border-light-primary focus:outline-none focus:ring-1 focus:ring-light-primary`}
            />
            <button
              type="button"
              id="toggleRegConfirmPasswordBtn"
              aria-label="Toggle confirm visibility"
              onClick={() => setShowConfirmPassword((prev) => !prev)}
              className="absolute right-2.5 top-1/2 -translate-y-1/2 text-light-text-secondary dark:text-dark-text-secondary hover:text-light-on-surface cursor-pointer p-1"
            >
              <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
                {showConfirmPassword ? "visibility_off" : "visibility"}
              </span>
            </button>
          </div>
          {clientErrors.confirmPassword && (
            <p className="mt-1 text-mono-sm text-critical font-mono">
              {clientErrors.confirmPassword}
            </p>
          )}
        </div>

        <div className="flex items-start gap-2 pt-0.5">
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
            className="w-4 h-4 mt-0.5 rounded border-light-border text-light-primary focus:ring-light-primary cursor-pointer"
          />
          <label
            htmlFor="termsGovernance"
            className="text-body-sm text-light-text-secondary dark:text-dark-text-secondary cursor-pointer"
          >
            I acknowledge field telemetry data governance and usage policies.
          </label>
        </div>
        {clientErrors.terms && (
          <p className="text-mono-sm text-critical font-mono">{clientErrors.terms}</p>
        )}

        {serverError && (
          <div
            role="alert"
            className="p-3 rounded bg-critical-container text-on-critical-container border border-critical/30 text-body-sm flex items-center gap-2"
          >
            <span className="material-symbols-outlined text-[18px] shrink-0" aria-hidden="true">
              error
            </span>
            <span>{serverError}</span>
          </div>
        )}

        {successMessage && (
          <div
            role="status"
            className="p-3 rounded bg-success-container text-on-success-container border border-light-border text-body-sm flex items-center gap-2"
          >
            <span className="material-symbols-outlined text-[18px] shrink-0" aria-hidden="true">
              check_circle
            </span>
            <span>{successMessage}</span>
          </div>
        )}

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
              <span>Creating account...</span>
            </>
          ) : (
            <>
              <span className="material-symbols-outlined text-[18px]" aria-hidden="true">
                how_to_reg
              </span>
              <span>Create Account</span>
            </>
          )}
        </button>
      </form>

      <div className="pt-2 text-center text-body-sm text-light-text-secondary dark:text-dark-text-secondary">
        <span>Already have an account? </span>
        <button
          type="button"
          onClick={onSwitchToLogin}
          className="text-light-primary dark:text-dark-primary font-label font-semibold hover:underline focus:outline-none cursor-pointer"
        >
          Sign in
        </button>
      </div>
    </div>
  );
}
