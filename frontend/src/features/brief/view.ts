import type { Explanation } from '../insights/AIExplanation'
import { evidenceValue, label } from '../insights/TacticalInsights'
import type { Brief, BriefView, SectionId } from './types'

export function briefView(report: Brief, selected: ReadonlySet<SectionId>, explanations: Record<string, Explanation>): BriefView {
  const m = report.match
  const title = (m.home_team_name || 'Team ' + m.home_team_id) + ' vs ' + (m.away_team_name || 'Team ' + m.away_team_id)
  const score = m.home_score == null || m.away_score == null ? 'Score unavailable' : m.home_score + ' : ' + m.away_score
  const context = [m.competition_name, m.season_name, m.date].filter(Boolean).join(' · ') || 'Match context unavailable'
  const provenance = ['StatsBomb Open Data · Match ' + m.match_id, report.report_version,
    'Revision ' + (report.source?.source_revision || 'Unavailable'),
    'Snapshot ' + (report.source?.snapshot_fingerprint || 'Unavailable')].join(' · ')
  return { title, score, context, provenance, sections: report.sections.filter(s => selected.has(s.id)).map(s => ({
    id:s.id, title:s.title, paragraphs:s.paragraphs, tables:s.tables,
    findings:s.insights.map(i => {
      if (s.id === 'ai') {
        const e = explanations[i.insight_id]
        return { id:i.insight_id, title:i.title, lines:e ? [
          'AI summary: ' + e.summary, 'Numerical evidence: ' + e.evidence_explanation,
          'Possible tactical interpretation: ' + e.tactical_interpretation,
          ...e.limitations.map(l => 'Limitation: ' + l),
          'Evidence confidence: ' + e.confidence_label + ' · ' + e.provider + ' · ' + e.model + ' · ' + e.generated_at
        ] : ['No AI explanation generated.'] }
      }
      return { id:i.insight_id, title:i.title, lines:[
        i.explanation, [i.team_name, i.player_name, 'Significance: ' + i.significance,
          'Sample: ' + i.sample_size + ' ' + i.sample_unit, 'Rule: ' + i.rule_id + ' ' + i.rule_version,
          'Insight: ' + i.insight_id].filter(Boolean).join(' · '),
        ...i.evidence.map(e => [label(e.metric) + ': ' + evidenceValue(e),
          e.entity_id == null ? '' : 'ID ' + e.entity_id, e.period == null ? '' : 'Period ' + e.period,
          e.zone || '', e.formula ? 'Formula: ' + e.formula : '',
          e.event_ids.length ? 'Events: ' + e.event_ids.join(', ') : ''].filter(Boolean).join(' · ')),
        ...i.limitations.map(l => 'Limitation: ' + l), i.coverage_complete ? 'Rule inputs available; upstream completeness unknown.' : 'Rule inputs incomplete.'
      ] }
    })
  })) }
}
