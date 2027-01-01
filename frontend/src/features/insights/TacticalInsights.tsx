import { useState } from 'react'
import { queryPath, apiHref } from '../../api/client'
import { useResource } from '../../api/useResource'
import { RequestState } from '../../components/RequestState'
import { Badge, Button, Panel, SectionHeader, SelectField, StateMessage } from '../../components/ui'
import { TeamLink } from '../teams/TeamLink'
import { PlayerLink } from '../players/PlayerLink'
import { categories } from './types'
import type { Category, Evidence, Insight, InsightPage } from './types'
import type { Match } from '../../api/client'
import './tactical-insights.css'
import { AIExplanation } from './AIExplanation'
import './ai-explanation.css'

export function label(value: string) {
  return value.replaceAll('_', ' ').replace(/^./, c => c.toUpperCase())
}

export function evidenceValue(e: Evidence) {
  if (e.unit === 'share') return (e.value * 100).toFixed(1) + '%'
  if (e.unit === '%') return e.value.toFixed(1) + '%'
  const n = Number.isInteger(e.value) ? String(e.value) : e.value.toFixed(2)
  return e.unit === 'count' ? n : n + ' ' + e.unit
}

export function evidencePath(matchId: number, dataset: string) {
  const suffix = dataset === 'pass_map' ? '/events?event_type=Pass' : dataset === 'shots' || dataset === 'shot_map' ? '/shots'
    : dataset === 'network' ? '/passing-network' : '/metrics'
  return '/matches/' + matchId + suffix
}

export function InsightCard({ insight: i }: { insight: Insight }) {
  return <article className="insight-card">
    <div className="insight-badges"><Badge tone="cyan">{label(i.category)}</Badge>
      <Badge tone={i.significance === 'strong' ? 'amber' : 'neutral'}>{label(i.significance)}</Badge></div>
    <div className="evidence-label">Rule-based observation</div>
    <h3>{i.title}</h3><p>{i.explanation}</p>
    <div className="insight-entities">
      {i.team_id != null && <TeamLink id={i.team_id} name={i.team_name} />}
      {i.player_id != null && <PlayerLink id={i.player_id} name={i.player_name} />}
    </div>
    <div className="evidence-label">Calculated evidence</div>
    <div className="insight-values">{i.evidence.map((e, index) => <div key={index}>
      <span>{label(e.metric)}{e.period != null ? ' · Half/period ' + e.period : ''}{e.zone ? ' · ' + e.zone : ''}{e.entity_id != null ? ' · ID ' + e.entity_id : ''}</span>
      <strong>{evidenceValue(e)}</strong>
    </div>)}</div>
    <details className="insight-evidence"><summary>Inspect evidence</summary>
      <p>Rule {i.rule_id} · {i.rule_version} · Sample {i.sample_size} {i.sample_unit}</p>
      <ul>{i.evidence.map((e, index) => <li key={index}>
        <strong>{label(e.metric)} · {evidenceValue(e)}</strong>
        <span>{label(e.dataset)}{e.period != null ? ' · Period ' + e.period : ''}{e.zone ? ' · ' + e.zone : ''}{e.entity_id != null ? ' · ID ' + e.entity_id : ''}</span>
        {e.formula && <span>Formula: {e.formula}</span>}
        {e.event_ids.length > 0 && <span className="insight-event-ids">Event IDs: {e.event_ids.join(', ')}</span>}
        <a href={apiHref(evidencePath(i.match_id, e.dataset))} target="_blank" rel="noreferrer">{e.dataset === "pass_map" ? "Open source events" : "Open source analytics"}</a>
      </li>)}</ul>
      {i.distribution && i.distribution.length > 0 && <div className="insight-distribution">
        <h4>Spatial distribution</h4>
        <ul>{i.distribution.map(row => <li key={row.entity_id + ':' + row.zone}>
          <span>ID {row.entity_id} · {label(row.zone)}</span>
          <meter min={0} max={1} value={row.share} aria-label={'Share for ' + row.zone} />
          <strong>{row.count} / {row.denominator} · {(row.share * 100).toFixed(1)}%</strong>
          {row.completed != null && <small>{row.completed} completed</small>}
        </li>)}</ul>
      </div>}
      {i.coverage && <p>Coverage · {Object.entries(i.coverage).map(([k,v]) => label(k) + ": " + v).join(" · ")}</p>}
      {i.methodology && <p>Methodology · {i.methodology}</p>}
      {i.limitations.map(l => <p className="insight-limit" key={l}>{l}</p>)}
      <p>Rule inputs {i.coverage_complete ? 'available' : 'incomplete'} · upstream event completeness unknown.</p>
    </details>
    <AIExplanation key={i.insight_id} matchId={i.match_id} insightId={i.insight_id} />
    <div className="insight-limit">Event-based observation · {i.sample_size} {i.sample_unit}</div>
  </article>
}

const pageSize = 8
export function TacticalInsights({ match }: { match: Match }) {
  const [category, setCategory] = useState<Category | ''>('')
  const [level, setLevel] = useState('')
  const [offset, setOffset] = useState(0)
  const path = queryPath('/matches/' + match.match_id + '/insights', {
    category: category || undefined, significance: level || undefined, limit: pageSize, offset,
  })
  const result = useResource<InsightPage>(path)
  return <Panel className="insights-panel">
    <SectionHeader eyebrow="Evidence / tactical analysis" title="Tactical insights"
      description="Rule-based observations from recorded match events. Inspect the evidence behind each finding." />
    <div className="insight-filters">
      <SelectField label="Insight category" value={category} options={[{ value: '', label: 'All categories' },
        ...categories.map(c => ({ value: c, label: label(c) }))]}
        onChange={v => { setCategory(v as Category | ''); setOffset(0) }} />
      <SelectField label="Significance" value={level} options={[{ value: '', label: 'All levels' },
        { value: 'notable', label: 'Notable' }, { value: 'strong', label: 'Strong' }]}
        onChange={v => { setLevel(v); setOffset(0) }} />
    </div>
    {result.status === 'loading' && <RequestState status="loading" retry={result.retry} />}
    {result.status === 'error' && <RequestState status="error" message={result.message} retry={result.retry} />}
    {result.status === 'success' && <>
      <div className="insight-meta" aria-live="polite">{result.data.total} observations · {result.data.rule_version}
        {result.data.source?.snapshot_fingerprint && <span title={result.data.source.snapshot_fingerprint}> · Source fingerprint available</span>}</div>
      {result.data.warnings.map(w => <p className="coverage-warning" key={w}>{w}</p>)}
      {result.data.items.length === 0
        ? <StateMessage kind="empty" title="No matching insights">No rules met the evidence requirements for this selection.</StateMessage>
        : <div className="insight-grid">{result.data.items.map(i => <InsightCard key={i.insight_id} insight={i} />)}</div>}
      {result.data.total > pageSize && <div className="insight-pagination">
        <Button disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset-pageSize))}>Previous insights</Button>
        <span>{offset+1}–{Math.min(offset+pageSize,result.data.total)} of {result.data.total}</span>
        <Button disabled={offset+pageSize >= result.data.total} onClick={() => setOffset(offset+pageSize)}>Next insights</Button>
      </div>}
    </>}
  </Panel>
}
