# Canonical football records

The canonical v2 export projects Day 4 normalized snapshots into relational-shaped JSON. It provides logical relationships for future storage. The [database schema](../database/schema-and-migrations.md) implements these relationships.

## Entities

| Record | Identity and relationships |
|---|---|
| Competition | Source competition_id. |
| Season | competition_id and season_id. |
| Match | match_id, competition_id, season_id, home_team_id and away_team_id. |
| Team | Source team_id and name. |
| Player | Source player_id, name and optional nickname. |
| Lineup | match_id, team_id and player_id. Match-specific attributes include jersey and cards. |
| Position interval | match_id, player_id and ordinal. Stores position ID, source time strings, periods and reasons. |
| Event | match_id and event_id. Stores index, period, timestamp, elapsed milliseconds, team, optional player, type, possession and location. |
| Pass | match_id and event_id reference an event. Stores recipient, outcome, endpoint, length and angle. |
| Shot | match_id and event_id reference an event. Stores supplied xG, outcome and endpoint. |
| Event link | match_id, event_id, target_event_id and kind. Includes related events, assisted shots and key passes. |
| Substitution | match_id and event_id reference the event. Stores outgoing and replacement player IDs and outcome. |

Passes and shots contain specialized fields only. Their generic event stores timing, actor and location. Remaining source fields live in the relevant attributes object. Original source JSON remains in the raw cache. The Day 4 snapshot remains available unchanged.

## Missing data and time

Absent optional fields become null in explicit fields. Source-specific attributes retain field presence. Zero remains a valid value. Missing pass outcome does not imply a known recipient.

Event elapsed time is period-relative. Position interval strings follow source lineup conventions and may have open ends. Do not derive playing minutes from these strings without a documented policy.

## Relationships and provenance

The projection checks acting players, pass recipients and substitution replacements against the match lineup and team. It rejects mismatches. Unresolved event links remain visible as warnings. A player's team membership belongs to the match lineup.

Exports retain source URLs, revision, checksums, retrieval times, normalization version and input fingerprint. The canonical version identifies the projection contract. Change the version when its output meaning changes.

## Spatial limitations

Locations retain source coordinates on the 120 by 80 pitch scale. Shot endpoints may include a third component. Shot freeze frames can remain in shot attributes. Separate StatsBomb 360 files are not ingested. Both describe event-specific context and cannot establish continuous tracking.

## Export

Run from the repository root in PowerShell.

```powershell
python -m backend.tactiq_ingest.canonical
python -m backend.tactiq_ingest.canonical --match 3869685 --storage data
python -m unittest discover -s tests -v
```

The command reuses or creates Day 4 snapshots and writes `<storage>/processed/<match_id>/canonical-v2.json`. Repeated exports with the same fingerprint skip existing output. Use a fresh storage directory for changed inputs. Generated data stays outside Git.

See [database loading](../database/loading.md) for the import workflow.
