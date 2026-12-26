# Team match metrics

Version: team-match-1

The deterministic analytics package consumes canonical v2 match records. It computes both teams independently and returns quality warnings with the metric version. No model-generated interpretation enters the calculation.

## Scope

Include periods 1–4, including extra time. Exclude period 5 penalty shootouts. Match scores describe play before the shootout. The 2022 final therefore returns a draw for both teams.

Call calculate_team_metrics with events_complete=True only for a complete match export. Set it to False for partial data. Empty events or missing specialized records make the affected metrics unavailable.

## Results

Goals scored and conceded use the recorded home and away scores when both are valid. Goal difference is scored minus conceded. Outcome is win, draw or loss from that difference.

For validation, count Shot events with Goal outcome and Own Goal For events. Own Goal Against is the opposing record and does not add another goal. Own goals do not count as ordinary shots. Report disagreements with the recorded score. If scores are missing, derive goals only when shot outcomes and own-goal records support reconciliation.

## Shooting

Eligible shots are Shot events in periods 1–4, excluding own-goal records. Include in-play penalties in shot totals and xG.

- On target includes Goal, Saved and Saved to Post.
- Off target includes Off T, Post, Wayward and Saved Off Target.
- Blocked contains Blocked. These shots remain in the accuracy denominator.
- Other outcomes remain unclassified. Accuracy is unavailable when any outcome is unclassified.
- Shot accuracy is 100 × on-target shots / eligible shots. A zero denominator gives null.
- xG is the sum of supplied shot xG. If any eligible shot lacks xG, the total is null. shots_with_xg reports coverage.
- Non-penalty xG excludes shots whose type is Penalty. Missing type or xG on a potentially eligible shot makes the total null. Missing xG on a known penalty does not affect non-penalty xG.

A complete collection with no eligible shots has zero shots and zero xG. Missing collections do not imply zero.

## Passing

Passes attempted counts all Pass events in periods 1–4. A null outcome means a completed pass under the StatsBomb convention for valid pass events. Recipient presence is not required.

Incomplete, Out, Pass Offside and Injury Clearance count as incomplete. Other explicit outcomes, including Unknown, remain unclassified.

Classified passes equal completed plus incomplete. Completion percentage is 100 × completed / classified passes. Unclassified passes remain in attempts and are excluded from the percentage denominator. A zero classified denominator gives null.

## Quality checks

The calculator rejects duplicate IDs, mismatched match references, invalid team IDs and invalid xG values. Shot categories reconcile to total shots. Completed, incomplete and unclassified passes reconcile to attempts. Score discrepancies and unmatched own-goal records produce warnings.

The caller must identify incomplete source coverage. Event data cannot establish continuous tracking, possession time or player movement. These metrics do not estimate per-90 rates or support league-wide conclusions.

## Run

From the repository root, generate canonical exports if needed, then calculate one match.

```powershell
.\.venv\Scripts\python.exe -m backend.tactiq_ingest.canonical
.\.venv\Scripts\python.exe -m backend.tactiq_analytics --match 3869685
.\.venv\Scripts\python.exe -m backend.tactiq_analytics --match 3869685 --incomplete
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The integration test uses the three local canonical exports when present. It skips when those files are absent. No database connection is required.
