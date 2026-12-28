# Data quality API

All routes are under `/api/v1/data-quality`. Responses use the standard error envelope. Invalid parameters return 422, missing entities or runs return 404, and unavailable databases return the existing database error response.

| Method | Route | Purpose |
| --- | --- | --- |
| GET | /overview | Imported counts, field coverage, revisions and latest run summary |
| POST | /validate | Run read-only checks and persist a separate report |
| GET | /issues | Filter and page issue groups from a run |
| GET | /validation-runs | Page run summaries and comparable prior-run changes |
| GET | /reliability | Module coverage and availability from a run |
| GET | /provenance/{entity_type}/{entity_id} | Inspect source identifiers and recorded match lineage |
| GET | /report | Retrieve or export a stored report |

POST accepts an optional positive `match_id` query parameter. Omitting it selects all imported matches. The report includes a UUID run ID, UTC generation time, rules version and catalog, match IDs, issues, per-match audits and limitations. Validation writes only the separate quality store.

Issues accept `run_id`, `severity` (critical, warning, informational), `q`, `sort` (severity, rule, count), `order` (asc, desc), `limit` and `offset`. History accepts limit and offset. Pagination limits range from 1 to 200. Without a run ID, routes use the latest stored run. No run produces empty issue and reliability results. Report accepts `run_id` and `format=json|csv`. CSV includes rule definitions and limitations on every row.

Provenance supports competition, season, match, team, player, event and ingestion_run. Event and ingestion IDs are UUIDs. Other IDs are positive integers. Team and player results follow actual match membership, and competition and season results follow match records. Results can be paged using limit and offset. Source metadata is null when no ingestion run exists. Links open existing workspaces.

The default report file is `data/quality-runs.sqlite3`. Set `TACTIQ_QUALITY_DATABASE` to a different local file when needed. The store must differ from the source database. GET requests do not create the store. Source database paths and credentials are never included in responses. See [methodology](../methodology/data-quality.md).
