# Cross-match player scouting

Player Scouting aggregates the existing player-match metrics over selected imported matches. It uses source player IDs to preserve identity across teams and matches. Team filters restrict the player's own lineup membership. Each player and match contributes at most once.

## Scope and participation

A confirmed appearance is a recorded start, substitution on or substitution off. A listed-only classification requires a complete starting XI and substitution references with no evidence of play. Partial or contradictory records can remain unknown. See [comparison reliability](comparison-reliability.md) for exposure and per-90 rules. A player explicitly recorded as neither is listed only. Other participation states are unknown. Metrics aggregate confirmed appearances. Unknown participation makes aggregate metrics unavailable. Listed matches, confirmed appearances and unknown appearances remain separate. Starts and substitutions use the existing player-match flags. Playing seconds are estimated from event-clock boundaries, substitution events and dismissals. Incomplete clocks or participation can make the estimate unavailable. Minutes are seconds divided by 60 and are never tracking-derived.

## Metric definitions

The underlying definitions are in [player match metrics](player-match.md) and [passing analytics](passing-analytics.md). Goals count ordinary player shot goals, excluding own goals and shootouts. Assists use source goal-assist pass attributes. Goal contributions sum goals and assists. Shots and shots on target use the existing shot classifier. xG sums supplied StatsBomb values and non-penalty xG excludes penalties. No xG model is fitted.

Pass attempts count recorded passes in play periods. Completed and incomplete passes use the existing outcome classifier. Completion is 100 × completed / (completed + incomplete). Unclassified passes are excluded from that denominator. Key passes use existing event-link and assist rules. Progressive passes use the existing direction, distance and outcome rules. A missing classification makes the strict total unavailable. Crosses and through balls use existing pass attributes.

Tackles count tackle duels. Interceptions, recoveries, clearances and blocks count their respective recorded event types. Fouls committed count recorded committed fouls. Yellow and red cards follow the existing card classification. Event metrics exclude shootouts.

For each metric the total sums the confirmed appearances and the per-appearance value divides by their count. A total is unavailable if any required appearance lacks the metric, if participation is unknown, or if there are no confirmed appearances. Coverage reports the number of eligible values and confirmed appearances. A recorded zero remains zero. Minimum, maximum and population standard deviation are shown only for complete metrics with at least two appearances. Standard deviation uses the number of appearances as its divisor.

## Findings and limits

A finding for goal contributions, pass attempts or tackles requires at least two eligible appearances and a positive value in every eligible appearance. Evidence lists the match IDs and values, with eligible and selected appearance counts. Partial coverage is visible. These rules describe recorded involvement and do not measure quality, potential or recruitment suitability.

Match rows include team, opponent, competition, season, positions from recorded intervals, source revision and snapshot fingerprint when available. Position filters match any recorded interval in scope. Mixed competition or season scopes are flagged. Small samples and different opponents limit comparisons. Event data cannot establish speed, off-ball movement, fitness, mentality or injury risk.
