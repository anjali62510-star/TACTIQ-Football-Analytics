import './football-pitch.css'

export function PitchMarkings() {
  return <g aria-hidden="true">
    <rect className="pitch-surface" x="0" y="0" width="120" height="80" rx="0.5" />
    <g className="pitch-stripes">{[12, 36, 60, 84, 108].map(x => <rect key={x} x={x} y="0" width="12" height="80" />)}</g>
    <g className="pitch-lines" fill="none">
      <rect x="0" y="0" width="120" height="80" />
      <path d="M60 0 V80 M0 18 H18 V62 H0 M120 18 H102 V62 H120 M0 30 H6 V50 H0 M120 30 H114 V50 H120" />
      <circle cx="60" cy="40" r="10" />
      <path d="M18 32 A10 10 0 0 1 18 48 M102 32 A10 10 0 0 0 102 48" />
      <path d="M0 1 A1 1 0 0 0 1 0 M119 0 A1 1 0 0 0 120 1 M0 79 A1 1 0 0 1 1 80 M119 80 A1 1 0 0 1 120 79" />
      <path className="pitch-goal" d="M0 36 H-2 V44 H0 M120 36 H122 V44 H120" />
    </g>
    <g className="pitch-spots"><circle cx="60" cy="40" r=".55" />
      <circle cx="12" cy="40" r=".55" /><circle cx="108" cy="40" r=".55" /></g>
  </g>
}
