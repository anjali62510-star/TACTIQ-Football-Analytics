# TACTIQ

**AI-Powered Football Tactical Intelligence & Performance Analytics**

*Football Intelligence. Smarter Decisions.*

TACTIQ is a student football analytics platform designed to turn real match events into reproducible statistics and evidence-linked tactical interpretations.

## Project status

The local StatsBomb ingestion pipeline, analytics, FastAPI, Match Explorer, Match Center, profiles, comparison workspace, tactical insights, Intelligence Brief and cross-match team and player scouting, opposition preparation, competition intelligence and the Data Quality workspace and source-backed Overview dashboard are available. AI explanations are optional and require server-side provider configuration.

## Stack

React, TypeScript and Vite for the interface, Python and FastAPI for the API, and SQLite for local storage. The modular monolith will keep ingestion, analytics and presentation contracts independently testable.

## Data

The primary source is [StatsBomb Open Data](https://github.com/hudl/open-data). Coverage varies by competition and match. Event data does not provide continuous optical tracking. See [data guidance](data/README.md) for attribution and licensing.

## Setup direction

From the repository root in PowerShell, use the existing project environment.


For a new environment, create it with `python -m venv .venv` and install `requirements-api.txt` using `.venv\Scripts\python.exe -m pip install -r requirements-api.txt`. The default database is `data/tactiq.sqlite3`. The existing file already contains the three selected matches when present. Do not replace it. Back up an existing database before applying migrations.

Start the backend in one terminal

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.tactiq_api.app:app --reload
```

Start the frontend in a second terminal

```powershell
Set-Location frontend
pnpm install --frozen-lockfile --ignore-scripts
pnpm dev
```

Open the URL printed by Vite. The development proxy forwards `/api` to the local backend. See [Match workspace setup](docs/frontend/match-workspace.md) for migrations, environment options and verification. See [database loading](docs/database/loading.md) and [API setup](docs/api/overview.md).
## Roadmap

1. Establish the foundation and documentation.
2. Define data contracts and inspect a small real match sample.
3. Implement ingestion and validated metrics.
4. Build API and Electric Sports-Tech interface.
5. Add evidence-linked insights, tests and a deployment demonstration.

See [architecture](docs/architecture/overview.md) and [methodology](docs/methodology/metrics.md).

See [ingestion workflow](docs/ingestion-workflow.md) for Windows commands and storage details.

See [Cross-match scouting](docs/methodology/cross-match-scouting.md) for aggregation, evidence and limitations.

See [Intelligence Brief](docs/methodology/intelligence-brief.md) for report sections, evidence and PDF export.

See [frontend design system](docs/frontend/design-system.md) for local setup and component guidance.

See [Player Scouting](docs/frontend/player-scouting.md), [methodology](docs/methodology/player-scouting.md) and [API endpoints](docs/api/player-scouting.md).

See [Opposition Analysis](docs/frontend/opposition-analysis.md), [methodology](docs/methodology/opposition-analysis.md) and [API](docs/api/opposition-analysis.md).

See [Competition Intelligence](docs/frontend/competition-intelligence.md), [methodology](docs/methodology/competition-intelligence.md) and [API](docs/api/competition-intelligence.md).

See [Data Quality](docs/frontend/data-quality.md), [methodology](docs/methodology/data-quality.md) and [API](docs/api/data-quality.md) for read-only validation, provenance and report exports.

See [Overview and global search](docs/frontend/overview.md), [product integration](docs/frontend/product-integration.md) and [API endpoints](docs/api/overview.md) for Day 33 workflows.
