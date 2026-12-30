import type { ComparisonEntity, ComparisonResult, Mode } from './state'
import { barPercent, metricValue } from './state'
import { playingTime } from '../players/types'
import { Panel, SectionHeader } from '../../components/ui'
import { SampleDetails } from './SampleDetails'

type Metric = [string, string, number?, string?, string?]
const teamGroups: { title:string; metrics:Metric[] }[] = [
  { title:'Results', metrics:[['goals_scored','Goals scored',0,'','Stored match scores include own goals.'],
    ['goals_conceded','Goals conceded'],['goal_difference','Goal difference']] },
  { title:'Attacking', metrics:[['shots','Shots'],['shots_on_target','On target'],['xg','Expected goals',2,'','Sum of supplied shot xG.'],
    ['non_penalty_xg','Non-penalty xG',2],['shot_accuracy_pct','Shot accuracy',1,'%','On-target shots divided by eligible shots.']] },
  { title:'Passing', metrics:[['passes_attempted','Pass attempts'],['pass_completion_pct','Pass completion',1,'%','Completed divided by classified passes.'],
    ['progressive_passes','Progressive passes',0,'','Unavailable when progression classification is incomplete.']] },
  { title:'Defensive actions', metrics:[['tackles','Tackles'],['interceptions','Interceptions'],['recoveries','Recoveries'],
    ['clearances','Clearances'],['blocks','Blocks']] },
]
const playerGroups: { title:string; metrics:Metric[] }[] = [
  { title:'Attacking', metrics:[['goals','Goals'],['assists','Assists',0,'','Passes flagged as goal assists.'],['shots','Shots'],
    ['xg','Expected goals',2],['non_penalty_xg','Non-penalty xG',2]] },
  { title:'Passing', metrics:[['passes_attempted','Pass attempts'],['pass_completion_pct','Pass completion',1,'%','Completed divided by classified passes.'],
    ['key_passes','Key passes'],['progressive_passes','Progressive passes',0,'','Unavailable when progression classification is incomplete.']] },
  { title:'Defensive actions', metrics:[['tackles','Tackles'],['interceptions','Interceptions'],['recoveries','Recoveries'],
    ['clearances','Clearances'],['blocks','Blocks']] },
  { title:'Discipline', metrics:[['fouls_committed','Fouls'],['yellow_cards','Yellow cards'],['red_cards','Red cards']] },
]
function name(e: ComparisonEntity) { return e.name || 'Entity ' + e.id }

function Sample({ entity:e, mode }: { entity:ComparisonEntity; mode:Mode }) {
  const c = e.context
  return <div className="compare-sample">
    <h3>{name(e)}</h3><p>{e.sample.matches} {mode === 'team' ? 'matches' : 'listed matches'} · ID {e.id}</p>
    <p>{e.sample.first_date || 'Unknown date'} to {e.sample.last_date || 'Unknown date'}</p>
    {mode === 'team' ? <><p>{metricValue(c.wins)} W / {metricValue(c.draws)} D / {metricValue(c.losses)} L ·
      {' '}{metricValue(c.home_matches)} home / {metricValue(c.away_matches)} away</p>
      <p>Home {metricValue(c.home_wins)} W / {metricValue(c.home_draws)} D / {metricValue(c.home_losses)} L</p>
      <p>Away {metricValue(c.away_wins)} W / {metricValue(c.away_draws)} D / {metricValue(c.away_losses)} L</p></> :
      <p>{metricValue(c.appearances)} appearances · {metricValue(c.starts)} starts · {playingTime(c.playing_seconds ?? null)}</p>}
    <SampleDetails context={e.sample_context} exposure={e.exposure} />
    {e.sample.undated_matches > 0 && <p className="coverage-warning">{e.sample.undated_matches} undated matches</p>}
  </div>
}

function Chart({ data }: { data: ComparisonResult }) {
  const metrics: Metric[] = data.mode === 'team' ? [['goals_scored','Goals scored'],['xg','Expected goals',2],['shots','Shots']] :
    [['goals','Goals'],['xg','Expected goals',2],['shots','Shots']]
  return <Panel><SectionHeader eyebrow="Visual comparison" title="Attacking output"
    description="Each metric uses its own shared scale across both selections. Values are totals." />
    <div className="compare-charts">{metrics.map(([key,label,digits]) => {
      const max = Math.max(0,data.left.metrics[key] ?? 0,data.right.metrics[key] ?? 0)
      return <div className="compare-chart" key={key}><h3>{label}</h3>
        {[data.left,data.right].map((e,i) => <div className="compare-bar" key={e.id}>
          <span>{name(e)}</span><div className="compare-track" aria-hidden="true"><i className={i ? 'compare-violet' : ''}
            style={{ width:barPercent(e.metrics[key],max) + '%' }} /></div>
          <strong>{metricValue(e.metrics[key],digits)}</strong></div>)}</div>
    })}</div>
  </Panel>
}

export function ComparisonResults({ data }: { data:ComparisonResult }) {
  const groups = data.mode === 'team' ? teamGroups : playerGroups
  return <div className="compare-results">
    <Panel><SectionHeader eyebrow="Selected sample" title="Comparison context" />
      <div className="compare-pair"><Sample entity={data.left} mode={data.mode} /><Sample entity={data.right} mode={data.mode} /></div>
      {(!data.left.sample.matches || !data.right.sample.matches) && <p className="coverage-warning">One or both selections have no matches in this scope. Metrics are unavailable.</p>}
      {data.quality && <div className="compare-note"><p>{data.quality.status === 'incomplete' ? 'Incomplete context' :
        data.quality.status === 'context_differences' ? 'Context differences' : 'Descriptive context'} · No opponent adjustment.
        {' '}{data.quality.shared_opponent_ids.length} shared opponents.</p>
        {data.quality.warnings.map(w => <p className="coverage-warning" key={w.code}>{w.message}</p>)}</div>}
      {!data.quality && data.sample_windows_differ && <p className="coverage-warning">The selected match dates or sample sizes differ. Totals may reflect different playing windows.</p>}
      <p className="compare-note">Source {data.source} · {data.left.metric_version} / {data.right.metric_version}. Charts show totals. Estimated per-90 rates appear where available.</p>
    </Panel>
    <Chart data={data} />
    <div className="compare-metric-grid">{groups.map(g => <Panel key={g.title}><SectionHeader title={g.title} />
      <div className="compare-metric-head"><span>Metric</span><strong>{name(data.left)}</strong><strong>{name(data.right)}</strong></div>
      {g.metrics.map(([key,label,digits,unit,definition]) => <div className="compare-metric-row" key={key}>
        <div><strong>{label}</strong>{definition && <small>{definition}</small>}</div>
        {[data.left,data.right].map(e => <div key={e.id}><strong>{metricValue(e.metrics[key],digits,unit)}</strong>
          <small>{e.coverage[key] ?? 0} / {e.sample_context?.context_matches ?? e.sample.matches} context match values</small>
          {e.exposure && key in e.exposure.per_90 && <small>{metricValue(e.exposure.per_90[key], 2)} per 90</small>}</div>)}
      </div>)}
    </Panel>)}</div>
    <Panel><SectionHeader title="Source and coverage" description="Match-value coverage counts defined match-level values. Missing totals remain unavailable." />
      <div className="compare-pair">{[data.left,data.right].map(e => <div key={e.id}>
        <h3>{name(e)}</h3><details><summary>{e.sample.sources.length} source matches</summary>
          <ul className="compare-sources">{e.sample.sources.map(s => <li key={s.match_id}>
            <a href={'#match/' + s.match_id}>{s.date || 'Undated'} · Match {s.match_id}</a>
            <small>Revision {s.source_revision || 'Unavailable'} · Fingerprint {s.input_fingerprint || 'Unavailable'}</small>
          </li>)}</ul></details>
        {e.warnings.map(w => <p className="coverage-warning" key={w}>{w}</p>)}
      </div>)}</div>
    </Panel>
  </div>
}
