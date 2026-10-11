import { useTheme } from "../hooks/useTheme";

export function ThemeToggle() {
  const { theme, toggle } = useTheme();
  const label = theme === "dark" ? "Switch to light mode" : "Switch to dark mode";
  return (
    <button
      type="button"
      aria-label={label}
      title={label}
      onClick={toggle}
      className="inline-flex h-8 w-8 items-center justify-center rounded-md bg-warm-100 hover:bg-warm-200 border border-warm-400/80 dark:bg-[#1a231e] dark:hover:bg-[#222d27] dark:border-[#2f3c34] text-on-surface-variant hover:text-forest-600 dark:hover:text-forest-400 transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-forest-500/30 cursor-pointer shadow-xs"
    >
      <span className="material-symbols-outlined text-[17px]" aria-hidden="true">
        {theme === "dark" ? "light_mode" : "dark_mode"}
      </span>
    </button>
  );
}
