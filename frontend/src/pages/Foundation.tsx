import { useEffect, useState } from 'react'
import { Icon } from '../components/Icon'
import { Badge, Button, ChartContainer, DataTable, PageHeader, Panel, SearchInput, SectionHeader,
  SelectField, Skeleton, StatCard, StateMessage, Tabs, Tooltip } from '../components/ui'

const colors = [
  ['Midnight Navy', '--color-bg'], ['Surface', '--color-surface'], ['Electric Cyan', '--color-cyan'],
  ['Ice White', '--color-white'], ['Steel Blue', '--color-steel'], ['Warning Amber', '--color-amber'],
  ['Violet', '--color-violet'],
]
const stateTabs = [{ id: 'empty', label: 'Empty' }, { id: 'loading', label: 'Loading' }, { id: 'error', label: 'Error' }]
const samples = [
  ['Location', 'Coordinate pair', 'Available'],
  ['Outcome', 'Source label', 'Available'],
  ['Expected goals', 'Optional value', 'Unavailable'],
]

export function Foundation() {
  const [hex, setHex] = useState<string[]>([])
  const [tab, setTab] = useState('empty')
  const [search, setSearch] = useState('')
  const [filter, setFilter] = useState('all')
  const [selected, setSelected] = useState('secondary')
  useEffect(() => {
    const styles = getComputedStyle(document.documentElement)
    setHex(colors.map(([, token]) => styles.getPropertyValue(token).trim().toUpperCase()))
  }, [])
  const rows = samples.filter(row => row.join(' ').toLowerCase().includes(search.toLowerCase()) &&
    (filter === 'all' || row[2].toLowerCase() === filter))
  return <>
    <PageHeader eyebrow="Interface library / 01" title="Design system"
      description="The visual language and reusable components behind TACTIQ’s football intelligence workspace."
      action={<Badge tone="violet">Foundation v1</Badge>} />
    <div className="preview-note"><Icon name="info" /><span>Component preview <span className="note-divider">/</span> Design-only samples, no match data</span></div>
    <Panel className="palette-panel">
      <SectionHeader eyebrow="01 / Visual language" title="Color palette" description="Core surfaces and accents for the Electric Sports-Tech interface." />
      <div className="swatch-grid">{colors.map(([name, token], i) => <div className="swatch" key={token}>
        <div className="swatch-color" style={{ backgroundColor: 'var(' + token + ')' }} />
        <strong>{name}</strong><span>{hex[i] || token}</span>
      </div>)}</div>
    </Panel>
    <div className="preview-grid">
      <Panel>
        <SectionHeader eyebrow="02 / Typography" title="Type hierarchy" description="A clear scale for titles, data and supporting context." />
        <div className="type-specimen"><span className="type-display">Football Intelligence</span><span>Display / responsive</span></div>
        <div className="type-specimen"><span className="type-heading">Tactical analysis</span><span>Section heading</span></div>
        <div className="type-specimen"><span className="type-body">Match context and evidence</span><span>Body / regular</span></div>
      </Panel>
      <Panel>
        <SectionHeader eyebrow="03 / Controls" title="Buttons & badges" description="Interactive controls with consistent states." />
        <div className="control-row">
          {(['primary', 'secondary', 'ghost'] as const).map(variant => <Button key={variant} variant={variant}
            aria-pressed={selected === variant} onClick={() => setSelected(variant)}>
            {variant[0].toUpperCase() + variant.slice(1)}</Button>)}
        </div>
        <p className="control-feedback" aria-live="polite">Selected style: {selected}</p>
        <div className="control-row badge-row"><Badge tone="cyan">Available</Badge><Badge tone="amber">Review</Badge>
          <Badge tone="violet">Preview</Badge><Badge>Planned</Badge></div>
        <div className="tooltip-row"><Tooltip label="A reusable hint shown on hover or keyboard focus.">Component hint</Tooltip></div>
      </Panel>
    </div>
    <Panel>
      <SectionHeader eyebrow="04 / Data display" title="Table & inputs" description="Design-only field examples. Search and filter the sample rows." />
      <div className="field-grid"><SearchInput label="Search sample fields" value={search} onChange={setSearch} placeholder="Search fields" />
        <SelectField label="Availability" value={filter} onChange={setFilter} options={[
          { value: 'all', label: 'All states' }, { value: 'available', label: 'Available' }, { value: 'unavailable', label: 'Unavailable' },
        ]} /></div>
      {rows.length ? <DataTable caption="Design-only field examples" headings={['Field', 'Format', 'State']}
        rows={rows.map(row => [row[0], row[1], <Badge key={row[0]} tone={row[2] === 'Available' ? 'cyan' : 'amber'}>{row[2]}</Badge>])} />
        : <StateMessage kind="empty" title="No matching sample fields">Change the search or availability filter.</StateMessage>}
    </Panel>
    <div className="preview-grid lower-grid">
      <Panel>
        <SectionHeader eyebrow="05 / Feedback" title="Interface states" />
        <Tabs id="state-preview" items={stateTabs} value={tab} onChange={setTab} />
        <div role="tabpanel" id="state-preview-panel" aria-labelledby={'state-preview-' + tab} className="state-panel">
          {tab === 'empty' && <StateMessage kind="empty" title="No records yet">An empty state explains what belongs here.</StateMessage>}
          {tab === 'loading' && <Skeleton />}
          {tab === 'error' && <StateMessage kind="error" title="Unable to load">An error state can explain a failed request.</StateMessage>}
        </div>
      </Panel>
      <ChartContainer title="Chart container">
        <p className="muted">A shared frame for future visualizations. No chart data is displayed.</p>
        <StatCard label="Sample field" value="—" note="Design-only placeholder" />
      </ChartContainer>
    </div>
  </>
}
