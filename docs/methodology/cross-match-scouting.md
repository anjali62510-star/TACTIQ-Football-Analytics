# Cross-match scouting

Scouting Intelligence aggregates selected imported matches for one team. It reuses the Team Profile metrics and existing shot and pass classifications. It complements the single-match Intelligence Brief and Comparison Studio.

## Architecture

The API queries match metadata for the team, validates competition, season, venue and explicit match selection, and loads only selected snapshots in batches of ten. Existing analytics produce match-level metrics. Cross-match modules aggregate metrics, summarize event locations and evaluate deterministic rules. The response includes source revisions, fingerprints, exclusions and coverage. No database writes or AI calls occur.

## API

- `GET /api/v1/teams/{team_id}/scouting-matches` returns a paginated metadata catalog. Filters include `competition_id`, `season_id`, `side` (home or away), `limit` and `offset`.
- `GET /api/v1/teams/{team_id}/scouting` returns metrics, fingerprints, match trends, findings and provenance. Repeat `match_id` to select matches. Omitting it selects the filtered scope. Up to 100 matches may be selected.
- Optional `min_matches` (2–10), `recurrence` (greater than 0.5 through 1), `high_shots` and `low_shots` configure screening. Low must be less than high.

Unknown teams return 404. Duplicate, out-of-scope or cross-team selections return 422. Exclusions identify filter and selection reasons, with the first 200 returned and a total count. The workspace share URL preserves the submitted team, filters and match IDs.

## Metric definitions

All totals and per-match averages require a value for every selected match. Each metric reports its eligible and selected match counts. A missing value makes the total and average unavailable. Zero remains a valid observed count.

| Metric | Definition |
| --- | --- |
| Goals | Source match score for the team |
| Shots and shots on target | Existing eligible shot classification, excluding shootouts |
| xG and non-penalty xG | Sum of supplied shot xG, with penalties excluded for non-penalty xG |
| Average xG per shot | Pooled xG divided by eligible shots |
| Shot goals minus xG | Ordinary shot goals minus supplied xG |
| Pass completion | Completed divided by completed plus incomplete passes, pooled across matches |
| Progressive passes | Existing completed progressive classification, available only with complete classification |
| Key passes, through balls and crosses | Existing pass classifications and source attributes |
| Defensive actions | Recorded tackles, interceptions, recoveries, clearances, blocks, fouls and cards, including unattributed team actions |
| Variability | Minimum, maximum and population standard deviation across at least two complete match values |

Per-match averages divide totals by the number of selected matches. Pass completion excludes unclassified outcomes. Event metrics exclude shootouts. See [metrics](metrics.md), [passing](passing-analytics.md) and [shot analytics](shot-analytics.md) for underlying definitions.

## Tactical fingerprint

Shot locations use the StatsBomb 120 × 80 attacking grid, split into longitudinal and lateral thirds. Passing channels use the start and end lateral thirds independently. Progressive start zones use x in [0,40), [40,80) and [80,120]. Counts use valid coordinates only and show mapped coverage. Identified progression is explicitly a partial subset when unknown classifications exist. Strict progression is unavailable in that case. Defensive distribution compares counts of listed actions. Match charts show individual values and their range.

## Findings

A recurring finding requires at least two eligible matches and the configured fraction of eligible matches meeting the rule. Default recurrence is 60%. Thresholds are screening choices and carry no league-adjusted significance.

- Shot volume uses at least 10 shots for higher volume and at most 8 for lower volume.
- Half comparisons count shots in periods 1 and 2, including stoppage time. Extra time is excluded.
- A leading passing channel requires at least 10 mapped passes and 85% coordinate coverage per eligible match. Ties have no leader.
- A leading progressive zone requires complete classification and at least 5 progressive passes.
- Defensive volume uses at least 12 combined recorded tackles and interceptions.
- xG variation is labeled separately when the maximum minus minimum match xG reaches 0.75. This describes variation across the sample.

Findings include match IDs, values, source revisions, snapshot fingerprints and available example event IDs. Follow a match link to inspect its source-backed analysis. Evidence IDs may be a subset of the counted events.

## Limitations

The imported archive is small. Mixed competitions or seasons are explicitly flagged and pooled only as selected. Two matches cannot establish a team's general style. Event locations describe recorded actions and provide no continuous tracking, formations, off-ball movement or coaching intent. Counts depend on opportunities. Missing xG and classifications remain unavailable. Larger scopes should be narrowed to at most 100 matches.
