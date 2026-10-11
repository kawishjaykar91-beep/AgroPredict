import type { ButtonHTMLAttributes } from "react";

type Variant = "primary" | "secondary" | "danger" | "ghost";

const VARIANT_CLASSES: Record<Variant, string> = {
  primary:
    "bg-forest-600 hover:bg-forest-500 text-white font-medium shadow-xs border border-forest-700 focus-visible:ring-forest-500/40 disabled:opacity-50 disabled:cursor-not-allowed",
  secondary:
    "bg-warm-100 hover:bg-warm-200 text-on-surface border border-warm-400/80 hover:border-forest-500/50 dark:bg-[#1a231e] dark:hover:bg-[#222d27] dark:text-[#e2e7e3] dark:border-[#2f3c34] focus-visible:ring-forest-500/30 disabled:opacity-40 disabled:cursor-not-allowed",
  danger:
    "bg-red-50 hover:bg-red-100 text-red-700 border border-red-200 dark:bg-red-950/40 dark:hover:bg-red-900/50 dark:text-red-300 dark:border-red-900 focus-visible:ring-red-400 disabled:opacity-40 disabled:cursor-not-allowed",
  ghost:
    "bg-transparent hover:bg-warm-200/70 text-on-surface-variant hover:text-on-surface dark:hover:bg-[#1c2520] dark:text-warm-400 dark:hover:text-warm-100 border border-transparent focus-visible:ring-forest-500/30 disabled:opacity-40 disabled:cursor-not-allowed",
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
      className={`inline-flex items-center justify-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium transition-all active:scale-[0.99] focus:outline-none focus-visible:ring-2 ${VARIANT_CLASSES[variant]} ${className}`}
    >
      {loading && (
        <span
          aria-hidden="true"
          className="inline-block h-3 w-3 animate-spin rounded-full border-2 border-current border-r-transparent"
        />
      )}
      {children}
    </button>
  );
}
