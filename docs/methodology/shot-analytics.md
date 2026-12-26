# Shot analytics

Version: shot-analytics-1

Map version: shot-map-1

The calculator uses canonical v2 event and shot records. It shares shot classification with [team](team-match.md) and [player](player-match.md) metrics. Call with `events_complete=True` only for a complete match export.

## Scope and classification

Include Shot events in periods 1–4, including extra time. Exclude period 5 shootouts. Own Goal For/Against events are not player shots or goals. Own-goal shot records, if present, are also excluded. Match scores can include own goals.

| Source outcome | Category |
| --- | --- |
| Goal | Goal, on target |
| Saved, Saved to Post | Saved, on target |
| Off T, Post, Wayward, Saved Off Target | Off target |
| Blocked | Blocked |
| Other or missing | Unclassified |

An eligible shot belongs to exactly one category. Penalty means source shot type Penalty. Other known types are non-penalty. Missing type is unknown. The type breakdown reports these three groups separately. In-play penalties count in the total.

## Measures

- Shots and goals count eligible shots and Goal outcomes respectively.
- Shot accuracy is 100 × on-target shots / all eligible shots.
- Conversion is 100 × goals / all eligible shots. Blocked shots remain in both denominators.
- Both percentages are unavailable with a zero denominator or any unclassified outcome.
- xG sums the supplied StatsBomb shot estimates. Missing xG on any eligible shot makes the total unavailable.
- Non-penalty xG sums non-penalty shot xG. Missing type or missing xG on a known non-penalty shot makes this sum unavailable. Missing xG on a known penalty does not affect it.
- Goals minus xG is goals less total xG. It is unavailable with missing xG or unclassified outcomes.
- Average xG per shot is total xG / eligible shots. It is unavailable with missing xG or zero shots.

A complete collection with no eligible shots has zero counts and zero xG. Null represents unavailable values. Incomplete event coverage, missing shot records or missing shot team IDs make shot metrics unavailable. The map returns no records in that case. Missing player IDs remain in an unattributed player group. Mismatched player/team references are rejected.

Match, team and period summaries use the same records. Player summaries include shooters only. A side filter limits all summaries to that team. The match summary then describes the selected side.

## Shot-map records

Each record includes match, event, team and player IDs, home/away side, period, timestamp, source outcome, category, shot type, penalty status, xG, source location, display location and source end location. Player ID, xG and coordinates can be null. The display location contains only valid source x/y values. Invalid or missing locations remain null and are never inferred. Original location and end location are retained.

StatsBomb event coordinates use a 120 × 80 pitch grid. The origin is the top-left of the source pitch view. The x axis increases toward the attacking goal at 120 and the y axis increases down the view. Event coordinates are presented from the acting team's attacking perspective. Both sides can therefore be plotted toward the same goal without a home/away flip. These grid units are not measured metres. End locations can include a third height component, which is retained in source form.

See the [StatsBomb Open Data event specification](https://github.com/statsbomb/open-data/blob/master/doc/Open%20Data%20Events%20v4.0.0.pdf) and [open-data attribution guidance](https://github.com/statsbomb/open-data). Retain source attribution in downstream displays.

## Limitations

xG is a provider model estimate and depends on its inputs and version. Goals minus xG is descriptive and is not proof of finishing skill. Small samples are noisy. Event locations cannot establish continuous player movement. Event-specific 360 snapshots have limited visibility and coverage. This module does not use them to infer missing coordinates or create tracking data.

## Run

```powershell
.\.venv\Scripts\python.exe -m backend.tactiq_analytics.shots_cli --match 3869685
.\.venv\Scripts\python.exe -m backend.tactiq_analytics.shots_cli --match 3869685 --json
.\.venv\Scripts\python.exe -m backend.tactiq_analytics.shots_cli --match 3869685 --map --side home
.\.venv\Scripts\python.exe -m backend.tactiq_analytics.shots_cli --match 3869685 --incomplete
```

Use `--side home|away` to filter, and `--storage` to select a data root. Local real-match tests skip when the three canonical exports are absent.
