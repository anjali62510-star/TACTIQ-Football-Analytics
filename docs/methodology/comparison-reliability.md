# Comparison reliability

## Participation and exposure

Each lineup entry is classified as confirmed, listed or unknown. A recorded Starting XI membership, substitution on or substitution off confirms participation. A full eleven-player starting list and complete recorded substitution references are required to classify a player as listed only. A partial XI cannot establish that an unlisted player did not start. Contradictory repeated substitutions or a starter also substituted on leave participation unknown. Recorded disciplinary events alone do not prove that a player was on the pitch. Other activity without corroborating participation prevents a listed-only classification.

The calculator uses recorded Half Start and Half End boundaries, including stoppage time and extra time, and the earliest substitution off, dismissal or end of play. Breaks and shootouts are excluded. Missing boundaries, ambiguous substitutions or insufficient participation make the estimate unavailable. These seconds are event-clock estimates, not tracking or physical workload.

Exposure describes the selected listed window, confirmed appearances, unknown appearances, timed appearances and estimated seconds. Totals use confirmed appearances. Unknown participation makes aggregate player metrics unavailable. Per-90 values divide the metric total by complete estimated seconds and multiply by 5,400. They are unavailable for missing metrics, unknown appearances, incomplete time or a nonpositive or nonfinite denominator. Percentage metrics are not rescaled. No minimum-minute scientific threshold is applied.

## Comparison context

The scouting directory defaults to at least one confirmed appearance. Set the minimum to zero explicitly to include listed-only players. This is a participation filter, not a statistical reliability threshold.

The optional latest-match limit selects listed matches independently for each entity after date and competition filters. It may contain unused substitutes. Context counts for players include confirmed appearances only. Team context counts selected matches. Opponent counts and home/away counts refer to those context matches. Source provenance presence does not verify complete event coverage.

The comparison endpoint adds sample_context, exposure and quality fields. Player scouting reports add exposure and sample_context. Team scouting reports add sample_context. Existing metric definitions and response fields remain available. Quality is descriptive, context_differences or incomplete and is separate from AI evidence confidence.

Warnings use the following rules.

- Empty samples, unknown appearances, missing dates, opponents, venues, provenance or estimated time mark context incomplete.
- Different known context-match counts or complete date sequences flag unequal matches or date windows.
- Different opponent IDs or relative opponent frequencies flag opponent coverage when identities are complete.
- Different home shares flag venue mix when venue information is complete.
- Different complete estimated playing times flag exposure differences.

Missing information is reported separately from a known mismatch. Matching context does not establish scientific reliability. Opponents are identified, not rated. No opponent-strength adjustment, causal venue effect or statistical significance is calculated.

## Pilot limits

The isolated 12-match WSL pilot has two appearances per team, one at home and one away. Individual players have varying exposure. Two matches cannot establish persistent style, home advantage or player quality. The pilot is a selection, not a complete season. Opponent overlap is descriptive and does not control for match state or opponent strength.
