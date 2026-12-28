# Opposition analysis methodology

Opposition Analysis uses the existing team scouting, player scouting, shot, passing and tactical insight calculations. It describes imported historical events for one selected team. It makes no prediction about an upcoming fixture.

## Scope and coverage

The match catalog filters by competition, season and venue. Selected match IDs must be distinct and belong to the opponent and scope. At most 100 matches can be analyzed. Available matches refer to the filtered catalog. Selected matches are the analysis denominator. Mixed competition or season scopes are flagged. A single match cannot establish a recurring pattern.

## Measures

- Goals use the source score. Shots and shots on target follow the existing shot classification and exclude shootouts.
- xG sums supplied StatsBomb shot values. Non-penalty xG excludes penalties. A missing required value makes the total unavailable.
- Shot conversion is ordinary shot goals divided by eligible shots, multiplied by 100. Unclassified outcomes or a zero denominator make the rate unavailable.
- Per-match values divide the complete total by the number of selected matches. Home and away summaries apply the same calculation within each venue.
- Passing completion is completed divided by completed plus incomplete passes, multiplied by 100. Unclassified outcomes are excluded from that denominator.
- Key passes, through balls, crosses and progressive passes use the existing pass rules. Strict progressive totals require complete classification. The identified progression chart is a partial subset when classifications are unknown.
- Shot zones use the 120 × 80 attacking grid. Passing channels use the lateral thirds of the start and end coordinates. Progressive zones use longitudinal start thirds. Missing coordinates are excluded from mapped bins and coverage is shown.
- Defensive distributions count recorded tackles, interceptions, recoveries, clearances, blocks, fouls and cards. Event counts depend on opportunities and cannot measure pressing intensity or defensive shape.

## Findings and contributors

Cross-match findings reuse the team scouting rules. Recurrence requires at least two eligible matches and the configured share of matches meeting the rule. The default share is 60%. The xG range finding describes variation. See [cross-match scouting](cross-match-scouting.md) for thresholds and coverage rules.

Contributors use existing player metrics over confirmed appearances. A player is included for at least one goal contribution, five key passes, or five combined tackles and interceptions. Required totals must be available. Players are listed alphabetically. This selection does not rate players. See [player scouting](player-scouting.md) for participation and metric definitions.

## Optional explanations

The workspace offers Day 26 explanations for selected source-match findings. The existing provider receives the validated evidence packet and selects only permitted references and interpretations. Numeric evidence is rendered from the packet. Confidence and limitations remain visible. Missing configuration or provider failure leaves deterministic results available. Live provider verification requires configured credentials.

## Limitations

StatsBomb events do not provide continuous optical tracking. Recorded locations do not establish off-ball movement, formations or coaching intent. Samples can span different opponents and seasons. The preparation brief records historical observations and cannot guarantee future outcomes.
