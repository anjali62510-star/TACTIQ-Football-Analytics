# StatsBomb Open Data exploration

## Scope and discovery

Inspected the official [StatsBomb Open Data repository](https://github.com/hudl/open-data) at revision 4b73468fc5b0f1950f9f66fada70ad3a4f9327cb. Findings below describe that revision and the selected matches, not all available seasons. No raw data is committed.

The data directory contains:

- competitions.json for competition and season pairs.
- matches/{competition_id}/{season_id}.json for match catalogs.
- events/{match_id}.json for ordered event records.
- lineups/{match_id}.json for team and player lineup records.
- three-sixty/{match_id}.json for selected event-specific frames.

Start with the competition catalog, select a competition/season pair, enumerate its matches, then inspect match-specific files. Check the actual 360 file rather than inferring coverage from a competition-level timestamp. The inspected catalog contained 80 competition-season entries. FIFA World Cup competition 43 had 64 matches each in seasons 106 (2022) and 3 (2018).

## Recommended development sample

| Competition / season | Match ID | Match | Events | 360 records |
|---|---:|---|---:|---:|
| FIFA World Cup 43 / 106 | 3869685 | Argentina–France, 2022 final | 4,407 | 3,683 |
| FIFA World Cup 43 / 106 | 3869519 | Argentina–Croatia, 2022 semifinal | 3,806 | 3,127 |
| FIFA World Cup 43 / 3 | 8658 | France–Croatia, 2018 final | 2,978 | unavailable |

Use 3869685 for the primary end-to-end example, 3869519 for a same-season comparison and 8658 for testing the absence of 360 data. These are development examples and do not constitute a representative statistical sample.

## Event observations

All three files contained id, index, period, timestamp, minute, second, type, possession, possession_team, play_pattern and team on every record. The source uses nested objects with id and name for fields such as type and team. Map source id to event_id, index to event_index, possession to possession_id and type to event_type_id/name in the [event contract](../specs/event-contract.md).

In match 3869685, player was absent on 29 events and location on 55. Related events and duration also vary. Half Start records demonstrate that player and location cannot be required universally. Boolean flags such as under_pressure and counterpress appear only on some records. Preserve field presence where it matters.

The final contained 1,263 passes. All had length, angle, height and end_location, but only 1,114 had recipient and 269 had outcome. A missing pass outcome can indicate completion under the source convention. Do not infer a recipient from that fact. Pass-specific flags include cross, switch and through_ball when present.

The same match contained 38 shots, all with statsbomb_xg, end_location, technique, body_part, type and outcome. Only 19 had key_pass_id and 28 had shot freeze_frame. Preserve optional links and do not treat missing xG as zero. Shot end locations may contain a third component. Nested shot freeze frames and separate 360 files have different structures.

## Lineups and 360

Each lineup file contains team_id, team_name and lineup. Player entries include player_id, player_name, player_nickname, jersey_number, country, cards and positions in the inspected files. Position entries can contain position_id, position, from, to, from_period, to_period and start/end reasons. Arrays can be empty. Position intervals and substitutions require careful interpretation before deriving minutes played.

The 2022 final had 24 France and 26 Argentina lineup entries; the semifinal had 23 Argentina and 26 Croatia entries. The 2018 final had 23 France and 22 Croatia entries.

Separate 360 records contained event_uuid, visible_area and freeze_frame. Inspected player frame entries included teammate, actor, keeper and location. The 2018 final's three-sixty file returned 404. Treat coverage as optional and join frames by event UUID. Visible areas and snapshots do not provide continuous player tracking.

## Coordinates and contract implications

Source event locations use a 120 by 80 pitch coordinate convention. Preserve source coordinates and optional extra shot components. Document display orientation and verify direction before combining teams or periods. Do not interpret event density as a player's continuous movement.

The logical contract should retain nested source attributes, related_events and play_pattern where available. Lineup positions are time intervals rather than a single fixed position. Keep source timestamp, period and event index together. Match and competition IDs come from the file context rather than every event record.

Validate required identifiers, allow missing player and location, and preserve absent flags without inventing values. Keep raw source revision and checksums for repeatability. Treat xG as a supplied model estimate. Do not assume all matches share the observed field coverage.

## Attribution and terms

The [repository README](https://github.com/hudl/open-data) requests attribution to StatsBomb and use of its logo when publishing, sharing or distributing analyses. Consult the [license](https://github.com/hudl/open-data/blob/master/LICENSE.pdf), [official documentation](https://github.com/hudl/open-data/tree/master/doc) and linked media pack before distribution. Public availability does not establish commercial rights. Review applicable terms for the intended deployment and obtain permission where required.

## Reproducibility

The observations were made by reading the selected JSON files from the pinned revision in memory. Counts refer to records, not unique players or continuous time samples. No full dataset was downloaded. Future ingestion should record the source revision, paths and checksums.
