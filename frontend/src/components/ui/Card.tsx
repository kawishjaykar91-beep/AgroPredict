import type { ReactNode } from "react";

export function Card({
  title,
  subtitle,
  action,
  children,
  className = "",
}: {
  title?: string;
  subtitle?: string;
  action?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section
      className={`rounded-lg border border-light-border dark:border-dark-border bg-light-surface dark:bg-dark-surface p-4 sm:p-5 transition-colors duration-state-change ${className}`}
    >
      {(title || subtitle || action) && (
        <header className="mb-4 flex flex-wrap items-start justify-between gap-3 border-b border-light-border dark:border-dark-border pb-3">
          <div className="min-w-0">
            {title && (
              <h2 className="font-headline text-headline-sm text-light-on-surface dark:text-dark-on-surface tracking-tight flex items-center gap-2">
                {title}
              </h2>
            )}
            {subtitle && (
              <p className="font-body text-body-sm text-light-text-secondary dark:text-dark-text-secondary mt-0.5 text-pretty">
                {subtitle}
              </p>
            )}
          </div>
          {action && <div className="shrink-0">{action}</div>}
        </header>
      )}
      {children}
    </section>
  );
}
