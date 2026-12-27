import { useState } from 'react'
import { paths } from '../../api/client'
import type { Page } from '../../api/client'
import { useResource } from '../../api/useResource'
import { RequestState } from '../../components/RequestState'
import { SearchInput, SelectField } from '../../components/ui'
import type { Mode } from './state'

interface Option { name: string | null; team_id?: number; player_id?: number }
export function EntitySelector({ mode, label, value, onChange }: {
  mode: Mode; label: string; value: string; onChange: (value: string) => void
}) {
  const [search,setSearch] = useState('')
  const query = { q:search.trim() || undefined, limit:50 }
  const results = useResource<Page<Option>>(mode === 'team' ? paths.teams(query) : paths.players(query))
  const selected = useResource<Option>(value && /^\d+$/.test(value) && Number.isSafeInteger(Number(value)) ? (mode === 'team' ? paths.team(Number(value)) : paths.player(Number(value))) : null)
  const id = (o: Option) => String(mode === 'team' ? o.team_id : o.player_id)
  const options = results.status === 'success' ? results.data.items : []
  const extra = selected.status === 'success' && !options.some(o => id(o) === value) ? [selected.data] : []
  return <div className="compare-selector">
    <h3>{label}</h3>
    <SearchInput label={'Search ' + label.toLowerCase()} value={search} onChange={setSearch} placeholder={'Search ' + mode + ' names'} />
    <SelectField label={label} value={value} onChange={onChange} options={[{ value:'',label:'Choose ' + mode },
      ...[...extra,...options].map(o => ({ value:id(o),label:o.name || mode + ' ' + id(o) }))]} />
    {results.status === 'loading' && <p className="compare-note" role="status">Searching…</p>}
    {results.status === 'error' && <RequestState status="error" message={results.message} retry={results.retry} />}
    {results.status === 'success' && <p className="compare-note">{results.data.total} matching {mode}s
      {results.data.total > 50 ? ' · Refine the search to see more.' : ''}</p>}
    {selected.status === 'error' && <RequestState status="error" message={selected.message} retry={selected.retry} />}
  </div>
}
