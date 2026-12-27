# Team performance profiles

The directory at `#teams` searches source team names and filters matches by competition and season. Team identity uses the original StatsBomb team ID across matches. Open `#team/{team_id}` directly or follow a link from Match Center, player profiles or an opponent in team history.

## API

- `GET /api/v1/teams` supports `q`, `competition_id`, `season_id`, `limit` and `offset`. Match counts reflect the selected scope.
- `GET /api/v1/teams/{id}` returns the source identity.
- `GET /api/v1/teams/{id}/metrics` supports competition and season filters and returns totals, venue splits and chronological trend points.
- `GET /api/v1/teams/{id}/matches` supports the same scope, pagination, `side=home|away`, `outcome=win|draw|loss` and `sort=newest|oldest`.

The profile scope controls totals, trends and history. History venue and result filters affect the table only. Scores are displayed from the selected team's perspective. The stored score determines the result, so a drawn match decided by a shootout remains a draw here.

## Methodology

The service reads existing stored matches and calls the [team](../methodology/team-match.md), [shot](../methodology/shot-analytics.md), [passing](../methodology/passing-analytics.md) and [player](../methodology/player-match.md) calculators. Defensive counts include unattributed team events as well as player events, each once. Score totals include own goals as recorded in the match score. Shot goals, conversion and goals minus xG use eligible ordinary shot goals and exclude own goals. Conversion divides shot goals by eligible shots. Pass completion divides completed passes by classified passes. Progressive passes use the existing coordinate and classification rules.

Event metrics exclude shootouts and use periods 1–4. xG is the sum of supplied StatsBomb shot xG, with no imputation. The interface shows shots with xG against total shots and displays unavailable totals when any contributing match lacks coverage. Progressive pass counts are unavailable when any eligible pass cannot be classified for progression. Zero is shown only for complete observations. Aggregated percentages are recomputed from counts, not averaged across matches.

Charts show raw counts or xG per match with labeled units. Goal series share a scale. xG uses its own scale. Venue and result controls change the displayed trend. Venue summaries show sample sizes and recorded outcomes. Event data does not establish continuous tracking or physical workload.

## Verification and limitations

Run `.\.venv\Scripts\python.exe -m unittest discover -s tests -q` from the repository root and `pnpm test`, `pnpm typecheck`, `pnpm build`, `pnpm test:e2e` from `frontend`. Real-data tests use the three locally loaded StatsBomb matches. Browser tests require the local SQLite archive and a supported browser.

Metrics are calculated on demand. Large archives may need cached aggregates and paginated trend series. No database migration, ranking or tactical inference is required.
