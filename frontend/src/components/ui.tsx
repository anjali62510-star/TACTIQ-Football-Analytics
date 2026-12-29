import { useId } from 'react'
import type { ButtonHTMLAttributes, ReactNode } from 'react'
import { Icon } from './Icon'
import { EntityMark } from './EntityMark'
import type { IconName } from './Icon'

export function Button({ variant = 'secondary', children, className = '', ...props }:
  ButtonHTMLAttributes<HTMLButtonElement> & { variant?: 'primary' | 'secondary' | 'ghost' }) {
  return <button type="button" className={'button button--' + variant + ' ' + className} {...props}>{children}</button>
}

export function IconButton({ label, icon, buttonRef, ...props }:
  Omit<ButtonHTMLAttributes<HTMLButtonElement>, 'children'> & { label: string; icon: IconName; buttonRef?: React.Ref<HTMLButtonElement> }) {
  return <button ref={buttonRef} type="button" className="icon-button" aria-label={label} title={label} {...props}><Icon name={icon} /></button>
}

export function Badge({ children, tone = 'neutral' }: { children: ReactNode; tone?: 'neutral' | 'cyan' | 'amber' | 'violet' }) {
  return <span className={'badge badge--' + tone}>{children}</span>
}

export function SectionHeader({ eyebrow, title, description, action }: {
  eyebrow?: string; title: string; description?: string; action?: ReactNode
}) {
  return <div className="section-header">
    <div>{eyebrow && <div className="eyebrow">{eyebrow}</div>}<h2>{title}</h2>
      {description && <p>{description}</p>}</div>{action}
  </div>
}

function workspaceIcon(title: string, eyebrow: string): IconName {
  const text = (title + ' ' + eyebrow).toLowerCase()
  if (text.includes('player')) return 'player'
  if (text.includes('team')) return 'team'
  if (text.includes('competition')) return 'trophy'
  if (text.includes('comparison')) return 'compare'
  if (text.includes('opposition')) return 'target'
  if (text.includes('scouting')) return 'compass'
  if (text.includes('quality')) return 'database'
  if (text.includes('methodology')) return 'book'
  if (text.includes('brief')) return 'brief'
  if (text.includes('match')) return 'match'
  return 'grid'
}

export function PageHeader({ eyebrow, title, description, action, identity }: {
  eyebrow: string; title: string; description: string; action?: ReactNode; identity?: 'team' | 'player'
}) {
  return <div className="page-header"><div><div className="eyebrow"><span className="eyebrow-line" />{eyebrow}</div>
    <h1>{title}</h1><p>{description}</p></div>{action || (identity ? <EntityMark name={title} kind={identity} /> :
      <span className="page-header-symbol" aria-hidden="true"><Icon name={workspaceIcon(title, eyebrow)} /></span>)}</div>
}

export function Panel({ children, className = '' }: { children: ReactNode; className?: string }) {
  return <section className={'panel ' + className}>{children}</section>
}

export function StatCard({ label, value, note }: { label: string; value: string; note: string }) {
  return <div className="stat-card"><div className="stat-label">{label}</div><strong>{value}</strong><span>{note}</span></div>
}

export function SearchInput({ value, onChange, placeholder = 'Search', label }: {
  value: string; onChange: (value: string) => void; placeholder?: string; label: string
}) {
  const id = useId()
  return <div className="field"><label htmlFor={id}>{label}</label><div className="input-wrap">
    <Icon name="search" /><input id={id} value={value} onChange={e => onChange(e.target.value)} placeholder={placeholder} />
  </div></div>
}

export function SelectField({ label, value, onChange, options, disabled }: {
  label: string; value: string; onChange: (value: string) => void; options: { value: string; label: string }[]; disabled?: boolean
}) {
  const id = useId()
  return <div className="field"><label htmlFor={id}>{label}</label>
    <select id={id} disabled={disabled} value={value} onChange={e => onChange(e.target.value)}>
      {options.map(o => <option key={o.value} value={o.value}>{o.label}</option>)}
    </select></div>
}

export function Tabs({ items, value, onChange, id }: {
  items: { id: string; label: string }[]; value: string; onChange: (value: string) => void; id: string
}) {
  return <div className="tabs" role="tablist" aria-label="Preview tabs">
    {items.map((item, index) => <button key={item.id} type="button" role="tab" id={id + '-' + item.id}
      aria-controls={id + '-panel'} aria-selected={value === item.id} tabIndex={value === item.id ? 0 : -1}
      onClick={() => onChange(item.id)} onKeyDown={e => {
        let next = index
        if (e.key === 'ArrowRight') next = (index + 1) % items.length
        else if (e.key === 'ArrowLeft') next = (index + items.length - 1) % items.length
        else if (e.key === 'Home') next = 0
        else if (e.key === 'End') next = items.length - 1
        else return
        e.preventDefault()
        onChange(items[next].id)
        document.getElementById(id + '-' + items[next].id)?.focus()
      }}>{item.label}</button>)}
  </div>
}

export function DataTable({ headings, rows, caption }: { headings: string[]; rows: ReactNode[][]; caption: string }) {
  return <div className="table-scroll"><table><caption className="sr-only">{caption}</caption>
    <thead><tr>{headings.map(h => <th key={h} scope="col">{h}</th>)}</tr></thead>
    <tbody>{rows.map((row, i) => <tr key={i}>{row.map((cell, j) => <td key={j}>{cell}</td>)}</tr>)}</tbody>
  </table></div>
}

export function StateMessage({ kind, title, children }: {
  kind: 'empty' | 'error'; title: string; children: ReactNode
}) {
  return <div className={'state-message state-message--' + kind}>
    <Icon name={kind === 'error' ? 'alert' : 'layers'} /><div><strong>{title}</strong><p>{children}</p></div>
  </div>
}

export function Skeleton() {
  return <div className="skeleton" role="status" aria-label="Loading preview">
    <span /><span /><span />
  </div>
}

export function ChartContainer({ title, children }: { title: string; children: ReactNode }) {
  return <Panel className="chart-container"><SectionHeader title={title} />{children}</Panel>
}

export function Tooltip({ label, children }: { label: string; children: ReactNode }) {
  const id = useId()
  return <span className="tooltip"><button type="button" className="tooltip-trigger" aria-describedby={id}>{children}</button>
    <span id={id} role="tooltip">{label}</span></span>
}
