# Competition intelligence methodology

Competition Intelligence describes the imported StatsBomb match sample. It does not establish that a tournament or season is complete. The current archive contains one competition and three matches across two seasons. Select a season to avoid pooling different editions.

## Scope and provenance

Competition and season IDs come from the relational catalog. A match is counted once by source match ID. Discovery reports imported match counts and matches with events or ingestion provenance. These indicators establish presence, not full event completeness. The trend response includes source revision and snapshot fingerprint where available. Missing provenance and pooled seasons are flagged.

## Metrics

- Goals scored and conceded use the existing team match score rules. A recorded draw remains a draw in the score-based outcome distribution, including a match decided by a shootout.
- Match totals sum both teams once per match. Per-match averages divide the complete total by selected matches. Team venue summaries contain one team per match for each venue.
- Shots follow the existing shot classifier in playing periods 1–4. Shootouts and own goals are excluded from ordinary shot goals.
- xG sums supplied shot values. Non-penalty xG excludes penalties. Missing required xG or penalty classification makes the corresponding total unavailable.
- Passing completion is 100 × completed / (completed + incomplete). Unclassified outcomes are excluded from the denominator. A zero denominator yields unavailable.
- Progressive passes use the existing direction, distance and outcome rules. A missing classification makes the strict count unavailable.
- Defensive measures count recorded tackles, interceptions, recoveries, clearances, blocks, committed fouls and cards. Counts include unattributed team actions where supported.
- Player totals use confirmed starts or substitutions on. Listed players and confirmed appearances differ. Goals, assists, shots, xG, passing and defensive contributions follow the existing player metrics.

Each aggregate reports eligible matches. Totals and averages require complete values for the selected scope. A recorded zero remains zero. Leaderboards sort the chosen metric, put unavailable values last and break ties by source ID. Minimum appearances uses confirmed player appearances or team matches. No composite rating is calculated.

## Trends

Per-match trends divide the sum of complete match values by selected matches. Period comparisons use recorded shots, ordinary shot goals and strictly classified progressive passes in periods 1 and 2. Extra time and shootouts are excluded from these comparisons. Pooled pass completion uses classified pass counts rather than an average of match percentages. Each measure includes match evidence, a formula and eligible sample size.

These are descriptive observations. A small sample cannot establish a tournament-wide pattern or causal effect. Event locations do not provide continuous tracking, off-ball movement or defensive shape. No missing matches or league standings are inferred.

See [team metrics](team-match.md), [passing](passing-analytics.md) and [player metrics](player-match.md) for underlying classifications.
