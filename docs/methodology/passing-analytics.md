# Passing analytics

Version: passing-1

Network version: passing-network-1

The analytics consume canonical v2 pass records and their parent events. The caller must set `events_complete=True` only for a complete export. Periods 1–4 include extra time and exclude shootouts. Team and period filters apply before aggregation.

## Classification

All Pass events count as attempts, including set pieces. A null outcome on a valid pass denotes completion. Incomplete, Out, Pass Offside and Injury Clearance count as incomplete. Other explicit outcomes remain unknown. Completion percentage is 100 × completed / (completed + incomplete). Unknown outcomes are excluded from that denominator. A zero denominator returns null.

Key passes use the shot-assist flag or canonical key-pass/assisted-shot links, counted once per pass. Crosses use the source cross flag. Through balls use the source through-ball flag or Through Ball technique. These tags describe source classifications and can overlap. An absent tag does not count as tagged.

## Progressive passes

StatsBomb event coordinates use a 120 × 80 grid with the acting team attacking toward x=120. Home and away events already use this perspective. The source pass angle points toward the attacking goal at zero. The local snapshots’ angle and x-displacement signs agree. See the [StatsBomb event specification](https://github.com/statsbomb/open-data/blob/master/doc/Open%20Data%20Events%20v4.0.0.pdf).

A completed pass is progressive when its forward x displacement meets the following thresholds in grid units.

| Start and end | Minimum forward displacement |
| --- | --- |
| Own half to own half (x < 60) | 30 |
| Own half to opposition half (end x ≥ 60) | 15 |
| Opposition half start (x ≥ 60) | 10 |

Use end x minus start x. Lateral distance does not count. These thresholds are TACTIQ definitions and do not represent a provider metric. Incomplete passes are not progressive. Unknown outcomes or missing coordinates on completed passes yield null. The total is null if any pass is unevaluable. `progressive_identified` counts known progressive passes, and the evaluable and unknown counts show coverage.

For explicitly right-to-left input, the spatial helper rotates both coordinates to [120 − x, 80 − y]. Unknown direction yields unavailable coordinates and progressive status for completed passes. Canonical StatsBomb records use left-to-right directly.

## Network

Each directed edge groups completed passes by team, passer and recipient. Missing passers, missing recipients and self-passes are excluded from edges and counted separately. Edge share divides by all team completed passes, including excluded passes.

Nodes cover lineup players. Completed passes sent include passes with a known passer even when the recipient is missing or self-referential. Network sent and received count only valid edges. Network involvement is network sent plus received. The average pass origin uses valid origins of completed passes by that player and reports its sample count. This is an event-location summary and does not represent a player’s actual position.

## Pass map and missing data

Records preserve match, event, team, player and recipient IDs, side, period, timestamp, outcome, pass type, technique, tags and progressive status. Source start and end locations are retained. Validated start and end coordinates use the same source grid. Missing or invalid coordinates remain null. No location or recipient is inferred.

Missing pass records, missing team references or incomplete event coverage make pass summaries unavailable and maps empty. Invalid player or recipient references are rejected. Missing player IDs remain unattributed in summaries. Network data describes observed passing relationships and cannot establish off-ball movement, tactical intent or continuous tracking.

## Run

```powershell
.\.venv\Scripts\python.exe -m backend.tactiq_analytics.passing_cli --match 3869685
.\.venv\Scripts\python.exe -m backend.tactiq_analytics.passing_cli --match 3869685 --json
.\.venv\Scripts\python.exe -m backend.tactiq_analytics.passing_cli --match 3869685 --network --side home --period 2
.\.venv\Scripts\python.exe -m backend.tactiq_analytics.passing_cli --match 3869685 --map --side away
```

Use `--storage` for another data root and `--incomplete` for partial exports. Real-match tests skip when the three local canonical exports are absent. Source attribution remains required for downstream displays.
