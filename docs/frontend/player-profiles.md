# Player performance profiles

The Player Profiles directory searches stored player names and filters by team, competition and season through `GET /api/v1/players`. Filters apply to the same lineup/match record. Results are ordered by name and source ID, with limit/offset pagination. Teams and positions reflect recorded lineups and position intervals in the selected scope. One source player ID identifies a player across matches.

Open `#player/{player_id}` directly or from Shot Map details, Passing Network player details and Timeline event details. The profile uses `/api/v1/players/{id}`, `/metrics` and `/matches`. Metrics and history accept optional team, competition and season IDs. The interface currently shows the complete local archive for each profile. Match history links open Match Center.

## Calculation and coverage

The service reconstructs canonical match inputs from stored records and calls the existing player-match and passing calculators. See [player match methodology](../methodology/player-match.md) and [passing methodology](../methodology/passing-analytics.md). Aggregates sum match counts and source xG, and recompute completion from classified passes. Progressive counts use the existing passing definition and remain unavailable when classification is incomplete. No player ratings or per-90 estimates are produced.

A listed match includes unused substitutes. An appearance is a start or a recorded substitution on. Playing time is an event-clock estimate using recorded period boundaries, substitutions and dismissals, including added time and excluding breaks and shootouts. Missing or inconsistent evidence makes time unavailable. Aggregate fields remain unavailable if any contributing match is unavailable. Zero is reserved for a complete observation with no qualifying actions. Own goals are not credited as player goals. Assists follow the existing goal-assist pass flag definition.

Charts show raw archive counts with separate category scales. The trend uses the current history page, with chronological ordering within that page. No continuous tracking data is available. The service calculates match metrics on demand, which may become slow as the archive grows.

## Verification

Run the backend unittest suite and `pnpm test`, `pnpm typecheck`, `pnpm build` and `pnpm test:e2e` from the frontend directory. Real-data tests use the three locally loaded StatsBomb matches. Browser tests require the local SQLite archive and a supported browser. No database migration is needed.
