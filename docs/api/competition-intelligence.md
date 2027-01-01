# Competition Intelligence API

All endpoints use the /api/v1 prefix and read the imported database.

| Route | Purpose |
| --- | --- |
| GET /competition-intelligence | Paginated competition and season discovery |
| GET /competition-intelligence/{competition_id} | Sample overview, metrics, venue summaries and outcomes |
| GET /competition-intelligence/{competition_id}/leaderboards | Team or player metric ordering |
| GET /competition-intelligence/{competition_id}/trends | Match evidence and descriptive measures |
| GET /competition-intelligence/{competition_id}/matches | Paginated match directory |

Discovery accepts q, season_id, limit and offset. Other routes accept season_id. A season must belong to the requested competition. Pagination accepts limit 1–200 and offset zero or greater.

Leaderboards accept kind (team or player), sort, order (asc or desc), q, min_appearances, limit and offset. Sort fields depend on kind and are validated against the supported metric list. Rows without reconciled parsed sources or a value for the sort metric are marked `ranking_eligible: false` and follow ranked rows. Ties use source IDs. Overview and trend responses include source coverage. Upstream completeness remains unknown. The default sorts are goals_scored for teams and goals for players.

Unknown competitions return 404. Invalid filters and sort fields return 422. Page responses contain items, total, limit and offset. Discovery event and provenance counts indicate presence. Trends contain source identifiers and nullable values. No local database paths are returned.

See [methodology](../methodology/competition-intelligence.md) for denominators and coverage rules.
