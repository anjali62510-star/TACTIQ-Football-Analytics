# Analytics validation

Day 12 verifies the deterministic Days 8–11 analytics against canonical v2 exports. It does not validate a live PostgreSQL deployment or provide API or frontend functionality.

## Reproduce

From the repository root with the three local exports available

```powershell
.\.venv\Scripts\python.exe -m backend.tactiq_analytics.quality_cli
.\.venv\Scripts\python.exe -m backend.tactiq_analytics.quality_cli --match 3869685 --json
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The verifier reads local snapshots without changing them. Use `--storage` for another data root. Repeat `--match` to select matches. Exit 0 means no failed or wholly unavailable check groups, 1 means failure or invalid input, and 2 means a check group is unavailable. Inspect warnings and unavailable counts even on exit 0. Real-snapshot tests skip if the local exports are absent.

## Strategy

The verifier calls the existing team, player, shot, passing, map and network calculators. It checks source event references and coordinates, team scores and goal differences, player aggregates and defensive counts, shot and pass group totals, period sums, and network edge weights and node involvement. Floating-point sums use a tolerance of 1e-9. The tests also cover invalid references, duplicate IDs, empty exports, missing fields, unknown outcomes, unexpected periods and repeatability.

Each check group reports pass when all comparisons it attempted were available and equal. Partial means some comparisons lacked inputs. Unavailable means no comparison could be evaluated. Fail means at least one comparison disagreed. A passing reconciliation does not make every source metric complete.

## Eligibility and reconciliation

- Include periods 1–4 and exclude period 5 shootouts. Source event counts below include all periods and event types.
- Team scores include own goals. Compare ordinary shot goals plus Own Goal For records to the score. Own Goal Against records are not added again.
- In-play penalties count in shots and xG. Non-penalty xG excludes penalties. Missing required xG or shot type makes the affected sum unavailable.
- Shot accuracy uses all eligible shots. Conversion uses goals divided by all eligible shots. Unclassified outcomes make these percentages unavailable.
- Pass completion uses completed plus incomplete passes as its denominator. Unknown outcomes remain in attempts and are excluded from the denominator.
- Player totals include the unattributed bucket when reconciling team totals. Defensive counts follow recorded event types and card labels. Assists use explicit source flags and need not equal all team goals.
- Network edges require a completed pass with distinct, known passer and recipient. Add excluded completed passes to edge weights to reconcile team completions. Node involvement sums to twice the edge weight.
- Playing time is an event-clock estimate bounded by observed period boundaries and substitutions or dismissals. Per-90 rates are not implemented.

## Missing values

Null means unavailable, while zero means a known empty count or sum. Unknown classifications remain visible. Zero denominators yield null. Missing coordinates are never inferred. A partial export must be declared incomplete. Invalid periods, duplicate IDs and contradictory player references are rejected.

Progressive passes use the [project-defined thresholds](../methodology/passing-analytics.md). Unknown outcomes or missing required coordinates make the total unavailable. The known count remains available separately.

## Real-match results

| Match | Source events | Team | Player | Shot | Passing | Network | Warnings |
| --- | ---: | --- | --- | --- | --- | --- | --- |
| Argentina vs Croatia, 3869519 | 3,806 | Pass | Pass | Pass | Pass | Pass | 1 unclassified pass |
| Argentina vs France, 3869685 | 4,407 | Pass | Pass | Pass | Pass | Pass | 10 unclassified passes |
| France vs Croatia, 8658 | 2,978 | Pass | Pass | Pass | Pass | Pass | 8 unclassified passes |

Progressive totals are unavailable for all three matches because the respective unknown pass outcomes cannot be classified. These are source limitations. The match with ID 8658 includes an own goal, so player shot goals differ from the score by one.

## Issues resolved

Unexpected periods previously fell outside the eligible set silently. Shared validation now rejects invalid periods and marks missing period or event-type fields incomplete. Team score reconciliation now applies the shared shot classification to exclude own-goal shot records. Regression tests cover both cases.

## Limitations

The checks verify consistency against the supplied canonical records. They cannot establish source accuracy or infer off-ball movement. Event locations and 360 snapshots do not provide continuous tracking. Live PostgreSQL verification remains pending. Earlier database checks used isolated SQLite tests and offline PostgreSQL SQL generation.
