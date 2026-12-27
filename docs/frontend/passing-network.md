# Interactive passing network

Match Center uses the existing `GET /api/v1/matches/{id}/passing-network` endpoint. It loads every edge page. Optional `team_id`, `player_id` and `min_volume` parameters select the view. The endpoint validates IDs against the match and limits the minimum to 1–1000.

## Reading the pitch

Nodes use each player's average valid origin of completed passes. Both teams use the StatsBomb attacking coordinate grid, with x increasing toward the right goal. Cyan identifies the home team and amber the away team. Arrows show the passer-to-recipient direction. Stroke width increases with completed-pass volume, up to a visual cap.

These locations describe recorded passing activity. They do not represent actual formation positions, off-ball movement or continuous tracking. Players without valid origins and links with missing or very close origins cannot be plotted. The interface reports omissions. The player selector remains available for inspecting lineup players without plotted nodes.

## Filters and statistics

Select a team, a minimum completed volume or a player. Selecting a node or a most-connected player filters to links involving that player. Reset restores all teams, players and a minimum of one.

At minimum one, the summary includes all eligible pass attempts in the selected scope, including unlinked attempts. A player filter includes attempts with that player as passer or recipient. Above one, the summary includes only attempts whose directed pair has a qualifying completed-pass edge. Unlinked attempts are excluded in that view. Player detail reports the selected player's outgoing attempts and completed receptions within the same scope.

Completion divides completed passes by classified attempts. Unclassified outcomes are shown separately. Progressive passes are unavailable when any selected attempt lacks the information required for classification. The most-connected list ranks players by completed pass volume across qualifying incoming and outgoing edges. Ranking includes links that cannot be drawn due to missing or close origins.

See [passing methodology](../methodology/passing-analytics.md) for classification, exclusions and source limitations. Periods 1–4 are included and shootouts are excluded.

## Verification

Run `pnpm test`, `pnpm typecheck`, `pnpm build` and `pnpm test:e2e` from `frontend`. Browser tests require the populated local SQLite archive and configured browser. Backend tests run with `.\.venv\Scripts\python.exe -m unittest discover -s tests -q` from the repository root.
