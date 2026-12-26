# API integration validation

## Scope and environment

Day 14 validates the existing FastAPI routes against canonical v2 snapshots for matches 3869519, 3869685 and 8658. Tests load each snapshot through the existing database loader into isolated in-memory SQLite with foreign keys enabled. No live PostgreSQL instance was tested. Docker, psql, pg_isready and postgres were unavailable on PATH during verification.

## Endpoint verification

| Endpoint under /api/v1 | Result |
| --- | --- |
| /health | 200, service status |
| /competitions | 200, paginated catalog |
| /competitions/{id}/seasons | 200, source season; unknown competition 404 |
| /matches | 200, filtered paginated catalog |
| /matches/{id} | 200, source match metadata |
| /matches/{id}/events | 200, source IDs and event fields |
| /matches/{id}/metrics | 200, existing team, player, shot and passing calculations |
| /matches/{id}/shots | 200, analytics and source-oriented shot map |
| /matches/{id}/passing-network | 200, directed edges, nodes and team totals |
| /matches/{id}/timeline | 200, recorded event references in source order |
| /methodology | 200, structured definitions |

Unknown matches return 404. Invalid query values return 422. Database-unavailable and unexpected-error paths are covered by isolated tests. Empty collections return a successful empty page.

## Real-match reconciliation

| Match ID | Events | Source shot records | Eligible shots |
| --- | ---: | ---: | ---: |
| 3869519 | 3,806 | 21 | 21 |
| 3869685 | 4,407 | 38 | 30 |
| 8658 | 2,978 | 23 | 23 |

Source shot records can include shootouts. Eligible shot analytics exclude period 5. Tests compare the complete analytics outputs, shot maps and network nodes and totals against the existing analytics functions. Network edge pages and excluded-pass totals are checked. Event pages, match metadata, combined filters and timeline source references are checked against the snapshots.

For example, the match detail response for `GET /api/v1/matches/3869685` is

```json
{"match_id":3869685,"competition_id":43,"season_id":106,"home_team_id":779,"away_team_id":771,"date":"2022-12-18","home_score":3,"away_score":3}
```

## Response and pagination

Pages contain `items`, `total`, `limit` and `offset`. Limits range from 1 to 200. Offset is nonnegative. Pages past the end have no items. Match filters combine competition, season, team and date. Event filters combine team, player, event type and period. Unknown filter IDs produce empty results.

Analytics responses include source metadata when available. `input_fingerprint` identifies the canonical payload stored by the loader. `snapshot_fingerprint` preserves the source snapshot fingerprint. Metric and map versions appear in their respective analytics objects. Preserve nulls and warnings in the UI. A null metric is unavailable and must not be rendered as zero.

## Frontend consumption

Start with the match catalog, then request detail and the required analytics endpoints for the selected match. Read the OpenAPI schema at `/openapi.json` and interactive documentation at `/docs`. Use the returned IDs for follow-up requests. Request event and network pages as needed. Display pass origins as recorded action locations, never as tracked player positions. Shot map coordinates use StatsBomb's 120 by 80 pitch convention. The frontend has not been implemented.

## Performance observations

A single local SQLite run with match 3869685 produced the following indicative measurements. These include HTTP test-client serialization and are not production benchmarks.

| Request | SQL statements | Time |
| --- | ---: | ---: |
| Matches, limit 1 | 2 | 14 ms |
| Events, limit 50 | 3 | 12 ms |
| Timeline, limit 20 | 2 | 13 ms |
| Metrics | 11 | 294 ms |
| Shots | 11 | 202 ms |
| Passing network, limit 50 | 11 | 226 ms |

Catalog and event pages use SQL limits. Timeline streams candidate events and retains only the requested page, while counting all qualifying entries. Analytics load one match per request and calculate results in memory. Network edges are paginated after calculation. Existing match, event type and period indexes support common queries. No caching was added.

## Limitations

Live PostgreSQL and production-load performance remain unverified. The API has no CORS configuration in this milestone. Browser integration across different origins remains unresolved. The integration tests require local canonical snapshots and skip when those files are absent. Event data does not provide continuous tracking.
