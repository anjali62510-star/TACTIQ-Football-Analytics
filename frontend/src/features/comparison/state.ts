import { validSampleContext, validQuality, validExposure } from './types'
import type { Exposure, SampleContext, ComparisonQuality } from './types'
export type Mode = 'team' | 'player'
export interface ComparisonState {
  mode: Mode; left: string; right: string; competition: string; season: string
  from: string; to: string; limit: string
}
export interface ComparisonSource {
  match_id: number; date: string | null; source_revision: string | null; input_fingerprint: string | null
}
export interface ComparisonEntity {
  sample_context?: SampleContext | null; exposure?: Exposure | null
  id: number; name: string | null; metric_version: string; metrics: Record<string,number | null>
  context: Record<string,number | null>; coverage: Record<string,number>; warnings: string[]
  sample: { matches: number; first_date: string | null; last_date: string | null; undated_matches: number; sources: ComparisonSource[] }
}
export interface ComparisonResult {
  quality?: ComparisonQuality | null
  mode: Mode; left: ComparisonEntity; right: ComparisonEntity; source: string; sample_windows_differ: boolean
}
export const emptyComparison = (): ComparisonState => ({
  mode:'team', left:'', right:'', competition:'', season:'', from:'', to:'', limit:''
})
const positive = (s: string) => /^\d+$/.test(s) && Number.isSafeInteger(Number(s)) && Number(s) > 0
const validDate = (s: string) => /^\d{4}-\d{2}-\d{2}$/.test(s) && !Number.isNaN(Date.parse(s)) &&
  new Date(s).toISOString().slice(0,10) === s

export function readComparison(hash: string): { state: ComparisonState; issue: string | null } {
  const p = new URLSearchParams(hash.replace(/^#?compare\??/, ''))
  const state: ComparisonState = { ...emptyComparison(), mode: p.get('mode') === 'player' ? 'player' : 'team',
    left:p.get('left') || '', right:p.get('right') || '', competition:p.get('competition') || '',
    season:p.get('season') || '', from:p.get('from') || '', to:p.get('to') || '', limit:p.get('limit') || '' }
  if (p.has('mode') && !['team','player'].includes(p.get('mode') || '')) return { state, issue:'Unknown comparison mode.' }
  if ([state.left,state.right,state.competition,state.season,state.limit].some(v => v && !positive(v)) || Number(state.limit) > 200)
    return { state, issue:'IDs and sample limits must be positive numbers. The sample limit is at most 200.' }
  if ([state.from,state.to].some(v => v && !validDate(v)) || (state.from && state.to && state.from > state.to))
    return { state, issue:'Choose a valid date range with the start on or before the end.' }
  if (state.left && state.left === state.right) return { state, issue:'Choose two different entities.' }
  return { state, issue:null }
}
export function comparisonHash(s: ComparisonState) {
  const p = new URLSearchParams({ mode:s.mode })
  for (const [key,value] of Object.entries({ left:s.left, right:s.right, competition:s.competition,
    season:s.season, from:s.from, to:s.to, limit:s.limit })) if (value) p.set(key,value)
  return '#compare?' + p.toString()
}
export function comparisonPath(s: ComparisonState) {
  const p = new URLSearchParams({ mode:s.mode, left_id:s.left, right_id:s.right })
  for (const [key,value] of Object.entries({ competition_id:s.competition, season_id:s.season,
    date_from:s.from, date_to:s.to, sample_limit:s.limit })) if (value) p.set(key,value)
  return '/comparisons?' + p.toString()
}
export function metricValue(value: number | null | undefined, digits = 0, unit = '') {
  return value == null || !Number.isFinite(value) ? 'Unavailable' : value.toFixed(digits) + unit
}
export function barPercent(value: number | null, max: number) {
  return value == null || max <= 0 ? 0 : Math.max(0, Math.min(100, 100 * value / max))
}

export function validComparisonContext(data:ComparisonResult) {
  return (!data.quality || validQuality(data.quality)) && [data.left,data.right].every(e =>
    (!e.sample_context || validSampleContext(e.sample_context)) && (!e.exposure || validExposure(e.exposure)))
}
