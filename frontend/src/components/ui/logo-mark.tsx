export function LogoMark({ className = "h-7 w-7" }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 32 32"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={className}
      aria-hidden="true"
    >
      {/* Golden orbital ribbon loop & terrain contour */}
      <circle cx="16" cy="16" r="13.5" fill="#F5C527" />
      <ellipse
        cx="16"
        cy="16.2"
        rx="7.8"
        ry="5.4"
        transform="rotate(-22 16 16.2)"
        stroke="#121311"
        strokeWidth="2.1"
      />
      <ellipse
        cx="16"
        cy="16.2"
        rx="3.4"
        ry="2.3"
        transform="rotate(-22 16 16.2)"
        fill="#121311"
      />
      <path
        d="M7.5 23.5C11.8 18.8 19.8 11.4 24.5 7.5"
        stroke="#121311"
        strokeWidth="1.6"
        strokeLinecap="round"
        strokeDasharray="2 2.5"
      />
    </svg>
  );
}
