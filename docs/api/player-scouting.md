# Player Scouting API

All routes use the /api/v1 prefix and read existing imported data.

| Route | Response |
| --- | --- |
| GET /player-scouting | Paginated player directory |
| GET /player-scouting/{player_id} | Scoped summary, match rows, coverage and findings |
| GET /player-scouting/{player_id}/matches | Paginated match history |
| GET /player-scouting/{player_id}/evidence | Findings, participation and source match rows |

Directory filters include q, team_id, competition_id, season_id, position, min_appearances and min_estimated_minutes. The minutes filter requires a complete event-clock estimate. Sort accepts name, appearances, playing_seconds, goals, assists, shots, xg, goal_contribution, passes_attempted or tackles. Order accepts asc or desc. Missing sort values appear last. Metric sorting ranks only players with reconciled source records and confirmed appearances. Other players follow unranked. Ties use player ID.

Directory and history accept limit (1–200) and offset (zero or greater). Pages contain items, total, limit and offset. Player routes accept team_id, competition_id, season_id and repeated match_id values. Match IDs must be distinct and belong to the player in scope. The analytical scope limit defaults to 200 matches and is configurable up to 500. Narrow the scope for larger archives.

Unknown players return 404. Invalid filters, IDs, sorting or selections return 422. Source revisions and fingerprints may be null. Metrics and rates may be null when coverage or denominators are insufficient. See [methodology](../methodology/player-scouting.md) for definitions and evidence rules.
