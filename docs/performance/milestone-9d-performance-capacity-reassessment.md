# TACTIQ Milestone 9D — Performance and Capacity Reassessment

**Executive verdict: 36-match correctness is supported, but 36-match competition latency remains above the previously proposed 15-second target; 132-match scalability and import authorization remain NO-GO.** The updated sequential samples confirm the 9A unprofiled latency range. The 9C profile identifies high-cost internal work but is too instrumented to be interpreted as endpoint latency. No analytics or application-code change is justified by the available evidence.

## Starting state and scope

- Repository: `C:\Users\Anjali\Projects\TACTIQ`
- Starting branch: `main`
- Starting HEAD: `074bf172ed65ec490abcf5d961307f779cc73be6`
- Upstream: `origin/main` at `54b5adad3745bf983045cd2053a85751e3025a98`
- Starting count: 10 ahead, 0 behind; tracked tree clean. Pre-existing untracked `.agents/` and `artifacts/` were preserved.
- Reviewed [Milestone 7 performance evidence](analytical-performance.md), [Milestone 8 readiness](full-season-readiness-milestone-8.md), [Milestone 9A capacity and benchmark recovery](milestone-9a-capacity-benchmark-recovery.md), [Milestone 9B profiling](competition-analytics-profiling-milestone-9b.md), and [Milestone 9C profiling and reuse assessment](competition-analytics-optimization-milestone-9c.md), plus the 9C profiler and existing benchmark scripts.
- No application source, configuration, permit, allowlist, database, or source-cache file was changed. No test suite was run in 9D because this is an assessment-only change and no application code changed.
- `FULL_SEASON_TARGETS` remains empty. No full-season target was created or authorized.

## Verification of Milestone 9C evidence

The committed 9C report records these response hashes and profiled request observations; both hashes match the unprofiled samples below:

| Route | Response bytes | Response SHA-256 | 9C profiled wall / process CPU | cProfile calls |
|---|---:|---|---:|---:|
| Overview, competition 37 / season 281 | 6,917 | `451ad17687196d7a6d29d5d81de2c623fd1a7d0325ca4fbd5e7f045a6d84c650` | 60.786 / 60.172 s | 30,379,961 |
| Trends, competition 37 / season 281 | 58,661 | `5e4d152f25d2d8d5dd37a319f0511fe84dc92520f67051b7743ee18bd4349b8a` | 61.658 / 61.078 s | 30,374,309 |

9C entered TestClient/app lifespan before timing and profiled only `client.get`. Its ~61-second values are still under cProfile and include in-process request dispatch. They are not normal production latency and are not combined with the unprofiled measurements.

## Controlled unprofiled request sample

Used the existing project `.venv` and a temporary helper outside the repository at `C:\Users\Anjali\OneDrive\Documents\ChatGPT\taqtic\m9d_unprofiled_check.py`. It opened only the existing 36-match DB with SQLite `mode=ro` and `PRAGMA query_only=ON`, created one TestClient per worker, entered client/app lifespan before the measured interval, and ran each endpoint sequentially in two separate worker processes. A parent timeout terminated any worker that exceeded 75 seconds. It wrote each completed result incrementally to `C:\Users\Anjali\OneDrive\Documents\ChatGPT\taqtic\TACTIQ-m9d-unprofiled.jsonl`. No request timed out. Process startup and client lifecycle are excluded from the request wall and CPU timings; the in-process HTTP/ASGI dispatch remains included.

| Endpoint | Repetition | HTTP | Bytes | Wall | Process CPU | Response hash vs 9C |
|---|---:|---:|---:|---:|---:|---|
| Overview | 1 | 200 | 6,917 | 28.805 s | 28.375 s | Exact match |
| Overview | 2 | 200 | 6,917 | 28.925 s | 28.250 s | Exact match |
| Trends | 1 | 200 | 58,661 | 29.520 s | 28.750 s | Exact match |
| Trends | 2 | 200 | 58,661 | 29.044 s | 28.313 s | Exact match |

These are two sequential observations per route, not a production benchmark or stable percentile estimate. The narrow ranges in this small sample support repeatability under these particular conditions only. They do not establish server concurrency or full-season latency. Request CPU time is close to wall time in each observation, consistent with CPU-heavy request work.

## Bottleneck assessment

The 9C profiler evidence for the 36-match dataset shows:

- `_load_snapshots()` ran eight times per request, once per five-match batch; wrapper cumulative duration was 36.451 s for overview and 36.798 s for trends under cProfile.
- The SQLAlchemy `Result.iterrows` profile rows accumulated about 24.9–25.1 s, with roughly 380,482 calls. `sqlite3.Cursor.fetchone` self time was about 4.9 s across roughly 379,193 calls. These fetching/materialization costs are separate from cursor statement execution.
- `json.loads` ran 357,378 times. Profile cumulative time was 9.521 s for overview and 9.606 s for trends; `raw_decode` self time was 4.259 s and 4.357 s respectively.
- `calculate_team_metrics` ran 108 times, with 10.424 s / 10.825 s cumulative time. `calculate_player_metrics` ran 36 times, with 9.739 s / 9.962 s cumulative time. Nested cumulative timings overlap and cannot be added to loader or endpoint totals.
- `_sqlite_uuid_text` ran 405,492 times and accumulated about 2.05 s; UUID initialization ran 173,456 times and accumulated about 2.57 s.
- SQL cursor execution accumulated only about 0.122 s for 92 statements and 0.124 s for 91 statements. This excludes result iteration, type conversion, JSON decoding, and calculations.

The 9C top cumulative rows include the TestClient/HTTPX and asyncio request-dispatch path because it contains the route call. Startup and shutdown were outside the measured window. The additional gap between unprofiled (~29 s) and profiled (~61 s) observations demonstrates significant cProfile/instrumentation overhead; the profile is useful for relative internal hotspots, not latency attribution. No separate amount is claimed for framework dispatch, machine background load, filesystem cache warmth, or physical disk wait.

Milestone 7 already found the SQLite EventLink UUID conversion optimization reduced that specific work while preserving complete API JSON equality. Current results still show large row iteration and JSON decode workloads. Their presence alone does not prove that records or fields can be skipped without changing source evidence, metric inputs, coverage, or provenance.

## Optimization decision

No application optimization was made. The 9C code-path review established that overview and trends each call `facts()` once, then consume that list once for their distinct aggregation. They do not request the same facts twice within a request. The existing bounded snapshot scope keys snapshots by session, transaction, and match ID, and has write/commit/rollback invalidation, but it does not create a safe facts reuse opportunity in these routes. Reuse between separate requests would be process-wide caching, prohibited here and not justified by current correctness/invalidation evidence.

Snapshot materialization, JSON decoding, and per-match calculations are measured costs, but a narrow safe reduction has not been demonstrated. Any future optimization must preserve complete response schemas and bytes, formulas, rankings, selected match IDs, `events_usable`, coverage/confidence, evidence/provenance, and null-versus-zero behavior. The 9C response hashes and existing focused tests provide a baseline; they do not prove a proposed optimization correct until rerun against before/after outputs.

## Dataset and storage evidence

Read-only checks confirmed the 12- and 36-match databases:

| Dataset | Path | Bytes | Matches / ledger | Integrity | FK violations | SHA-256 |
|---|---|---:|---:|---|---:|---|
| 12-match pilot | `C:\Users\Anjali\Projects\TACTIQ-pilots\wsl-2023-24-4b73468\pilot.sqlite3` | 37,535,744 | 12 / 12 | `ok` | 0 | `b517aa2af04f7d34d2b5da51865ded8968d51b8da1ae43fb83907e65347040bf` |
| 36-match intermediate | `C:\Users\Anjali\Projects\TACTIQ-pilots\wsl-2023-24-4b73468\databases\intermediate-36.sqlite3` | 115,064,832 | 36 / 36 | `ok` | 0 | `4746765da5000c95e00681ecd193065f6e87c7b1726d8338a21ed8fef8c1a8ef` |

`backend.tactiq_ingest.intermediate.preflight()` revalidated all 132 frozen fixture entries and all 264 pinned event/lineup fingerprints at revision `4b73468fc5b0f1950f9f66fada70ad3a4f9327cb`. Their validated files sum to 431,814,790 bytes. No source file was downloaded or changed. The broader `source` tree contains additional files and must not be confused with this 264-file season subset.

A point-in-time `Get-PSDrive C` observation reported 51,432,886,272 bytes free. This is available space at measurement time only. The prior capacity model remains a planning model:

| Component | Requirement | Evidence class |
|---|---:|---|
| Estimated final 132-match DB | 500,000,000 B | Allowance; linear extrapolation from 12/36 DBs is 412,893,184–421,904,384 B |
| Additional source staging copy | 431,814,790 B | Allowance equal to measured pinned source bytes |
| Backup | 500,000,000 B | Allowance, not a measured backup |
| Restore working copy | 500,000,000 B | Allowance, not a measured restore workspace |
| WAL/journal/log/report reserve | 100,000,000 B | Planning estimate; actual full-season peak is unknown |
| Safety reserve | 3,221,225,472 B | Existing 3 GiB operational preflight reserve |
| **Total planned space** | **5,253,040,262 B** | Conservative planning sum, not a measured run |

At the observed free-space point, the model leaves approximately 46,179,846,010 bytes after these allowances. Space appears adequate against this plan, but the result is conditional: actual 132-match DB growth, simultaneous copies, filesystem behavior, journal peak, and backup/restore footprint and duration have not been measured. Do not interpret this calculation as an authorized target or guarantee.

## Readiness gates

| Gate | Verdict | Evidence and conditions |
|---|---|---|
| A. Analytical correctness | **CONDITIONAL GO** | Existing 12/36 validation, M7 exact ten-route response equivalence, 9C exact overview/trends hashes, and four matching 9D response samples support current 36-match outputs. No 132-match reconciliation; upstream event completeness remains unknown. |
| B. Performance on 36 matches | **NO-GO** | Four unprofiled observations are 28.805–29.520 s. All exceed the previously proposed 15 s competition target. Two samples per route are not p95 evidence. |
| C. Scalability confidence for 132 | **NO-GO** | No 132-match DB or full-scope analytics run exists. Do not extrapolate the 36-match request times. |
| D. Storage and backup capacity | **CONDITIONAL GO for planning only** | 51.43 GB free against a 5.25 GB allowance model, but final DB, backup, restore, and peak temporary usage are estimates/unknown. Recheck immediately before any separately authorized operation. |
| E. Recovery readiness | **CONDITIONAL GO for 36-match mechanisms only** | Prior 36-match durable resume/crash and backup/restore evidence exists. No 132-match backup, restore, or full-scope interruption/recovery run exists. |
| F. Publication/licensing | **NO-GO** | Written clarification for redistribution, public deployment, commercial scouting, and attribution/logo requirements remains outstanding. No legal conclusion is made here. |
| G. Authorization for a 132-match import | **NO-GO** | No exact full-season DB target/permit is authorized; `FULL_SEASON_TARGETS` remains empty. This reassessment is not an import authorization. |

## Remaining blockers and recommended next milestone

Unknown or unproven items: actual 132-match DB size; peak import/analytics memory; backup and restore footprint and duration at full scope; full-season analytics latency; real-server concurrent request behavior; upstream completeness; and written publication/licensing clearance. The storage model is not a replacement for target-specific preflight, isolated capacity measurement, or explicit authorization.

Recommended next engineering task: a separately scoped 36-match CPU work investigation that profiles candidate row/JSON paths without a long benchmark, then prototypes only one measurable change against disposable data with complete before/after response equality and coverage/provenance tests. Keep full-season targets empty. Reassess the 15-second route target only through a documented product decision backed by repeatable unprofiled measurements, not by cProfile timing.

**Safety result:** no match import, database write, source modification/download, dependency installation, permit change, full-season target authorization, or Git push occurred. `.agents/` and `artifacts/` were left untouched.
