import { PitchMarkings } from '../../components/FootballPitch'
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
    <PitchMarkings />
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
