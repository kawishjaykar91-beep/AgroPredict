import type { ReactNode } from "react";

export function Card({
  title,
  action,
  children,
  className = "",
}: {
  title?: string;
  action?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section
      className={`rounded-lg border border-warm-400/80 bg-white dark:bg-[#151c18] dark:border-[#27322a] p-4 sm:p-5 shadow-xs transition-shadow ${className}`}
    >
      {(title || action) && (
        <header className="mb-3.5 flex items-center justify-between border-b border-warm-300/70 dark:border-[#222b25] pb-2.5">
          {title && (
            <h2 className="font-headline text-xs font-semibold uppercase tracking-wider text-forest-700 dark:text-sage-200 flex items-center gap-2">
              <span className="w-1.5 h-1.5 rounded-xs bg-forest-600 dark:bg-forest-400 inline-block"></span>
              {title}
            </h2>
          )}
          {action}
        </header>
      )}
      {children}
    </section>
  );
}
