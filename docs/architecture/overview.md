# Architecture

TACTIQ is a modular monolith with a React and TypeScript client, FastAPI backend and local SQLite persistence.

## Data flow

StatsBomb JSON → ingestion → validation and normalization → persistence → analytics → evidence-linked insights → API → React dashboard, search and analysis workspaces.

Raw source documents remain reproducible inputs. Normalized records represent source facts. Metrics are derived calculations. Insights interpret those metrics and reference their evidence. Each layer retains identifiers needed to trace results upstream.

## Responsibilities

| Component | Responsibility |
|---|---|
| Ingestion | Select available competitions and matches, read source files, record revision and checksums, and coordinate repeatable imports. |
| Validation and normalization | Validate required identifiers and event shapes, preserve optional fields and source coordinates, and report rejected records. |
| Persistence | Store source references, normalized entities and versioned results in SQLite. Enforce relationships and transactional imports. |
| Analytics | Compute deterministic metrics from selected normalized records with explicit filters, denominators and versions. |
| Insights | Generate deterministic observations from metrics and link each claim to evidence. Optional AI explanations remain grounded in that evidence. |
| FastAPI | Expose resources and analytical results using documented response conventions, including on-demand explanations. |
| React | Render real results, filters, provenance, unavailable states and separately labeled interpretations. |

## Module boundaries

Ingestion owns source acquisition and import coordination. Normalization accepts source records and returns validated records and diagnostics. Persistence owns database access. Analytics consumes normalized records without fetching source files. Insights consume metric results and evidence references. API handlers orchestrate services and return contracts. The client consumes API responses without redefining metric formulas. Workspace discovery queries existing source records with bounded result sets. URL state preserves applicable user-selected scope across existing pages.

## Reproducibility

Identify imports by source revision and match ID, retain a source checksum and record normalization and metric versions. Write each local match snapshot atomically. Future database imports should be transactional. Reimporting identical input should produce the same records without duplicates. Changed input requires a recorded new revision and explicit replacement of that match's derived results.

## Contracts

See [event contract](../specs/event-contract.md), [API conventions](../specs/api-conventions.md) and [metric methodology](../methodology/metrics.md).

See [database schema](../database/schema-and-migrations.md) for persistence boundaries and migration commands.

## Optional AI explanations

The [AI explanation layer](../methodology/ai-explanations.md) consumes deterministic insight evidence after analytics. A server-side provider selects an allowed interpretation and evidence order. Validation and rendering precede the response. Existing insight endpoints remain independent of provider availability.


## Product integration

The Overview and search routes aggregate existing records through the workspace API. They do not introduce source entities or analytics formulas. Workspace URLs retain selected competition and season where that scope is meaningful. See [product integration](../frontend/product-integration.md) and [workspace API](../api/overview.md).

## Multi-match analytical requests

Bounded request-local snapshot and calculation reuse supports repeated analytical paths. See [coverage and scalability](../methodology/multi-match-coverage.md) for invalidation, limits and measurement.
