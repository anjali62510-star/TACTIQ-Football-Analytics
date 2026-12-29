# TACTIQ

**AI-Powered Football Tactical Intelligence & Performance Analytics**

*Football Intelligence. Smarter Decisions.*

TACTIQ is a local football analytics workspace built on real StatsBomb Open Data. Explore match events, compare teams and players, and trace tactical observations to their supporting evidence.

## Explore

- Executive Overview, Competition Intelligence and Match Explorer
- Match Center with shot maps, passing networks and event timelines
- Team and player profiles, comparison and cross-match scouting
- Tactical insights, optional AI explanations, Intelligence Brief and opposition preparation
- Data Quality, provenance, global search and methodology references

The bundled development scope is three selected matches when local data has been prepared. Coverage is limited to imported records.

## Architecture

StatsBomb JSON → validated canonical snapshots → SQLite → deterministic analytics → evidence-backed insights → FastAPI → React.

Python, SQLAlchemy and Alembic manage local persistence. React, TypeScript and Vite provide the Electric Sports-Tech interface. Optional OpenAI explanations select from permitted interpretations and are validated on the server. The deterministic findings remain available without AI.

See [architecture](docs/architecture/overview.md), [metric methodology](docs/methodology/metrics.md) and [release readiness](docs/release-readiness.md).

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

## Data and limitations

Source [StatsBomb Open Data](https://github.com/hudl/open-data). Published analyses should credit StatsBomb and use its logo as requested in the [source terms](https://github.com/hudl/open-data#terms--conditions). Review the [license](https://github.com/hudl/open-data/blob/master/LICENSE.pdf) and [data guidance](data/README.md) before distribution. Commercial rights are not assumed.

Event locations describe recorded actions. They cannot establish continuous tracking, player speed, intent or causation. Missing values remain unavailable. Scouting results describe the selected sample. See [methodology](docs/methodology/metrics.md).

This is a local demonstration application. Public deployment requires additional authentication, operational controls and security review. No production deployment is claimed.
