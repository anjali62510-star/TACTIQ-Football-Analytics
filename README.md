# TACTIQ

**AI-Powered Football Tactical Intelligence & Performance Analytics**

*Football Intelligence. Smarter Decisions.*

TACTIQ is a local football analytics workspace built on real StatsBomb Open Data. Explore match events, compare teams and players, and trace tactical observations to their supporting evidence.

Football event data is detailed but difficult to turn into consistent, reviewable decisions. TACTIQ organizes recorded match actions into documented metrics, comparisons and tactical observations whose source scope can be inspected. It is designed for students, football analysts, coaches and scouting staff who need reproducible evidence rather than opaque rankings.

## Explore

- Executive Overview, Competition Intelligence and Match Explorer
- Match Center with shot maps, passing networks and event timelines
- Team and player profiles, comparison and cross-match scouting
- Tactical insights, optional AI explanations, Intelligence Brief and opposition preparation
- Data Quality, provenance, global search and methodology references

The repository's default local database contains a three-match development sample when local data is prepared. Separate external WSL 2023/24 pilot databases have been validated at 12 and 36 matches; those files and their raw source cache are not bundled here. All 132 pinned WSL fixture source pairs have been fingerprint-validated, but they have **not** been imported into a 132-match database. `FULL_SEASON_TARGETS` is empty and full-season import remains unauthorized.

## Architecture

StatsBomb JSON → pinned source validation → canonical v2 snapshots → local SQLite → deterministic analytics and coverage → evidence-backed insights → FastAPI → React.

**Frontend:** React 19, TypeScript and Vite. **Backend:** Python 3.12, FastAPI, Pydantic and SQLAlchemy. **Local persistence:** SQLite with Alembic migrations. PostgreSQL is not the verified runtime database for this project; live PostgreSQL integration remains unverified.

Optional OpenAI explanations receive a bounded evidence packet and may select only supported evidence references and a permitted interpretation. The server validates that selection and renders factual numbers from deterministic evidence. Deterministic findings remain available when AI is unavailable or disabled. Provider tests use a mocked boundary; live model behavior is not claimed.

See [architecture](docs/architecture/overview.md), [API guide](docs/api/overview.md), [metric methodology](docs/methodology/metrics.md), [coverage methodology](docs/methodology/multi-match-coverage.md) and [release readiness](docs/release-readiness.md).

## Screenshots

These genuine browser captures show the **three-match local demonstration dataset**. They were taken from the running application at a 1440 × 1000 viewport; the shot map and passing network captures focus on their visualizations. Data is historical StatsBomb Open Data, and tournament/source completeness is not implied.

### Executive dashboard

![TACTIQ executive dashboard showing the three-match archive and evidence-backed overview](docs/screenshots/01-executive-dashboard.png)

### Competition intelligence

![Competition Intelligence for the imported FIFA World Cup sample, with coverage disclosure and venue comparison](docs/screenshots/02-competition-intelligence.png)

### Match explorer

![Match Explorer showing the three imported historical fixtures and archive filters](docs/screenshots/03-match-explorer.png)

### Match center

![Match Center for Argentina versus France, including match metrics, evidence-linked insights, timeline, shot map and passing network](docs/screenshots/04-match-center.png)

### Shot map

![Interactive shot map with recorded shot locations, outcomes and supplied xG for Argentina versus France](docs/screenshots/05-shot-map.png)

### Passing network

![Interactive passing network showing completed-pass links between Argentina and France players](docs/screenshots/06-passing-network.png)

### Player profile

![Alexis Mac Allister player profile with sample-scoped performance metrics and match history](docs/screenshots/07-player-profile.png)

See the [architecture overview](docs/architecture/overview.md) and [metric methodology](docs/methodology/metrics.md) for data flow, formulas, scope and limitations.

## Analytics approach

Metrics are computed from recorded event data using documented definitions, denominators and source scope. The API distinguishes known zero values from unavailable values, reports coverage and provenance, and links tactical observations to supporting events. Comparisons and scouting describe the selected matches; they should not be read as universal player or team rankings. See the [methodology overview](docs/methodology/metrics.md), [shot methodology](docs/methodology/shot-analytics.md), [comparison reliability](docs/methodology/comparison-reliability.md) and [multi-match coverage rules](docs/methodology/multi-match-coverage.md).

## Windows setup

Use Python 3.12, Node.js and pnpm 11.25.0. Run from the repository root in PowerShell.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-api.txt
Set-Location frontend
pnpm install --frozen-lockfile --ignore-scripts
Set-Location ..
```

Skip virtual environment creation when one already exists. The default source database is `data/tactiq.sqlite3`. Preserve and back up an existing database. For a new database, prepare the selected snapshots and load them using [the ingestion workflow](docs/ingestion-workflow.md) and [database loading guide](docs/database/loading.md). These local data files are excluded from Git.

```powershell
.\.venv\Scripts\python.exe -m backend.tactiq_ingest.cli
.\.venv\Scripts\python.exe -m backend.tactiq_ingest.canonical
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m backend.tactiq_db.load
```

Run migrations only against the intended new or backed-up database. Source acquisition requires network access.

## Run locally

Start the API from the repository root.

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.tactiq_api.app:app --host 127.0.0.1 --port 8000
```

Start the frontend in a second terminal.

```powershell
Set-Location frontend
pnpm dev
```

Open the URL printed by Vite. Interactive API documentation is at [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs). See [API guide](docs/api/overview.md).

## Configuration and optional AI

Process environment variables configure the application. The example file is a template and is not loaded automatically. `DATABASE_URL` can select a SQLite file. The frontend defaults to the same-origin `/api/v1` proxy. `TACTIQ_DEV_API_TARGET` changes the local proxy target.

AI is optional. Install `requirements-ai.txt` in the virtual environment and configure `OPENAI_API_KEY` and `TACTIQ_AI_MODEL` securely on the server. See [AI methodology](docs/methodology/ai-explanations.md) for timeout, rate limits, privacy and cost. Never put secrets in Vite variables or Git.

## Checks

```powershell
.\.venv\Scripts\python.exe -X utf8 -m unittest discover -s tests -q
Set-Location frontend
pnpm typecheck
pnpm build
pnpm test
node --test --test-concurrency=1 e2e/*.test.mjs
```

Browser tests require the local database and Microsoft Edge. Set `TACTIQ_BROWSER_PATH` and `TACTIQ_PYTHON` if the defaults do not match your installation.

**Current backend regression limitation:** the complete run reported 257 tests, 10 errors and 4 skipped tests. The visible errors involved hard-link and reparse-point permissions under sandbox-managed Windows temporary paths. Focused SQLite URI, API and database tests passed; the full backend suite is not a clean pass.

## Data and limitations

Source: [StatsBomb Open Data](https://github.com/hudl/open-data). This is historical match data, not a live feed. The default local demonstration database is a three-match sample; separate external WSL pilot databases cover 12 and 36 matches. The pinned 132-match source catalog has been validated, but a 132-match database has not been created and full-season import remains unauthorized. No full-season analytical or scalability result is claimed.

Competition overview and trends returned HTTP 200 in approximately 29 seconds in two sequential observations per endpoint against the 36-match database. These are local in-process measurements, not production percentiles; they exceed the proposed 15-second target. Broader load, concurrency and 132-match performance remain unverified. See the [final readiness assessment](docs/performance/milestone-10-final-readiness-gate.md).

Event locations describe recorded actions. They cannot establish continuous optical tracking, player speed, intent or causation. StatsBomb 360, where available, provides event-specific context rather than continuous tracking. Missing values remain unavailable. Scouting results describe the selected sample.

Review the [StatsBomb source terms](https://github.com/hudl/open-data#terms--conditions), [license](https://github.com/hudl/open-data/blob/master/LICENSE.pdf) and [data guidance](data/README.md) before publishing derived analysis or deploying publicly. Attribute StatsBomb and use its logo as requested by the source guidance. Commercial rights are not assumed, and written clarification for public redistribution/deployment remains outstanding.

This is a local demonstration application. Public deployment requires additional authentication, operational controls and security review. No production deployment is claimed.
