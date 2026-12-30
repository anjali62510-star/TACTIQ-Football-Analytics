# Comparison Studio

Open Comparison Studio from the navigation. Choose Teams or Players, search for two distinct entities and select them. The address includes the mode, source IDs and shared filters. Refreshing or sharing the address restores the selections.

## Scope and interpretation

Competition, season and inclusive date bounds apply to both entities. The optional latest-match limit applies independently to each entity after filtering, ordered by date and match ID. Player samples include listed substitutes. An appearance means a start or substitution on. Playing time uses the event-clock estimate described in the [player methodology](../methodology/player-match.md).

Equal filters can yield different match dates or sample sizes. The studio flags differing date sequences and undated records. Totals should be interpreted alongside match counts, dates and player playing time. The source panel lists match IDs, revisions and fingerprints. A missing metric stays unavailable when any contributing match lacks a value. Coverage counts show how many match-level values were available. Empty samples have unavailable metrics.

## Metrics and charts

The API reuses the [team](../methodology/team-match.md), [shot](../methodology/shot-analytics.md), [passing](../methodology/passing-analytics.md) and [player](../methodology/player-match.md) calculations. Stored scores determine team results, including own goals. Shootout winners are not inferred. Event statistics exclude shootouts. Player goals exclude own goals. xG sums supplied shot values and requires complete coverage. Non-penalty xG excludes penalties. Shot accuracy divides on-target shots by eligible shots when outcomes are classified. Pass completion divides completed passes by classified passes. Progressive counts require complete classification.

Charts display raw totals with a shared scale for each metric. Each metric has its own scale. Player metric rows also show estimated per-90 rates when exposure is complete. Opponents, venue counts and contextual warnings appear alongside the selected samples. Differences describe the selected records and do not establish causes. See [comparison reliability](../methodology/comparison-reliability.md).

## API

`GET /api/v1/comparisons` accepts `mode=team|player`, `left_id`, `right_id` and optional `competition_id`, `season_id`, `date_from`, `date_to` and `sample_limit` (1–200). Dates use ISO format. Unknown entities return 404. Invalid filters and duplicate selections return 422.

The response includes each entity's metrics, context, sample dates, source records, metric version, coverage and warnings. Snapshot inputs are loaded in batches and shared across selections. Calculations run on demand. Large archives may need cached results and paginated source lists.

## Verification

Run the repository's Python unittest discovery suite and the frontend test, typecheck, build and browser test scripts. The comparison tests reconcile the three local StatsBomb matches with existing profiles. The browser suite exercises both modes, shared URLs, keyboard controls, recovery and responsive layouts. SQLite integrity and foreign-key checks can be run with a read-only connection.
