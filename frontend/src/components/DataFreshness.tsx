import { Icon } from './Icon'

export function DataFreshness({ fetchedAt, status, onRefresh, source = 'StatsBomb Open Data' }: {
  fetchedAt?: number; status: 'loading' | 'error' | 'success'; onRefresh: () => void; source?: string
}) {
  const time = fetchedAt ? new Date(fetchedAt) : null
  return <div className="data-freshness" aria-live="polite">
    <div><span className="freshness-label"><i aria-hidden="true" />Historical data</span>
      <small>{source} · {status === 'loading' ? 'Fetching…' : status === 'error' ? 'Fetch failed' :
        time ? <>Last fetched <time dateTime={time.toISOString()}>{time.toLocaleString()}</time></> : 'Fetch time unavailable'}</small>
    </div>
    <button type="button" className="freshness-refresh" onClick={onRefresh} disabled={status === 'loading'}
      aria-label="Refresh displayed data"><Icon name="refresh" />Refresh</button>
  </div>
}
