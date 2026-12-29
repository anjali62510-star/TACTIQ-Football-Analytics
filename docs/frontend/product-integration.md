# Product integration workspace

The Overview page is the default route. It loads imported archive counts, available competition-season combinations, six recent matches and the latest recorded quality report. Competition and season filters update the shareable Overview URL. Links open existing analysis workspaces. Dashboard counts represent imported data and never claim full competition coverage.

## Global search

The top-bar search debounces input by 250 ms and starts after two characters. The server searches existing database records and returns up to five results per entity group. Users can request more for one group. Arrow keys change the active result, Enter opens it and Escape closes the list. Result links preserve source IDs. Loading, error, retry and no-results states are visible.

## Navigation and scope

| Journey | Route behavior |
| --- | --- |
| Competition → Match Explorer → Match Center | Competition and season filters stay in the URL and pass into matching records. |
| Match Center → Team Profile → Player Profile | Match team and lineup links retain competition and season. Team profiles expose listed players. |
| Match Center → Tactical Insights → Intelligence Brief | Insights scroll to their section. Brief links preselect the current match. |
| Team Profile → Team Scouting → Opposition Analysis | Team ID and valid competition and season scope are retained. |
| Player Profile → Player Scouting | Player ID and available team, competition and season scope are retained. |
| Analytics → Data Quality / Methodology | Persistent reference links open the corresponding workspaces. |

The Match Explorer stores search, competition, season, team, result and sort in its URL. Search typing uses replaceState to avoid adding one history entry per character. Changing another filter creates a navigable entry. Back and forward restore the selected filter scope. Team, player and competition pages keep their existing filters unless an incoming link supplies a scope.

On smaller screens the global search occupies its own top-bar row. Existing responsive navigation remains available. See [API endpoints](../api/overview.md) and [Overview](overview.md).
