# TACTIQ Milestone 10 — Final Full-Season Readiness Gate

**Overall decision: NO-GO for a 132-match import.** The pinned local source files and the existing 12/36-match databases verify successfully. Existing analytical logic has substantial correctness and response-equivalence evidence for implemented scopes. The 36-match competition overview and trends still take about 29 seconds unprofiled, above the proposed 15-second target; no 132-match database, full-scope performance, recovery, or licensing clearance exists. This final planned roadmap milestone is an assessment, not an import permit. No additional roadmap milestone is proposed here.

## Project and Git baseline

- Project: `C:\Users\Anjali\Projects\TACTIQ`
- Starting branch: `main`
- Starting HEAD: `5bda257671f8b7e109e73f984dcddd3f77f9ee61`
- Recorded upstream: `origin/main` at `54b5adad3745bf983045cd2053a85751e3025a98`
- Starting state: 11 commits ahead, 0 behind; no staged or tracked uncommitted changes. Pre-existing untracked `.agents/` and `artifacts/` were preserved.
- The final report is the only file changed for Milestone 10. No application code changed.

## Completed project and milestone inventory

- **Milestones 1–6:** repository foundation, architecture and data contracts; StatsBomb dataset discovery; canonical normalization/provenance; relational schema and migrations; ingestion/database loading; and scoped WSL pilot plus operational safeguards. The 12-match pilot, 36-match intermediate dataset, and frozen 132-fixture source catalog are separate scopes.
- **Evidence Integrity:** validates that explanation claims match deterministic rule output, metric identity/units/formulas, match scope, supported references, and source metadata. It does not independently authenticate a database or prove upstream event completeness.
- **Comparison Reliability:** distinguishes confirmed, listed-only and unknown participation; reports exposure and event-clock minute estimates; preserves unavailable per-90 values and sample-context warnings.
- **Multi-Match Scalability:** separates match selection from pagination, discloses coverage, and requires `source_reconciled` rows for recurrence. The implementation has been validated on the 36-match WSL selection, not the entire 132-match season.
- **Milestone 7:** SQLite EventLink UUID result-conversion optimization with recorded exact JSON equivalence for ten API routes. Performance measurements remained variable.
- **Milestone 8:** full-season readiness and operational-control assessment. Its backend result was 251 tests run, 249 passed, 0 failed/errors, 2 skipped, exit 0; skipped test identities/reasons were not retained in the quiet report.
- **Milestones 9A–9D:** capacity and benchmark recovery; competition profiling; bounded request profiler/reuse assessment; and performance/capacity reassessment. No competition facts cache or full-season permit was introduced.
- **Days 1–34 product work:** documented ingestion, analytics, API, frontend, intelligence and production-readiness areas are present. Product feature presence does not establish full-season performance or licensing clearance.

Evidence sources include `docs/quality/analytics-validation.md`, `docs/methodology/comparison-reliability.md`, `docs/methodology/multi-match-coverage.md`, `docs/methodology/ai-explanations.md`, `docs/ingestion-workflow.md`, `docs/operational-readiness.md`, the committed Milestone 7–9 reports, and the external pilot reports `full-season-readiness-audit.md`, `full-season-readiness-assessment-milestone-5.md`, `full-season-operational-readiness-milestone-6.md`, and `intermediate-validation-36-match.md`.

## Source integrity and database safety

The existing `backend.tactiq_ingest.intermediate.preflight()` was run read-only. It verified the frozen FA WSL 2023/24 selection (competition 37, season 281), pinned revision `4b73468fc5b0f1950f9f66fada70ad3a4f9327cb`, 132 unique fixture records, and all 264 validated event/lineup file fingerprints. The selected 36-match subset remains separately defined. The 264 validated source files total 431,814,790 bytes. This confirms local content/fingerprint and manifest consistency; it cannot establish that the upstream provider captured every event.

The four protected databases were opened read-only (`mode=ro`, with `PRAGMA query_only=ON`). Each integrity check returned `ok`, each foreign-key check returned zero rows, and current SHA-256 values match documented baselines:

| Database | Bytes | Matches / ingestion ledger | Integrity | FK violations | SHA-256 |
|---|---:|---:|---|---:|---|
| Production `data/tactiq.sqlite3` | 9,457,664 | 3 / 3 | `ok` | 0 | `8a0ad2f067e0865bb3b379f6e6877024b4ccbd878f2e45ed574b1ab4ea7342d6` |
| Development `tactiq-dev.db` | 159,744 | 0 / 0 | `ok` | 0 | `480ed502be46cdb6e40b6194fe329f71af718d918594b775658a1399fc936ea5` |
| 12-match pilot `pilot.sqlite3` | 37,535,744 | 12 / 12 | `ok` | 0 | `b517aa2af04f7d34d2b5da51865ded8968d51b8da1ae43fb83907e65347040bf` |
| 36-match intermediate `intermediate-36.sqlite3` | 115,064,832 | 36 / 36 | `ok` | 0 | `4746765da5000c95e00681ecd193065f6e87c7b1726d8338a21ed8fef8c1a8ef` |

`FULL_SEASON_TARGETS` is still empty. No full-season destination or permit was created. No database or source file was written, downloaded or replaced.

## Analytical correctness and regression evidence

### What is supported

- Day 12/`docs/quality/analytics-validation.md` reconciles canonical records for its selected real matches across team/player, shot, passing, period and network totals, and tests duplicates, invalid references, missing values and unknown outcomes. It explicitly retains null as unavailable and zero as a known zero.
- WSL pilot and 36-match reports record source-to-database counts, identities, fingerprints, ledger coverage, referential integrity and idempotent resume checks. The M4 crash-closure test uses a disposable on-disk DB and real subprocess termination; the M6 report documents backup/restore checks on disposable targets.
- Comparison methods count only confirmed appearances in totals, mark unknown participation, and make event-clock minutes/per-90 unavailable when required timing or participation is unknown. Listed-only inclusion is explicit.
- `coverage_status()` distinguishes `source_reconciled`, `unverified`, `inconsistent` and `unavailable`. `events_usable()` permits reconciled and unverified sources for descriptive analytics; recurrence separately requires reconciled coverage. Match selection is distinct from pagination.
- The deterministic insight remains independent of the optional provider. The AI evidence boundary validates allowed references and rule-backed numeric claims; offline provider tests use mocks and do not prove live provider behavior.
- Milestone 7 recorded exact JSON equality for ten API routes. Milestone 9C recorded overview/trends body hashes; four Milestone 10 requests reproduced those two hashes exactly.

### What remains unproven

No independent authoritative expected event count is available for this source. A matching source hash/count reconciliation does not prove that StatsBomb's upstream event capture is complete. The 132-match database and its aggregates have not been reconciled. No real external AI response was verified. Event data and event-specific 360 snapshots are not continuous optical tracking or live data.

Historical backend regression evidence is not the same as a fresh full run in Milestone 10. M8 recorded 251 tests (249 passed, two skipped with reasons unidentified); M9C later ran the affected competition, snapshot and multi-match suites with 12 passing tests. No test was rerun in this documentation/audit milestone.

## Performance and scalability

The proposed competition overview/trends target remains 15 seconds. The current 36-match sequential samples do **not** meet it:

| Request | Unprofiled observations (n=2) | Status/response | Response SHA-256 |
|---|---:|---|---|
| Overview, competition 37 / season 281 | 28.805 s; 28.925 s | HTTP 200, 6,917 B | `451ad17687196d7a6d29d5d81de2c623fd1a7d0325ca4fbd5e7f045a6d84c650` |
| Trends, competition 37 / season 281 | 29.520 s; 29.044 s | HTTP 200, 58,661 B | `5e4d152f25d2d8d5dd37a319f0511fe84dc92520f67051b7743ee18bd4349b8a` |

These are two sequential in-process TestClient observations per route, with client startup/shutdown outside timing. They are not production percentiles. No extended benchmark was run.

The 9C profiles are separate instrumented observations: about 61 seconds per request under cProfile, including request dispatch but excluding client/app lifespan. They show eight snapshot-loader batches; about 380,000 SQLAlchemy result-iteration calls; 357,378 JSON decodes; 108 team metric calculations and 36 player metric calculations; UUID conversion; and only about 0.12 seconds accumulated cursor execution. Nested cumulative values overlap. The measured costs are primarily row/result materialization, JSON parsing and Python analytics, rather than SQL statement execution. The difference between ~29-second unprofiled and ~61-second profiled observations demonstrates profiler overhead; it is not evidence of doubled production latency.

Milestone 7 documented substantial run-to-run variability: one final five-repeat run put overview/trends around 27.7/28.1 seconds, while an earlier run was around 6 seconds. Milestone 9D's two observations per route cluster near 29 seconds in their own conditions and agree with the slow 9A/7 run, but do not explain earlier differences. The 7B shared TestClient four-worker sample amplified competition overview to a 70.94-second median per request (n=7), versus about 6.01 seconds sequential in that experiment. That is in-process contention evidence, not an external-server load test.

No additional optimization was made: there is no repeated request-local facts computation in overview or trends, and reducing row/JSON work has not been shown equivalent for all source evidence, coverage, provenance or null behavior. No 132-match analytics latency, memory, concurrent server throughput or response-size result exists. Full-season scalability confidence is therefore NO-GO.

## Operational readiness and capacity

### Measured facts

- Existing SQLite sizes: 37,535,744 bytes (12 matches) and 115,064,832 bytes (36 matches).
- Pinned 132-fixture event/lineup cache: 431,814,790 validated bytes across 264 files.
- Current `Get-PSDrive C` point-in-time free space: 51,432,886,272 bytes.
- M4 36-match import completed in 55.74 seconds. Its database was 115,064,832 bytes. A later repeat-verification process reported a 475,168,768-byte peak working set, including source preflight and reconstruction of all selected canonical documents, not only SQL writes. M7's different benchmark process reported a peak working set around 572.7 MB. These unlike process conditions are 36-match measurements, not full-season memory estimates.
- M6 backup/restore verification and M4/M6 disk-backed crash/resume/idempotency coverage apply to disposable/36-match paths, not a 132-match database.

### Estimated planning envelope

Linear extrapolation from observed 12- and 36-match database bytes gives 412,893,184–421,904,384 bytes for 132 matches. Because data volume and SQLite overhead vary, the existing operational plan uses a 500,000,000-byte DB allowance. Adding a 431,814,790-byte extra source-staging copy, 500,000,000-byte backup allowance, 500,000,000-byte restore workspace, 100,000,000-byte journal/log allowance and 3,221,225,472-byte safety reserve gives **5,253,040,262 bytes** planned. Current free space exceeds that model by about 46,179,846,010 bytes. Every component other than the existing source bytes, current free-space observation, existing databases and safety-reserve policy is a planning allowance/estimate. The real 132-match DB, backup, restore and peak WAL/temp sizes remain unknown; ample observed space is not a target-specific capacity guarantee.

### Controls and gaps

The current full-season allowlist is empty, and there is no exact-path 132-match permit. The 12- and 36-match runners use scoped manifests, exact target protections, source fingerprint validation, durable per-match ingestion ledger transactions, conflict rejection and resumable behavior. M4/M6 crash tests exercise process termination against disposable on-disk DBs. Backup/restore helpers refuse existing/linked destinations and verify identity, counts, integrity and foreign keys. Those controls are not evidence that a full-season runner/target is authorized or has passed full-scope recovery.

There is no separately durable failed-attempt journal in the current ingestion ledger; completed matches are durable and failed/uncommitted match transactions roll back, so failures are reconstructed from source/manifest state and run output. Peak memory, full-season wall runtime, backup/restore duration, log growth, filesystem/journal peak and real-server concurrency remain unknown. No 132-match database or backup/restore workspace was created.

## Licensing and publication gate

The official [StatsBomb Open Data README](https://github.com/hudl/open-data) describes selected data as available for research and genuine interest in football analytics. It requests stating StatsBomb as the data source and using its logo when publishing, sharing or distributing research/analysis/insights. The repository links an accompanying [LICENSE.pdf](https://github.com/hudl/open-data/blob/master/LICENSE.pdf) and [StatsBomb Media Pack](https://statsbomb.com/media-pack/). These statements do not establish that this product may redistribute raw files or derived exports, deploy publicly, or support commercial scouting.

Before any publication/deployment decision, request written clarification from StatsBomb for the intended TACTIQ use: (1) retention, user access to, and redistribution of raw JSON or canonical exports; (2) public hosting and redistribution of derived metrics, charts and AI explanations; (3) commercial versus noncommercial scouting use and any required license; (4) required attribution wording, logo placement and use in UI, reports and exports; and (5) any registration or access conditions for the selected WSL data. This assessment makes no legal conclusion.

## Final readiness matrix

| Gate | Verdict | Evidence and remaining conditions |
|---|---|---|
| A. Source integrity | **GO for pinned bytes only** | 132 frozen fixtures and 264 event/lineup fingerprints revalidated. Upstream event completeness is unknown. |
| B. Database isolation | **CONDITIONAL GO** | Fail-closed path/manifest protections exist for scoped workflows; production, development, 12-match and 36-match DBs pass read-only integrity/hash checks. No full-season target is authorized. |
| C. Analytical correctness | **CONDITIONAL GO** | Reconciliation, evidence, coverage, missing-value, comparison and API-equivalence tests support existing scopes. No full-season reconciliation or upstream completeness contract. |
| D. Backend regression | **CONDITIONAL GO** | M8 full suite: 251 run, 249 passed, 0 failed/errors, 2 skips, exit 0; skipped test identities/reasons unknown. M9C focused regression: 12 passed. Not rerun at M10. |
| E. Performance | **NO-GO** | Both n=2 unprofiled route samples are ~29 s, above the proposed 15 s target. No reliable p95 or external-server load result. |
| F. 132-match scalability | **NO-GO** | No full-season DB, analytical run, peak memory, runtime or concurrency evidence. |
| G. Storage capacity | **CONDITIONAL GO for planning only** | 51.43 GB free against a 5.25 GB estimated envelope; actual DB/backup/restore/temp peak unmeasured. Recheck on any explicitly approved target. |
| H. Backup and recovery | **CONDITIONAL GO for 36-match mechanisms only** | Disposable backup/restore and persistent crash/resume tests pass for tested scopes. Full-season recovery remains untested. |
| I. Publication/licensing | **NO-GO** | Written answers for raw-data/derived-data distribution, hosting, commercial use and attribution/logo requirements are outstanding. |
| J. Import authorization | **NO-GO** | `FULL_SEASON_TARGETS=()`; no target or permit is authorized. This report grants no permission to import. |

## Requirements before any separately authorized import

1. Obtain written StatsBomb clarification for the intended publication, data-access and scouting use.
2. Obtain a separate explicit authorization for one exact external database path and the 132-fixture scope. Keep the current allowlist empty until reviewed changes are explicitly authorized.
3. Design and independently verify a full-season-specific runner/permit that revalidates all source fingerprints and manifest IDs, uses one writer and per-match transactions, resumes durably, and rejects bypasses/conflicts.
4. Perform an exact target-volume preflight and disposable full-scope-equivalent backup/restore, interruption, resume and idempotency drills; measure DB, WAL/temp, backup, restore, logs, memory and duration.
5. Agree performance budgets before any import; use repeatable, separately reported sequential and real-server concurrency measurements. Do not infer 132-match behavior from 36 matches.
6. After any separately approved operation, reconcile all 132 fixture IDs, records, ledger entries, relationships, coverage, provenance and analytics, then run the complete relevant release checks.

**Final conclusion: NO-GO for a 132-match import.** Current 36-match source integrity and correctness evidence is useful, and the planning storage envelope appears to fit the current free-space observation. Performance misses the proposed target, full-season scale/recovery is untested, and publication/licensing questions remain. No conditional planning result is an import permit.

**Safety confirmation:** no import, database write, source modification or download, dependency installation, permit/allowlist change, 132-match database creation, or Git push occurred. `.agents/` and `artifacts/` were preserved.
