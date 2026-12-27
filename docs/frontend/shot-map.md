# Interactive shot map

The Match Center displays eligible StatsBomb shots from `GET /api/v1/matches/{id}/shots`. The map uses source event locations and the backend's shared shot classification and metrics.

## Interaction

Select a team and an outcome independently. The optional `side` and `category` query parameters return a filtered `selection` summary alongside the complete map and analytics. The interface shows the same selection on the pitch and in the statistic cards. Team comparisons use the filtered summary.

Hover, focus or select a marker to inspect the player, team, period clock minute, outcome, xG, shot type and body part. Enter and Space select a focused marker. The shot selector also exposes overlapping shots and shots without valid coordinates.

## Coordinates and metrics

The pitch uses the StatsBomb 120 × 80 coordinate grid, with the origin at the top left. Both teams attack toward x=120. Coordinates are not mirrored by home/away status. Missing or invalid locations are omitted from the pitch and counted in a notice. No location is inferred.

Marker size increases with supplied xG. Hollow markers indicate missing xG. Total and average xG remain unavailable if any selected shot lacks xG. Zero remains a valid value. The displayed minute is the one-based minute within the period, derived from the source timestamp.

Goals, saved, blocked and off-target shots follow the [shot methodology](../methodology/shot-analytics.md). Shootouts and own goals are excluded. Unclassified outcomes remain visible when present. These are event locations and do not represent continuous tracking.

## Verification

Run `pnpm test`, `pnpm typecheck`, `pnpm build` and `pnpm test:e2e` from `frontend`. Browser checks require the local SQLite archive and configured browser. Run backend tests as described in [Match workspace](match-workspace.md).
