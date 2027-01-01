export interface SourceCoverage {
  selected_matches:number; usable_matches:number; reconciled_matches:number; unknown_matches:number
  incomplete_matches:number; unavailable_matches:number; observed_events:number|null; event_count_known_matches:number
  upstream_completeness:'unknown'
}
export interface SampleContext {
  coverage?:SourceCoverage|null
  selected_matches:number; context_matches:number; unknown_appearances:number; home:number; away:number
  unknown_venue:number; unknown_opponents:number; opponents:{id:number;name:string|null;matches:number}[]
  dates:string[]; undated:number; missing_provenance:number; event_coverage:'unverified'; source_reconciliation?:Record<string,number>
}
export interface Exposure {
  selected_matches:number; confirmed_appearances:number; unknown_appearances:number
  estimated_seconds:number|null; time_complete:boolean; timed_appearances:number; per_90:Record<string,number|null>
}
export interface ComparisonQuality {
  status:'descriptive'|'context_differences'|'incomplete'; shared_opponent_ids:number[]
  warnings:{code:string;message:string}[]; opponent_adjusted:boolean
}
const record = (v:unknown):v is Record<string,unknown> => typeof v === 'object' && v !== null && !Array.isArray(v)
export function validSampleContext(v:unknown):v is SampleContext {
  if (!record(v)) return false
  return v.event_coverage === 'unverified' && ['selected_matches','context_matches','unknown_appearances','home','away','unknown_venue','unknown_opponents',
    'undated','missing_provenance'].every(k => typeof v[k] === 'number' && Number.isFinite(v[k])) &&
    Array.isArray(v.dates) && v.dates.every(d => typeof d === 'string') && Array.isArray(v.opponents) &&
    v.opponents.every(o => record(o) && typeof o.id === 'number' && typeof o.matches === 'number' &&
      (o.name === null || typeof o.name === 'string'))
}
export function validQuality(v:unknown):v is ComparisonQuality {
  return record(v) && ['descriptive','context_differences','incomplete'].includes(String(v.status)) &&
    Array.isArray(v.shared_opponent_ids) && v.shared_opponent_ids.every(n => typeof n === 'number') &&
    typeof v.opponent_adjusted === 'boolean' && Array.isArray(v.warnings) &&
    v.warnings.every(w => record(w) && typeof w.code === 'string' && typeof w.message === 'string')
}
export function validExposure(v:unknown):v is Exposure {
  return record(v) && ['selected_matches','confirmed_appearances','unknown_appearances','timed_appearances']
    .every(k => typeof v[k] === 'number') && typeof v.time_complete === 'boolean' &&
    (v.estimated_seconds === null || typeof v.estimated_seconds === 'number') && record(v.per_90) &&
    Object.values(v.per_90).every(n => n === null || typeof n === 'number' && Number.isFinite(n))
}
