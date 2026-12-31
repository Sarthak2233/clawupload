export function ClawMark({ size = 28 }: { size?: number }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 100 100"
      aria-hidden="true"
      className="claw-mark"
    >
      <rect
        width="100"
        height="100"
        rx="20"
        fill="var(--bg-canvas)"
        stroke="var(--border-strong)"
        strokeWidth="3"
      />
      <path
        d="M50 8V30"
        stroke="var(--ink-primary)"
        strokeWidth="6.5"
        strokeLinecap="round"
      />
      <path d="M36 26H64L62 39H38Z" fill="var(--ink-primary)" />
      <path
        d="M42 35C25 40 19 54 22 68C23 79 29 87 38 91M58 35C75 39 81 53 78 68C77 79 71 87 62 91"
        fill="none"
        stroke="var(--ink-primary)"
        strokeWidth="7.5"
        strokeLinecap="round"
      />
      <g className="claw-mark__tile" transform="rotate(-6 50 66)">
        <rect x="29" y="49" width="42" height="34" rx="6" fill="var(--brand-vermilion)" />
        <path d="M45 58L61 66L45 74Z" fill="var(--bg-canvas)" />
      </g>
    </svg>
  );
}
