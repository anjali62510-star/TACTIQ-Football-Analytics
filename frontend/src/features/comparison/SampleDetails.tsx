import type { Exposure, SampleContext } from './types'
import { validExposure, validSampleContext } from './types'

export function SampleDetails({ context:c, exposure:e }: { context?:SampleContext|null; exposure?:Exposure|null }) {
  if (!validSampleContext(c)) return null
  if (e && !validExposure(e)) e = null
  return <div className="compare-note">
    <p>{c.home} home · {c.away} away{c.unknown_venue ? ' · '+c.unknown_venue+' venue unknown' : ''}</p>
    {e && <p>{e.confirmed_appearances} confirmed appearances · {e.time_complete && e.estimated_seconds != null
      ? (e.estimated_seconds/60).toFixed(1)+' estimated min' : 'Estimated time incomplete'}
      {' · '}{e.timed_appearances} timed</p>}
    {c.coverage && <p>{c.coverage.reconciled_matches} / {c.coverage.selected_matches} parsed sources reconciled
      {' · '}{c.coverage.unknown_matches} legacy unverified · {c.coverage.incomplete_matches} inconsistent
      {' · '}{c.coverage.unavailable_matches} unavailable</p>}
    <p>Upstream event coverage unknown · independent expected counts unavailable.</p>
    {c.source_reconciliation && <p>Parsed-source reconciliation · {Object.entries(c.source_reconciliation)
      .map(([status,n]) => status.replaceAll('_',' ')+' '+n).join(' · ') || 'No matches'}</p>}
    <details><summary>Opponents faced · {c.opponents.length}</summary>
      <ul>{c.opponents.map(o => <li key={o.id}>{o.name || 'Team '+o.id} · {o.matches}</li>)}</ul>
      {c.unknown_opponents > 0 && <p>{c.unknown_opponents} opponent identities unavailable.</p>}
    </details>
  </div>
}
