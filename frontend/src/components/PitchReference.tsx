/** Decorative pitch diagram using the source coordinate dimensions. */
export function PitchReference() {
  return <svg className="pitch-reference" viewBox="0 0 500 290" aria-hidden="true" focusable="false">
    <defs>
      <linearGradient id="pitch-fade" x1="0" x2="1" y1="0" y2="1">
        <stop stopColor="#00e5ff" stopOpacity=".19" /><stop offset="1" stopColor="#00e5ff" stopOpacity=".025" />
      </linearGradient>
    </defs>
    <g transform="matrix(2.55 -.34 1.08 1.55 22 103)" fill="none" stroke="#00e5ff" strokeWidth=".65">
      <rect width="120" height="80" fill="url(#pitch-fade)" strokeWidth="1" />
      <path d="M60 0v80 M0 18h18v44H0 M120 18h-18v44h18 M0 30h6v20H0 M120 30h-6v20h6" />
      <circle cx="60" cy="40" r="9.15" /><circle cx="60" cy="40" r=".85" fill="#00e5ff" />
      <circle cx="12" cy="40" r=".75" fill="#00e5ff" /><circle cx="108" cy="40" r=".75" fill="#00e5ff" />
      <path d="M18 33a9.15 9.15 0 0 1 0 14 M102 33a9.15 9.15 0 0 0 0 14" />
    </g>
  </svg>
}
