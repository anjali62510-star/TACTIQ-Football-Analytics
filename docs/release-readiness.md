# TACTIQ release readiness

## Product

TACTIQ turns selected StatsBomb match events into reproducible football analytics and evidence-linked tactical observations. The current release is suitable for a local student demonstration. Public production deployment has not been verified.

## Feature inventory

| Workspace | Capability |
| --- | --- |
| Overview | Imported archive counts, coverage and navigation |
| Competition Intelligence | Selected competition samples, trends and leaderboards |
| Match Explorer | Search, filters, sorting and match navigation |
| Match Center | Match context and linked workflows |
| Shot Map | Recorded shot locations, outcomes and supplied xG |
| Passing Network | Directed pass relationships and spatial evidence |
| Timeline | Recorded match events in period order |
| Team and Player Profiles | Source-backed performance and coverage |
| Comparison Studio | Shared-scope team or player comparisons and shareable URLs |
| Tactical Insights | Deterministic evidence-linked observations |
| AI Explanations | Optional validated interpretation selection |
| Intelligence Brief | Match report and export |
| Team and Player Scouting | Cross-match samples and evidence navigation |
| Opposition Analysis | Source-backed preparation and brief |
| Data Quality | Validation, provenance and reliability reports |
| Global Search | Competition, match, team and player discovery |
| Methodology | Metric definitions and limitations |

## Architecture and stack

React and TypeScript run in a Vite client. FastAPI exposes typed services over Python analytics and SQLAlchemy. SQLite stores the local relational source, with Alembic migrations. Quality reports use separate local storage. The application follows a modular monolith.

StatsBomb JSON is acquired at a pinned revision, validated and normalized into canonical snapshots. Transactional loading preserves source identifiers and provenance. Deterministic analytics read the stored records. Insight rules link observations to supporting evidence. The client displays these results through the API.

## Methodology and AI

See [metric definitions](methodology/metrics.md), [shot analytics](methodology/shot-analytics.md), [passing](methodology/passing-analytics.md) and [quality](methodology/data-quality.md). xG uses supplied shot values with incomplete coverage represented explicitly. Pass completion uses classified passes. Period filters exclude shootouts from play metrics. Playing time is estimated from available intervals and match clocks. Progressive passes require valid locations and classification.

The [AI layer](methodology/ai-explanations.md) accepts bounded evidence packets and selects permitted hypotheses. The server validates references and renders numerical claims from source evidence. Without configuration or on provider failure, deterministic insights remain available. Live external AI generation was not tested for this release.

## Audit and security

The audit reviewed API routes, navigation, database access, analytics, ingestion, AI boundaries, configuration, tests, documentation and tracked files. The unused Tactical Lab navigation link was removed. Dashboard quality history now reads only the latest report. Comparison sharing gained browser coverage.

Secrets belong in server environment variables. Vite variables are public. API errors are sanitized, request parameters validated, and no permissive CORS middleware is enabled. The local database is excluded from Git. The AI provider has bounded timeouts, validated output and process-local throttling.

The local application has no user authentication. Before public exposure, add authentication and authorization, TLS, shared abuse controls, operational monitoring, backups and a deployment security review. AI requests send evidence to the configured provider and may incur charges.

## Audit priorities

| Priority | Finding | Disposition |
| --- | --- | --- |
| High for public use | Local API has no user authentication | Keep local until deployment controls are implemented |
| Medium | Dashboard decoded all stored quality reports | Changed to a latest-only query and tested |
| Low | Tactical Lab linked to a placeholder | Removed the unused navigation entry |
| Low | API conventions and setup guidance were outdated | Updated release documentation |

No database migration or metric definition change was required.

## Performance

A temporary SQLite benchmark used 2,000 synthetic reports with 4 KB payloads. Five full-history reads took 44–54 ms each. The latest-only query took 9–12 ms each. These are local measurements, not production load results. The query still sorts the report table.

Local in-process API median times over three requests were 2.0 ms for health, 11.5 ms for the dashboard, 5.3 ms for the match catalog and 231.0 ms for match metrics. Results depend on machine and data size. Analytics may load full match records; large archives need profiling and query/index review.

## Validation

The full backend suite passed 164 tests. The frontend suite passed 38 tests. All 8 browser tests passed, including desktop, tablet and mobile checks across the connected workflows. TypeScript and the production build passed. The browser suite uses the local database and Edge.

SQLite integrity returned `ok` and foreign-key checks returned zero violations. The source SHA-256 was `8a0ad2f067e0865bb3b379f6e6877024b4ccbd878f2e45ed574b1ab4ea7342d6` during validation. The final checksum is checked again before publication.

All three stored matches passed cross-module reconciliation for team, player, shot, passing and network checks. Each reported a coverage warning. Missing values and unclassified outcomes remain visible.

| Match ID | Events | Reconciliation checks |
| --- | --- | --- |
| 8658 | 2,978 | 4,030 passed |
| 3869519 | 3,806 | 5,020 passed |
| 3869685 | 4,407 | 5,807 passed |

Production JavaScript advisory audit returned zero vulnerabilities. An OSV query of 31 installed Python package versions returned no affected packages. `pip check` passed. These checks are point-in-time and do not replace a penetration test.

## Local demonstration

1. Follow the [Windows setup](../README.md) and start the API and frontend.
2. Open Overview and select a competition in Match Explorer.
3. Open a match, inspect its shots, passing network and timeline.
4. Follow a tactical observation to its evidence and create an Intelligence Brief.
5. Open a team or player profile, inspect scouting coverage and compare entities.
6. Finish with Opposition Analysis, Data Quality and methodology references.

## Limits and future work

The archive is a small selected sample. Event data cannot establish continuous tracking, running speed or tactical intent. Event-specific 360 snapshots do not provide continuous movement. Competition coverage is incomplete. Statistical observations may reflect sample size and context.

Review [data attribution](../data/README.md) and source license terms before distribution. Commercial rights are not assumed. Future work includes public deployment controls, load testing on larger archives, accessibility review and broader licensed coverage. The separate UI redesign remains outside this release.
