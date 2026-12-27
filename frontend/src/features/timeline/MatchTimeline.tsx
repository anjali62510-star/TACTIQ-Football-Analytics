import { PlayerLink } from '../players/PlayerLink'
import { useMemo, useRef, useState } from 'react'
import type { Match } from '../../api/client'
import { RequestState } from '../../components/RequestState'
import { Button, Panel, SectionHeader, SelectField, StateMessage } from '../../components/ui'
import { categoryLabels } from './types'
import type { EventCategory, TimelineEvent } from './types'
import { defaultTimelineFilters, filterEvents, matchClock, periodName, sourceLabel } from './timeline'
import type { TimelineFilters } from './timeline'
import { TimelineIcon } from './TimelineIcon'
import { useTimeline } from './useTimeline'
import './timeline.css'

export function MatchTimeline({ match }: { match: Match }) {
  const result = useTimeline(match.match_id)
  const [filters, setFilters] = useState<TimelineFilters>({ ...defaultTimelineFilters })
  const [selected, setSelected] = useState<string | null>(null)
  const [page, setPage] = useState(0)
  const detail = useRef<HTMLElement>(null)
  const events = result.events ?? []
  const visible = useMemo(() => filterEvents(events, filters), [events, filters])
  const periods = [...new Set(events.map(e => e.period))].sort((a, b) => a - b)
  const current = visible.find(e => e.event_id === selected)
  const pageCount = Math.max(1, Math.ceil(visible.length / 25))
  const currentPage = Math.min(page, pageCount - 1)
  const rows = visible.slice(currentPage * 25, (currentPage + 1) * 25)
  const invalidRange = Boolean(filters.from && filters.to && Number(filters.from) > Number(filters.to))
  const update = (patch: Partial<TimelineFilters>) => {
    setFilters(f => ({ ...f, ...patch })); setSelected(null); setPage(0)
  }
  const select = (event: TimelineEvent) => {
    setSelected(event.event_id)
    requestAnimationFrame(() => detail.current?.focus())
  }
  const returnToEvent = () => {
    if (selected) document.getElementById('timeline-event-' + selected)?.focus()
  }
  const home = match.home_team_name || 'Home team', away = match.away_team_name || 'Away team'
  return <Panel className="timeline-panel">
    <SectionHeader eyebrow="Match chronology" title="Interactive event timeline"
      description="Explore recorded match incidents in source order." />
    <div className="timeline-filters">
      <SelectField label="Event team" value={filters.team} onChange={team => update({ team })}
        options={[{ value: '', label: 'All teams' }, { value: String(match.home_team_id), label: home },
          { value: String(match.away_team_id), label: away }]} />
      <SelectField label="Event category" value={filters.category}
        onChange={category => update({ category: category as EventCategory | '' })}
        options={[{ value: '', label: 'All events' }, ...Object.entries(categoryLabels).map(([value, label]) => ({ value, label }))]} />
      <SelectField label="Match period" value={filters.period} onChange={period => update({ period })}
        options={[{ value: 'play', label: 'Match play' }, { value: 'all', label: 'All periods' },
          ...periods.map(p => ({ value: String(p), label: periodName(p) }))]} />
      <fieldset className="timeline-range"><legend>Match minute range</legend>
        <div><label><span className="sr-only">From minute</span><input type="number" min="1" step="1"
          placeholder="From" value={filters.from} onChange={e => update({ from: e.target.value })} /></label>
          <span aria-hidden="true">–</span><label><span className="sr-only">To minute</span><input type="number" min="1" step="1"
            placeholder="To" value={filters.to} onChange={e => update({ to: e.target.value })} /></label></div>
      </fieldset>
      <Button variant="ghost" onClick={() => { setFilters({ ...defaultTimelineFilters }); setSelected(null); setPage(0) }}>Reset timeline</Button>
    </div>
    <p className="timeline-note">Match play includes extra time. Select the shootout separately to inspect its events.
      Minute ranges exclude shootout events.</p>
    {invalidRange && <p className="coverage-warning" role="alert">The start minute must not exceed the end minute.</p>}
    {result.error && <RequestState status="error" message={result.error} retry={result.retry} />}
    {!result.events && !result.error && <RequestState status="loading" retry={result.retry} />}
    {result.events && <>
      <div className="timeline-count" role="status">{invalidRange ? 0 : visible.length} visible · {events.length} recorded incidents</div>
      {invalidRange || !visible.length ? <StateMessage kind="empty" title="No matching events">
        Adjust the filters or reset the timeline.
      </StateMessage> : <div className="timeline-layout">
        <section className="timeline-detail" ref={detail} tabIndex={-1} aria-label="Event details">
          <h3>Event details</h3>
          {current ? <>
            <div className={'timeline-detail-title event-' + current.category}><TimelineIcon category={current.category} />
              <strong>{categoryLabels[current.category] || current.event_type}</strong></div>
            <dl>
              {[
                ['Event type', current.event_type], ['Team', current.team_name || (current.team_id != null ? 'Team ' + current.team_id : 'Unavailable')],
                ['Player', current.player_name || (current.player_id != null ? 'Player ' + current.player_id : 'Unavailable')],
                ...(current.recipient_id != null ? [['Replacement', current.recipient_name || 'Player ' + current.recipient_id]] : []),
                ['Period', periodName(current.period)], ['Match minute', matchClock(current.period, current.elapsed_ms).label],
                ['Source timestamp', current.timestamp || 'Unavailable'],
                ...Object.entries(current.attributes).flatMap(([key, val]) => {
                  if (val == null) return []
                  const label = key.replace(/_/g, ' ').replace(/^./, c => c.toUpperCase())
                  const text = key === 'xg' && typeof val === 'number' ? val.toFixed(3) : sourceLabel(val)
                  return text !== null ? [[label, text]] : []
                }),
              ].map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{label === 'Player' ? <PlayerLink id={current.player_id} name={current.player_name} /> : label === 'Replacement' ? <PlayerLink id={current.recipient_id} name={current.recipient_name} /> : value}</dd></div>)}
            </dl>
            <Button variant="ghost" onClick={returnToEvent}>Return to event</Button>
          </> : <p>Select an incident to inspect its source details.</p>}
        </section>
        <div className="timeline-events">
          <ol>{rows.map((e, i) => {
            const clock = matchClock(e.period, e.elapsed_ms)
            const side = e.team_id === match.home_team_id ? 'home' : e.team_id === match.away_team_id ? 'away' : 'unknown'
            return <li key={e.event_id}>
              {(i === 0 || rows[i - 1].period !== e.period) && <h4>{periodName(e.period)}</h4>}
              <button type="button" id={'timeline-event-' + e.event_id}
                className={`timeline-event event-${e.category} timeline-${side}`}
                aria-pressed={selected === e.event_id} onClick={() => select(e)}>
                <span className="timeline-minute">{clock.label}</span><span className="timeline-symbol"><TimelineIcon category={e.category} /></span>
                <span className="timeline-event-text"><strong>{categoryLabels[e.category] || e.event_type}</strong>
                  <span>{e.team_name || (e.team_id != null ? 'Team ' + e.team_id : 'Team unavailable')} ·
                    {' '}{e.player_name || (e.player_id != null ? 'Player ' + e.player_id : 'Player unavailable')}</span></span>
                <span className="timeline-side">{side === 'unknown' ? 'Unknown' : side === 'home' ? 'Home' : 'Away'}</span>
              </button>
            </li>
          })}</ol>
          {pageCount > 1 && <div className="pagination">
            <Button disabled={currentPage === 0} onClick={() => { setPage(currentPage - 1); setSelected(null) }}>Previous</Button>
            <span>Page {currentPage + 1} of {pageCount}</span>
            <Button disabled={currentPage + 1 >= pageCount} onClick={() => { setPage(currentPage + 1); setSelected(null) }}>Next</Button>
          </div>}
        </div>
      </div>}
    </>}
  </Panel>
}
