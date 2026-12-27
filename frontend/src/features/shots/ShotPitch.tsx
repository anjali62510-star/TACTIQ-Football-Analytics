import './shot-pitch.css'
import { categoryLabels, markerRadius, shotPosition } from './geometry'
import type { ShotCategory, ShotRecord } from './types'

export function ShotShape({ category, radius }: { category: ShotCategory; radius: number }) {
  if (category === 'blocked') return <rect x={-radius} y={-radius} width={radius * 2} height={radius * 2} />
  if (category === 'off_target') return <path d={`M 0 ${-radius * 1.3} L ${radius * 1.3} 0 L 0 ${radius * 1.3} L ${-radius * 1.3} 0 Z`} />
  if (category === 'unclassified') return <path d={`M ${-radius} ${-radius} L ${radius} ${radius} M ${radius} ${-radius} L ${-radius} ${radius}`} />
  return <circle r={radius} />
}

export function ShotPitch({ records, selected, onSelect }: {
  records: ShotRecord[]; selected: string | null; onSelect: (id: string) => void
}) {
  return <svg className="shot-pitch" viewBox="-3 -3 126 86" role="group" aria-label="Shot locations, both teams attacking right">
    <rect className="pitch-surface" x="0" y="0" width="120" height="80" rx="0.5" />
    <g className="pitch-stripes" aria-hidden="true">
      {[12, 36, 60, 84, 108].map(x => <rect key={x} x={x} y="0" width="12" height="80" />)}
    </g>
    <g className="pitch-lines" fill="none" aria-hidden="true">
      <rect x="0" y="0" width="120" height="80" />
      <path d="M60 0 V80 M0 18 H18 V62 H0 M120 18 H102 V62 H120 M0 30 H6 V50 H0 M120 30 H114 V50 H120" />
      <circle cx="60" cy="40" r="10" />
      <path d="M18 32 A10 10 0 0 1 18 48 M102 32 A10 10 0 0 0 102 48" />
      <path d="M0 1 A1 1 0 0 0 1 0 M119 0 A1 1 0 0 0 120 1 M0 79 A1 1 0 0 1 1 80 M119 80 A1 1 0 0 1 120 79" />
      <path className="pitch-goal" d="M0 36 H-2 V44 H0 M120 36 H122 V44 H120" />
    </g>
    <g className="pitch-spots" aria-hidden="true"><circle cx="60" cy="40" r=".55" />
      <circle cx="12" cy="40" r=".55" /><circle cx="108" cy="40" r=".55" /></g>
    {records.map(record => {
      const position = shotPosition(record.location)
      if (!position) return null
      const radius = markerRadius(record.xg)
      const label = `${record.player_name || 'Player unavailable'}, ${record.team_name || 'Team unavailable'}, ${categoryLabels[record.category]}, period ${record.period}`
      return <g key={record.event_id} transform={`translate(${position[0]} ${position[1]})`}
        className={`shot-marker shot-marker--${record.category}` + (record.xg == null ? ' shot-marker--unknown' : '')}
        role="button" tabIndex={0} aria-label={label} aria-pressed={selected === record.event_id}
        onClick={() => onSelect(record.event_id)} onMouseEnter={() => onSelect(record.event_id)}
        onFocus={() => onSelect(record.event_id)}
        onKeyDown={event => { if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); onSelect(record.event_id) } }}>
        <circle className="shot-hit" r={Math.max(3.2, radius + 1)} />
        {selected === record.event_id && <circle className="shot-selection" r={radius + 1.2} />}
        <g className="shot-shape"><ShotShape category={record.category} radius={radius} /></g>
      </g>
    })}
  </svg>
}
