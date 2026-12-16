import type { ButtonHTMLAttributes } from "react";

type Variant = "primary" | "secondary" | "danger" | "ghost";

const VARIANT_CLASSES: Record<Variant, string> = {
  primary:
    "bg-light-primary hover:bg-deep-green dark:bg-dark-primary dark:hover:bg-dark-primary/90 text-light-on-primary dark:text-dark-on-primary font-label font-semibold border border-transparent focus-visible:ring-light-primary/40 disabled:opacity-50 disabled:cursor-not-allowed",
  secondary:
    "bg-light-surface hover:bg-light-surface-subtle text-light-on-surface border border-light-border hover:border-light-primary/50 dark:bg-dark-surface dark:hover:bg-dark-surface-subtle dark:text-dark-on-surface dark:border-dark-border focus-visible:ring-light-primary/30 disabled:opacity-40 disabled:cursor-not-allowed",
  danger:
    "bg-critical-container hover:bg-critical/15 text-on-critical-container border border-critical/30 dark:bg-critical/20 dark:hover:bg-critical/30 dark:text-red-200 dark:border-critical/40 focus-visible:ring-critical/40 disabled:opacity-40 disabled:cursor-not-allowed",
  ghost:
    "bg-transparent hover:bg-light-surface-subtle text-light-text-secondary hover:text-light-on-surface dark:hover:bg-dark-surface-subtle dark:text-dark-text-secondary dark:hover:text-dark-on-surface border border-transparent focus-visible:ring-light-primary/30 disabled:opacity-40 disabled:cursor-not-allowed",
};

export function Button({
  variant = "primary",
  loading = false,
  className = "",
  children,
  disabled,
  ...rest
}: ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: Variant;
  loading?: boolean;
}) {
  return (
    <button
      {...rest}
      disabled={disabled || loading}
      className={`inline-flex items-center justify-center gap-1.5 rounded px-3.5 py-2 text-label-md transition-colors duration-state-change focus:outline-none focus-visible:ring-2 cursor-pointer ${VARIANT_CLASSES[variant]} ${className}`}
    >
      {loading && (
        <span
          aria-hidden="true"
          className="inline-block h-3.5 w-3.5 animate-spin rounded-full border-2 border-current border-r-transparent"
        />
      )}
      {children}
    </button>
  );
}
