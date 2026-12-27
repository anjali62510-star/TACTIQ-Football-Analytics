import { after, test } from 'node:test'
import assert from 'node:assert/strict'
import { createServer } from 'vite'

const server = await createServer({ server: { middlewareMode: true, hmr: false, ws: false }, appType: 'custom' })
after(() => server.close())
const { discoverMatches, defaultFilters, sortOptions, updateScope, teamsInScope } =
  await server.ssrLoadModule('/src/features/matches/discovery.ts')

// Match metadata from the three imported source matches.
const matches = [
  { match_id: 3869685, home_team_id: 779, away_team_id: 771, home_team_name: 'Argentina',
    away_team_name: 'France', competition_id: 43, competition_name: 'FIFA World Cup',
    season_id: 106, season_name: '2022', date: '2022-12-18', home_score: 3, away_score: 3 },
  { match_id: 3869519, home_team_id: 779, away_team_id: 785, home_team_name: 'Argentina',
    away_team_name: 'Croatia', competition_id: 43, competition_name: 'FIFA World Cup',
    season_id: 106, season_name: '2022', date: '2022-12-13', home_score: 3, away_score: 0 },
  { match_id: 8658, home_team_id: 771, away_team_id: 785, home_team_name: 'France',
    away_team_name: 'Croatia', competition_id: 43, competition_name: 'FIFA World Cup',
    season_id: 3, season_name: '2018', date: '2018-07-15', home_score: 4, away_score: 2 },
]
const ids = (filters, rows = matches) => discoverMatches(rows, { ...defaultFilters, ...filters }).map(m => m.match_id)

test('search finds either team, ID, competition and season with trimmed case-insensitive input', () => {
  assert.deepEqual(ids({ search: '  aRgEnTiNa  ' }), [3869685, 3869519])
  assert.deepEqual(ids({ search: 'France' }), [3869685, 8658])
  assert.deepEqual(ids({ search: 'croatia' }), [3869519, 8658])
  assert.deepEqual(ids({ search: '3869685' }), [3869685])
  assert.equal(ids({ search: 'world cup' }).length, 3)
  assert.deepEqual(ids({ search: '2018' }), [8658])
  assert.deepEqual(ids({ search: 'no match' }), [])
})

test('combined filters, clearing and dependent team scope', () => {
  assert.deepEqual(ids({ competition: '43', season: '106', team: '779', result: 'home', search: 'Croatia' }), [3869519])
  assert.deepEqual(ids({ result: 'draw' }), [3869685])
  assert.deepEqual(ids({ result: 'away' }), [])
  assert.deepEqual(ids(defaultFilters), [3869685, 3869519, 8658])
  const scoped = updateScope({ ...defaultFilters, team: '779' }, matches, '43', '3')
  assert.equal(scoped.team, '')
  assert.equal(updateScope({ ...defaultFilters, team: '771' }, matches, '43', '3').team, '771')
  assert.deepEqual(teamsInScope(matches, '43', '3').map(t => t.name), ['Croatia', 'France'])
})

test('all sort orders are stable, non-mutating and place missing values last', () => {
  const expected = {
    newest: [3869685, 3869519, 8658], oldest: [8658, 3869519, 3869685],
    home: [3869685, 3869519, 8658], away: [3869519, 8658, 3869685],
    competition: [3869685, 3869519, 8658],
    'goals-high': [3869685, 8658, 3869519], 'goals-low': [3869519, 3869685, 8658],
  }
  const original = structuredClone(matches)
  const missing = { ...matches[0], match_id: 1, date: null, home_team_name: null,
    away_team_name: null, competition_name: null, home_score: null }
  for (const { value } of sortOptions) {
    assert.deepEqual(ids({ sort: value }), expected[value], value)
    assert.equal(ids({ sort: value }, [...matches, missing]).at(-1), 1, value)
  }
  assert.deepEqual(matches, original)
})
