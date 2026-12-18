export function LogoMark({ className }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 36 36"
      aria-hidden="true"
      className={className}
      fill="none"
      stroke="currentColor"
      strokeWidth="2.4"
      strokeLinejoin="round"
      strokeLinecap="round"
    >
      <path d="M18 3 34 12 18 21 2 12Z" />
      <path d="m2 18 16 9 16-9M2 24l16 9 16-9" />
      <circle cx="18" cy="12" r="3.6" fill="currentColor" stroke="none" />
    </svg>
  );
}
