# Player match metrics

Version: player-match-1

The calculator reads canonical v2 exports and returns one record per lineup player, preserving source team and player IDs. It also reports team-level unattributed metric events separately. It produces measured counts and source xG sums, without ratings or causal claims.

## Coverage and scope

Call `calculate_player_metrics(snapshot, events_complete=True)` only for a complete match export. Include periods 1–4, including extra time. Exclude period 5 shootouts. The caller must mark partial exports incomplete. Incomplete event coverage makes event metrics unavailable. Missing pass or shot records and missing acting teams make the corresponding metric groups unavailable. Missing player IDs remain unattributed. A player assigned to the wrong team is rejected.

A complete export with no eligible events gives zero counts and xG. Percentages with zero denominators are unavailable. Null means unavailable and must never be displayed as zero. Source events describe actions, and cannot establish continuous movement or physical workload.

## Playing time

Starting status comes from the team’s Starting XI tactics lineup. Substitution on/off comes from the canonical substitution record and its parent event. Missing starting lineups or incomplete substitution references make status unavailable where applicable. An unused lineup player receives zero seconds only when no substitution, position interval or other evidence of play exists. A player with conflicting or missing evidence receives an unavailable duration.

The clock sums observed Half Start to Half End intervals for periods 1–2 or 1–4, including stoppage time. Period-local event timestamps locate substitutions and dismissals on that clock. A starter begins at zero. A substitute begins at the substitution event. End time is the earliest recorded substitution off, red card or end of play. Missing or inconsistent boundaries and substitution times make duration unavailable. Position intervals can include tactical shifts and rounded clock strings, so they are not summed as playing time. Breaks and shootouts are excluded. These are event-clock estimates, not tracking measurements.

The player record also exposes confirmed, listed and unknown participation. A partial starting XI cannot establish a non-start. Explicit substitutions off can confirm participation even when the start is unknown. See [comparison reliability](comparison-reliability.md).

## Attacking and passing

| Metric | Definition |
| --- | --- |
| Goals | Shot events with Goal outcome. Own Goal For/Against are excluded from player goals. |
| Assists | Pass events with explicit `goal_assist: true`. No assist is inferred from proximity or possession. |
| Shots | Shot events excluding own-goal records. In-play penalties count. |
| Shots on target | Goal, Saved and Saved to Post outcomes. Off T, Post, Wayward and Saved Off Target are off target. Blocked remains a separate category. Other outcomes are unclassified. |
| Shot accuracy | 100 × on-target shots / all eligible shots. Unavailable if any outcome is unclassified or there are no shots. |
| xG | Sum of supplied StatsBomb shot xG. Missing xG on any eligible shot makes the sum unavailable. |
| Non-penalty xG | Sum of xG excluding shots with type Penalty. Missing type or xG on a potentially non-penalty shot makes the sum unavailable. |
| Pass attempts | All Pass events. A null outcome on a valid pass denotes completion. |
| Incomplete passes | Incomplete, Out, Pass Offside and Injury Clearance outcomes. Other explicit outcomes remain unclassified. |
| Pass completion | 100 × completed / (completed + incomplete). Unclassified passes are excluded from the denominator. |
| Key passes | Passes with `shot_assist: true` or a canonical key_pass/assisted_shot link. Count each pass once. |

Classifications follow [team match methodology](team-match.md). Percentages use each player’s own events. Assists are source flags and can differ from other providers’ definitions.

## Defense and discipline

Tackles count Duel events with type Tackle, regardless of outcome. Interceptions, recoveries, clearances and blocks count Interception, Ball Recovery, Clearance and Block events respectively. These are recorded event counts, not estimates of successful defensive actions. Fouls committed count Foul Committed events. Yellow Card and Red Card/Second Yellow labels on Foul Committed or Bad Behaviour events count as yellow and red cards respectively. A second yellow counts as a dismissal in this convention.

## Coordinates and limitations

Source coordinates are retained by canonical normalization. The separate [passing analytics](passing-analytics.md) module defines project-specific progressive passes and reports incomplete classification. Event locations and event-specific 360 snapshots cannot establish continuous tracking or off-ball movement. Missing source attribution may prevent player totals alone from matching team totals. Add unattributed counts when reconciling. Team scores can include own goals, which must be added separately when comparing player goals with team scores.

## Run

From the repository root, with a local canonical export available

```powershell
.\.venv\Scripts\python.exe -m backend.tactiq_analytics.players --match 3869685
.\.venv\Scripts\python.exe -m backend.tactiq_analytics.players --match 3869685 --player 5503
.\.venv\Scripts\python.exe -m backend.tactiq_analytics.players --match 3869685 --json
.\.venv\Scripts\python.exe -m backend.tactiq_analytics.players --match 3869685 --incomplete
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_player_metrics.py -v
```

Use `--storage` to select another data root. Real-match reconciliation tests use local snapshots for 3869685, 3869519 and 8658 and skip if those files are absent. No database is required.
