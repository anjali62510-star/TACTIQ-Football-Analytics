# TACTIQ

**AI-Powered Football Tactical Intelligence & Performance Analytics**

*Football Intelligence. Smarter Decisions.*

TACTIQ is a student football analytics platform designed to turn real match events into reproducible statistics and evidence-linked tactical interpretations.

## Project status

The first local StatsBomb ingestion pipeline is available. The match explorer, match center, shot maps, passing networks, profiles and deterministic insight engine are planned and are not yet implemented.

## Planned stack

React, TypeScript and Vite for the interface, Python and FastAPI for the API, and PostgreSQL for storage. The modular monolith will keep ingestion, analytics and presentation contracts independently testable.

## Data

The primary source is [StatsBomb Open Data](https://github.com/hudl/open-data). Coverage varies by competition and match. Event data does not provide continuous optical tracking. See [data guidance](data/README.md) for attribution and licensing.

## Setup direction

Install compatible Python, Node.js and PostgreSQL or Docker when the application scaffolding is implemented. Copy .env.example to .env only when needed and supply local values privately. No application services are implemented yet.

## Roadmap

1. Establish the foundation and documentation.
2. Define data contracts and inspect a small real match sample.
3. Implement ingestion and validated metrics.
4. Build API and Electric Sports-Tech interface.
5. Add evidence-linked insights, tests and a deployment demonstration.

See [architecture](docs/architecture/overview.md) and [methodology](docs/methodology/metrics.md).

See [ingestion workflow](docs/ingestion-workflow.md) for Windows commands and storage details.
