/**
 * Crisp geometric AgroPredict brand emblem matching the precision-agriculture design system.
 */
export function AgroPredictMark({ size = 28 }: { size?: number }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 28 28"
      fill="none"
      aria-hidden="true"
      className="text-light-primary dark:text-dark-primary shrink-0"
    >
      <rect x="2" y="2" width="24" height="24" rx="6" stroke="currentColor" strokeWidth="1.75" />
      <path
        d="M7 19C10.5 19 12 14 14.5 11.5C17 9 19.5 9 21 9"
        stroke="currentColor"
        strokeWidth="1.75"
        strokeLinecap="round"
      />
      <path
        d="M7 14.5H11M14.5 19V14.5M18 19V12.5"
        stroke="currentColor"
        strokeWidth="1.75"
        strokeLinecap="round"
      />
    </svg>
  );
}
