# Normalized event contract

This is a proposed logical contract for future implementation. StatsBomb source definitions remain authoritative. See the [StatsBomb Open Data documentation](https://github.com/hudl/open-data/tree/master/doc).

## Identity and time

| Field | Meaning |
|---|---|
| competition_id, season_id, match_id | Original source identifiers from competition and match metadata. |
| event_id | Original StatsBomb event UUID, retained unchanged. |
| event_index | Source event ordering within a match. |
| possession_id | Source possession number, scoped to the match, nullable if absent. |
| possession_team_id | Source possession team ID when supplied. |
| team_id, player_id | Source IDs for the acting team and player. Player can be absent. |
| event_type_id, event_type_name | Source event type identifiers and labels. |
| period | Source period number, including extra time and shootout periods where present. |
| timestamp | Original period-relative timestamp. |
| elapsed_ms | Derived milliseconds within the period, with parsing rules versioned. |
| location | Optional source pitch coordinate pair. |

Use match ID and event ID for record identity. Preserve event index to resolve equal timestamps. Do not treat period-relative time as uninterrupted match time.

## Event-specific attributes

Pass records may include recipient ID, end location, length, angle, height, body part, type and outcome. StatsBomb may omit the pass outcome for a completed pass. Interpret that convention only for valid pass records and preserve the original field presence.

Shot records may include end location, outcome, body part, type, technique and supplied expected goals. Keep xG nullable when absent. Shot xG is a source model estimate.

Retain relevant event-specific nested attributes in a source attributes object, including outcome IDs and labels where supplied. Keep fields that do not apply to an event type absent or null in normalized records. Preserve raw source data separately for reconstruction.

## Spatial convention

Retain source coordinates on the StatsBomb 120 by 80 pitch scale. Validate coordinate bounds and preserve additional source components such as shot height separately where present. Any display transformation must specify its target coordinate system, orientation and version. Confirm attacking direction conventions before combining events across teams or periods.

A recorded location describes an event. Selected 360 frames provide event-specific visible-player context. Neither supplies continuous optical tracking or reliable running speeds.

## Provenance

Record source repository, revision, match file path, source checksum, ingestion run ID and normalization version. Preserve original IDs and source attributes to support traceability. Store metrics separately with calculation version, filters and source references.

## Handling and validation

Missing values are null or absent according to the contract. Zero is a valid value and must not substitute for missing data. Validate required IDs and event shape before accepting records. Report invalid records with source references and reasons. Optional fields may be absent without rejecting otherwise valid events. Reject duplicate event IDs within a match unless the input is an identical reimport.

Import a match atomically. Repeating the same source checksum and normalization version must not duplicate records. A changed source or normalization version requires an explicit replacement workflow and invalidation of dependent metrics.

See [canonical model](canonical-model.md) for the v2 projection of Day 4 snapshots.
