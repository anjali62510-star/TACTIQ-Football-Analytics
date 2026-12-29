# Light interface implementation and review

## Audit and route checklist

The app uses hash navigation in `App.tsx`, `navigation.ts` and `AppShell.tsx`. Match analysis is embedded in Match Center. The shared styles load through `main.tsx`, with feature styles imported by their components. The API uses `useResource` and specialized loaders for paginated match and passing data. The initial design had dark literals in both global and feature styles.

| Route or workspace | Review scope |
| --- | --- |
| `#overview` | Scope, archive counts, recent matches, competition summary, observations and quality |
| `#matches` | Search, filters, results and match links |
| `#match/:id` | Score, lineups, statistics, insights, timeline, shots and passing |
| `#players`, `#player/:id` | Directory, participation, metrics, charts and history |
| `#teams`, `#team/:id` | Directory, record, charts, roster and history |
| `#player-scouting` | Player scope, evidence and cross-match results |
| `#scouting` | Team scouting and evidence |
| `#compare` | Entity selection, shared scope and comparison |
| `#competition-intelligence` | Discovery, overview, leaderboards, trends and matches |
| `#opposition` | Opposition selection, scope and report |
| `#brief` | Report selection, evidence and export |
| `#data-quality` | Coverage, issues, reliability, provenance and history |
| `#methodology` | Search and expandable definitions |
| `#foundation` | Component examples and design tokens |
| Shared shell | Navigation, search, inputs, dialogs, feedback, focus and responsive layouts |

## Verification checklist

- [x] Open the overview, match explorer and match center with imported data.
- [x] Inspect shot, passing, timeline and tactical evidence views within Match Center.
- [x] Open player and team profiles and populated comparison results.
- [x] Open competition, scouting, opposition and intelligence brief workspaces.
- [x] Open quality, methodology and the design reference, including their controls.
- [x] Exercise scoped dashboard filters, search, sidebar controls and mobile navigation.
- [x] Check desktop, 820 px tablet and 390 px mobile layouts for page overflow.
- [x] Run frontend, backend, TypeScript, production build and browser regression checks.
- [x] Open and decode the fifteen requested screenshots. Screenshots remain local artifacts.

Browser checks use the local StatsBomb database. Some long-running browser tests required an isolated retry. Keyboard focus and labelled controls were exercised. A full screen-reader audit and formal contrast certification remain outstanding.

## Data and freshness

StatsBomb Open Data is an imported historical event dataset. The status label describes the source, not a live feed. Dashboard values come from the existing scoped dashboard and competition APIs. Recent-match goals are the sum of the recorded scores, and observations link to the match evidence. The displayed fetch time is the local time of retrieval, not a source update time. Coverage and ingestion revisions remain available in Data Quality.

Hash and query parameters drive the existing filters. Requests abort when their scope changes, and responses are checked against the current key. Successful GET responses have a short per-tab cache keyed by the full path. Retry bypasses the cache and successful mutations clear it. Specialized paginated loaders retain their existing safeguards.

## Future live provider boundary

No configured live football provider is present. A future backend adapter should expose provider identity, supported competitions, fixture and event retrieval, source timestamps, coverage status and rate-limit information. Normalize provider identifiers separately from StatsBomb IDs. Keep credentials on the server, respect the provider's licensing and rate limits, and expose freshness and failures explicitly. Live coverage requires an authorized provider subscription or API access and permission for the intended use. Historical imports do not become live when refreshed.

## Visual system

The interface uses a light background, white surfaces, navy text, blue actions, muted slate text, and distinct amber and violet analytical accents. Pitch geometry and event coordinates are unchanged. Pitch fills use light green with visible field markings. Focus indicators, text labels, reduced-motion rules and responsive layouts remain available. Automated checks and manual review do not constitute accessibility certification.
