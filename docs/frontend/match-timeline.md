# Match event timeline

Match Center displays source-backed incidents from `GET /api/v1/matches/{id}/timeline`. The endpoint includes shots, goals, own goals credited by the source, substitutions, committed fouls and bad behaviour. Cards are classified from source card labels. The paired Own Goal Against event is excluded to avoid counting the same own goal twice.

## Ordering and clocks

The API orders incidents by period, elapsed time within the period, source event index and event ID. The original timestamp and event index remain available. The frontend loads every page and rejects changing or duplicate pages rather than displaying an incomplete timeline.

Displayed minutes use the period's scheduled start and the elapsed period clock. The first minute is 1′, the second half begins at 46′, and extra-time halves begin at 91′ and 106′. Added time appears as 45+1′, 90+1′, 105+1′ or 120+1′ and onward. The source timestamp remains visible in event details. Shootout events show SO without an inferred match minute.

## Filters and details

The default match-play view includes periods 1–4. Choose all periods or an available individual period to inspect shootout incidents. Team, category, period and inclusive minute bounds combine locally. Minute bounds exclude shootouts. Added-time minutes can overlap the following period's scheduled clock, so use the period filter to distinguish them.

Select an incident to inspect its source type, team, player, replacement when available, period, displayed minute, source timestamp and applicable attributes. Use the return action to restore focus to the event. Reset clears all filters. Counts refer to the supported timeline incidents, not every StatsBomb event.

## Verification

Run `pnpm test`, `pnpm typecheck`, `pnpm build` and `pnpm test:e2e` from `frontend`. Browser tests require the local SQLite archive and configured browser. Run `.\.venv\Scripts\python.exe -m unittest discover -s tests -q` from the repository root.

Event timestamps reflect the source annotations. Missing player names and optional attributes are not inferred. The timeline is not continuous tracking data.
