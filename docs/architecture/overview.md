# Architecture

TACTIQ is planned as a modular monolith with a React and TypeScript client, FastAPI backend and PostgreSQL persistence. Day 4 implements a local ingestion pipeline. Day 6 adds database models and migrations. API and frontend remain planned.

## Data flow

StatsBomb JSON → ingestion → validation and normalization → persistence → analytics → evidence-linked insights → API → React.

Raw source documents remain reproducible inputs. Normalized records represent source facts. Metrics are derived calculations. Insights interpret those metrics and reference their evidence. Each layer retains identifiers needed to trace results upstream.

## Responsibilities

| Component | Responsibility |
|---|---|
| Ingestion | Select available competitions and matches, read source files, record revision and checksums, and coordinate repeatable imports. |
| Validation and normalization | Validate required identifiers and event shapes, preserve optional fields and source coordinates, and report rejected records. |
| Persistence | Store source references, normalized entities and versioned results in PostgreSQL. Enforce relationships and transactional imports. |
| Analytics | Compute deterministic metrics from selected normalized records with explicit filters, denominators and versions. |
| Insights | Generate deterministic observations from metrics and link each claim to evidence. Optional future AI wording must remain grounded in that evidence. |
| FastAPI | Expose read-oriented resources and analytical results using documented response conventions. |
| React | Render real results, filters, provenance, unavailable states and separately labeled interpretations. |

## Module boundaries

Ingestion owns source acquisition and import coordination. Normalization accepts source records and returns validated records and diagnostics. Persistence owns database access. Analytics consumes normalized records without fetching source files. Insights consume metric results and evidence references. API handlers orchestrate services and return contracts. The client consumes API responses without redefining metric formulas.

## Reproducibility

Identify imports by source revision and match ID, retain a source checksum and record normalization and metric versions. Write each local match snapshot atomically. Future database imports should be transactional. Reimporting identical input should produce the same records without duplicates. Changed input requires a recorded new revision and explicit replacement of that match's derived results.

## Contracts

See [event contract](../specs/event-contract.md), [API conventions](../specs/api-conventions.md) and [metric methodology](../methodology/metrics.md).

See [database schema](../database/schema-and-migrations.md) for persistence boundaries and migration commands.
