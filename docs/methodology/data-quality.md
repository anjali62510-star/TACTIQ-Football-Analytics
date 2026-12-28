# Data quality and analytics reliability

TACTIQ validates the local canonical database on demand. Source records, metrics and ingestion history are never repaired or rewritten. Reports are stored separately in a local SQLite file. A validation run reads the selected match or all imported matches. SQLite integrity and foreign-key checks cover the entire source database even for a single-match run.

## Coverage and provenance

Dataset counts are counts of imported rows. Field coverage is present values divided by all rows in the corresponding table. Event team, player and location coverage use events as the denominator. Shot xG coverage uses shot records, including shootouts. An empty denominator is unavailable. Optional fields can be absent for legitimate reasons, particularly player IDs on administrative events. A present value does not prove that it is correct.

Source revision and latest ingestion time come from recorded ingestion runs. The existing ingestion table does not record failed attempts, so failure counts are unavailable. A match with a run has declared provenance, which does not establish complete upstream event coverage. Source IDs and recorded fingerprints remain unchanged.

## Rules and severity

Critical means a structural integrity failure or disagreement in equivalent calculations. Warning means a source value needs review or a calculation could not be audited. Informational means a coverage limitation worth inspecting. Counts in the overview are issue groups, grouped by rule, entity and match. Each group also records the affected count and up to 20 sorted source identifiers. IDs are derived from rule version, rule, match and entity. Detection time belongs to the run.

| Rule | Severity | Check |
| --- | --- | --- |
| database_integrity | Critical | SQLite integrity_check does not return ok. |
| foreign_key | Critical | SQLite foreign_key_check reports an orphan. |
| snapshot_invalid | Critical | A stored match cannot be assembled. |
| duplicate_event | Critical | An event ID repeats within a match. The database primary key normally prevents this. |
| event_team | Critical | An attributed team is outside the match. |
| event_player | Critical | An attributed player is absent from the acting team's lineup. |
| missing_event_team | Critical | A pass or shot lacks an acting team. |
| missing_event_player | Informational | A pass or shot lacks player attribution. |
| event_location | Warning | A supplied location has invalid or out-of-range coordinates. |
| end_location | Warning | A supplied pass or shot end location is invalid. |
| timestamp | Warning | Period is invalid, clock format is invalid, or period clock differs from elapsed milliseconds. |
| subtype_reference | Critical | A pass, shot or substitution subtype is missing or disagrees with its event type. |
| event_link | Critical | An event link references an absent event. |
| missing_xg | Informational | A shot has no supplied xG. |
| shot_outcome | Warning | A supplied shot cannot be classified by the shared shot rules. |
| invalid_xg | Critical | Supplied xG is nonfinite or outside zero to one. |
| pass_outcome | Informational | A pass outcome is unclassified by the shared pass rules. |
| metric_reconciliation | Critical | Existing equivalent metric calculations disagree. |
| analytics_unavailable | Warning | Source conditions prevent the reconciliation calculation. |

Coordinates use the source 120 by 80 pitch. The first two coordinates must be finite and within inclusive bounds. Missing locations are permitted. Clock comparisons use period-local timestamps and elapsed milliseconds. Period 5 is valid source data but excluded from play-period analytics. An absent pass outcome means complete under the existing StatsBomb pass convention; unrecognized named outcomes remain unknown.

## Reliability audit

The audit reuses the existing match verification, shot, pass, player and team rules. It executes deterministic tactical insight generation, competition match facts, team aggregation and player scouting summaries on the audited match inputs. Opposition preparation shares the team and player evidence used by scouting. Availability indicates the audited primitives and source inputs, and does not certify every output or establish predictive accuracy. A cross-match finding requires sufficient comparable matches.

Observations are team-match rows for team performance, team scouting and opposition, listed players for player performance, source shot or pass records for shot and passing analytics, generated findings for tactical insights, confirmed player appearances for player scouting, and matches for competition intelligence. Missing and unclassified counts apply to the relevant fields. Unavailable counts remain null. Source matches require declared provenance and events. The sample size is the number of matches selected for the run.

Reconciliation uses the existing verification module to compare team, player, shot, passing and network totals with equivalent scopes. Own goals are accounted for in team score comparisons. Missing xG remains unavailable. Shootouts, unknown outcomes and incomplete attribution follow the underlying metric definitions. There is no overall quality score.

## Runs and limitations

Runs retain the rule catalog, scope, timestamp, issue groups, coverage and limitations. Comparisons require the same rule version and match IDs. New, resolved and changed groups compare stable issue IDs and affected counts. Comparisons describe recorded reports and do not establish that source data was repaired.

StatsBomb Open Data is event data. It does not provide continuous optical tracking. Optional fields, event-specific 360 snapshots and provider xG coverage vary. The imported sample does not represent a complete tournament. Consult [data attribution](../../data/README.md) and the [metric definitions](metrics.md). No failed ingestion records or source freshness beyond recorded revisions are inferred.
