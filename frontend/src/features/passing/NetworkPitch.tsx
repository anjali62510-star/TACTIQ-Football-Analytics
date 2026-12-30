import { PitchMarkings } from '../../components/FootballPitch'
import { drawableEdges, originPoint } from './geometry'
import type { NetworkEdge, NetworkNode } from './types'
import './network-pitch.css'

export function NetworkPitch({ nodes, edges, homeId, selected, onSelect, highlighted }: {
  nodes: NetworkNode[]; edges: NetworkEdge[]; homeId: number; selected: number | null
  onSelect: (id: number) => void; highlighted: number[]
}) {
  const links = drawableEdges(nodes, edges)
  return <svg className={'network-pitch' + (selected !== null ? ' network-pitch--selected' : '')} viewBox="-3 -3 126 86" role="group" aria-label="Directed passing network, both teams attacking right">
    <defs>{['home', 'away'].map(side => <marker key={side} id={'network-arrow-' + side} viewBox="0 0 5 5"
      refX="4.5" refY="2.5" markerWidth="3" markerHeight="3" markerUnits="userSpaceOnUse" orient="auto">
      <path className={'network-arrow network-' + side} d="M0 0 L5 2.5 L0 5 Z" /></marker>)}</defs>
    <PitchMarkings />
    <g aria-hidden="true">{links.map(link => {
      const side = link.team_id === homeId ? 'home' : 'away'
      const active = selected !== null && [link.source_player_id, link.recipient_player_id].includes(selected)
      return <path key={`${link.team_id}-${link.source_player_id}-${link.recipient_player_id}`}
        className={`network-link network-${side}` + (active ? ' network-link--active' : '')}
        d={link.path} strokeWidth={link.width} markerEnd={`url(#network-arrow-${side})`} />
    })}</g>
    {nodes.map(node => {
      const point = originPoint(node.average_pass_origin)
      if (!point) return null
      const side = node.team_id === homeId ? 'home' : 'away'
      const active = selected === node.player_id
      const label = node.name || 'Player ' + node.player_id
      return <g key={node.player_id} transform={`translate(${point[0]} ${point[1]})`}
        className={`network-node network-${side}` + (active ? ' network-node--selected' : '')}
        role="button" tabIndex={0} aria-label={label} aria-pressed={active}
        onClick={() => onSelect(node.player_id)}
        onKeyDown={e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); onSelect(node.player_id) } }}>
        <circle className="network-hit" r="3.2" /><circle className="network-dot" r="1.9" />
        {(active || highlighted.includes(node.player_id)) &&
          <text className="network-label" x="2.8" y="-2.8">{label.split(' ').at(-1)}</text>}
      </g>
    })}
  </svg>
}
