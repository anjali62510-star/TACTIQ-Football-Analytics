# Analytical Performance and Scalability — Milestone 7

**Verdict: PARTIAL.** A profiled SQLite snapshot-conversion optimization is implemented and preserves all measured API responses. However, the repeated end-to-end benchmark varied sharply across runs: snapshot and some competition latencies regressed in the latest five-repeat run despite a faster isolated profile and one earlier faster run. The proposed competition p95 target was not met consistently. This is not a 132-match scalability result.

## Scope and safety

- Database used: `C:\Users\Anjali\Projects\TACTIQ-pilots\wsl-2023-24-4b73468\databases\intermediate-36.sqlite3` (115,064,832 bytes).
- Every benchmark/test connection to this file used SQLite `mode=ro` and `PRAGMA query_only=ON`; the pre-existing read-only verifier also checked its identity and integrity.
- No production, development, 12-match pilot, 36-match intermediate database, manifest, or source-cache writes/downloads occurred.
- All 264 event/lineup files for the frozen 132 fixture catalog still match their pinned fingerprints. The 132-match manifest was not changed.
- `FULL_SEASON_TARGETS` remains empty; no full-season permit, database, or import was created.
- Frontend application source and styling were not changed.

## Environment and methodology

Windows 11 build 26300, Python 3.12.10, SQLite 3.49.1, 36-match database. API benchmarks use `scripts/benchmark_operational.py`, five timed warm-ish repeats per route plus one first request, four concurrent read workers, and a new SQLAlchemy session for each full snapshot reconstruction. Browser measurements use `frontend/scripts/benchmark-ui.mjs`, Playwright/Edge at 1440x1000, five dashboard/filter cycles, real API data, and no forced browser/OS cache clear.

The benchmark's first request is not a guaranteed cold-cache measurement. The reported p50/p95 are over five warm samples; p95 uses the nearest-rank maximum. A separate five-repeat run later in the same session produced much slower competition and snapshot samples, so the table below reports the complete captured run and the variability is disclosed rather than averaged away. Process working set is the high-water mark for the benchmark process. Response size is the API body byte count.

A pre-change copy of all ten complete API response bodies was captured from the real read-only database to a temp file outside the repository. After the optimization, the same ten route responses were re-requested and compared as parsed JSON values; all were exactly equal.

## Profiling findings

`cProfile` of `_load_snapshots()` over 36 matches (read-only DB):

| Profile | Before | After |
|---|---:|---:|
| Total profiled elapsed | 29.620 s | 25.805 s |
| Function calls | 13,925,672 | 11,289,452 |
| SQLAlchemy UUID result conversions | 578,948 | 173,456 |
| SQL result iteration cumulative | 23.887 s | 18.224 s |
| JSON deserializations | 357,378 | 357,378 |

Profiling overhead is substantial; these are comparative profile runs, not request-latency targets. The loader issues 11 batched statements for one 36-match call. There is no per-match N+1 query in `_load_snapshots`; `competition_service.facts()` calls the loader in eight five-match batches, accounting for 91 statements during the profiled competition facts path including its initial scope query. The largest conversion hotspot was the 202,746 event-link rows, each carrying two UUID columns. Other significant costs remain JSON parsing, event/player metric work, and repeated per-match analytics construction.

A focused read-only EventLink prototype returned 202,746 rows: typed SQLAlchemy reads took 4.62 s and 4.69 s; untyped text reads took 1.91 s and 2.10 s before UUID string normalization. This supports the targeted optimization and is not, by itself, an end-to-end result.

## Optimization implemented

For SQLite only, snapshot loading now reads the four EventLink columns with an untyped SQLAlchemy `text()` query. SQLite stores these UUIDs compactly; the loader restores the exact lowercase, hyphenated UUID string form previously returned by SQLAlchemy's typed UUID processor. Other dialects continue using the original typed SQLAlchemy select. No global cache, cache invalidation, analytics formula, denominator, evidence rule, or API schema changed.

A ten-match competition batch experiment was also profiled and tested for output equality. It was reverted because end-to-end timings did not give a reliable gain and it increased the working set of simultaneously held snapshots. The shipped change is only the profiled SQLite EventLink conversion path.

## Before/after API measurements

The “after” values below are the complete JSON captured by the final five-repeat benchmark run. Improvement is calculated from warm p50 as `(before - after) / before`. Negative values mean the after run was slower. “First request” is included for cold/warm context but is not guaranteed cold. `Equivalent` means complete endpoint JSON matched the pre-change capture exactly.

| Operation | Before first ms | Before p50 ms | After first ms | After p50 ms | Change | After p95 ms | Response bytes | Equivalent |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| Match metrics | 178 | 178 | 447 | 598 | -236% | 718 | 61,169 | Yes |
| Competition overview | 8,603 | 8,750 | 27,862 | 27,710 | -217% | 28,332 | 6,917 | Yes |
| Competition trends | 16,229 | 16,665 | 27,604 | 28,104 | -69% | 28,692 | 58,661 | Yes |
| Team leaderboard | 17,143 | 16,210 | 6,059 | 6,225 | +62% | 6,618 | 15,934 | Yes |
| Player leaderboard | 20,359 | 17,263 | 6,122 | 6,164 | +64% | 6,176 | 59,006 | Yes |
| Team scouting | 2,498 | 2,514 | 1,016 | 988 | +61% | 1,031 | 44,253 | Yes |
| Player scouting | 370 | 387 | 156 | 174 | +55% | 188 | 5,246 | Yes |
| Opposition analysis | 3,152 | 2,967 | 1,220 | 1,230 | +59% | 1,280 | 109,397 | Yes |
| Team comparison | 2,895 | 5,130 | 1,726 | 1,726 | +66% | 1,815 | 8,042 | Yes |
| Player comparison | 3,269 | 4,986 | 941 | 900 | +82% | 925 | 7,046 | Yes |
| Reconstruct all 36 snapshots | 6,898 | 6,823 | 4,564 | 21,075 | -209% | 21,470 | n/a | Yes |

Response sizes are unchanged from the baseline benchmark. A prior five-repeat post-change run, before the machine slowed, measured snapshot reconstruction p50 4.535 s, competition overview p50 6.068 s, and trends p50 6.004 s. The later run above produced 21.075 s snapshot p50 and 27.710/28.104 s overview/trends p50. This spread is too large for a stable performance claim and means the proposed competition p95 budget (15 s) was not met consistently. The isolated profile and the earlier run show a real opportunity, while the later run shows end-to-end reliability remains unresolved.

## Browser measurements

Five-repeat baseline: dashboard p50 94.89 ms, p95 2,838.37 ms; filter completion p50 236.97 ms, p95 324.54 ms. Final five-repeat run: dashboard p50 59.49 ms, p95 1,059.20 ms; filter completion p50 135.87 ms, p95 237.52 ms. Unfiltered response was 2,125 bytes, competition-only 2,123 bytes, and competition+season 2,122 bytes. Page errors were zero. The UI code was not modified; these differences are measurements only and are not attributed to the backend EventLink optimization.

## Memory, response sizes, and targets

Baseline peak working set was 572,502,016 bytes; the final captured run was 572,694,528 bytes, effectively unchanged within measurement conditions and below the proposed 1.5 GiB threshold. Largest measured API response was 109,397 bytes, below the proposed 1 MiB budget. Match metrics, standard scouting/comparisons, and dashboard/filter samples met their proposed thresholds in the final captured run. Competition overview/trends p95 exceeded 15 s in that run. These are 36-match-only observations, not guarantees.

## Analytical equivalence and cache behavior

All ten complete API JSON bodies matched baseline exactly: match metrics, competition overview, trends, team/player leaderboards, team/player scouting, opposition analysis, and team/player comparisons. This comparison includes metric values, IDs, selected scope, coverage, missing values, evidence references, provenance and confidence fields returned by those routes. The new unit test covers compact, uppercase, and already hyphenated UUID formats plus the real SQLite snapshot EventLink path.

No global cache was introduced. Existing request-local caching and write invalidation remain unchanged. Source eligibility, `events_usable`, exposure, confirmed appearance logic, missing/unknown distinctions and deterministic evidence lineage were not changed.

## Tests and integrity

- Complete backend regression: 251 passed, 2 skipped.
- Focused snapshot optimization and competition tests: 6 passed.
- Frontend unit tests: 41 passed.
- TypeScript check and production build: passed.
- Complete Playwright suite: 9 passed.
- Frozen source preflight: 132 fixtures, 264/264 files fingerprint-verified; zero invalid files.
- Original pilot: 12 match rows, 44,056 events, 12 ledger rows, SQLite integrity `ok`, zero FK violations.
- Intermediate pilot: 36 match rows, 36 ledger rows, SQLite integrity `ok`, zero FK violations.
- Production, development, 12-match pilot, and 36-match DB hashes equal the existing verified baselines; source cache unchanged.
- `git diff --check`: passed. No 132-match DB/import or full-season authorization was created.

## Remaining bottlenecks and limitations

- Competition overview and trends reconstruct and calculate many match facts each request. End-to-end latency is highly variable, with the latest five-sample p95 over the proposed budget.
- Snapshot row materialization and JSON decoding remain significant. EventLink UUID conversion was improved, but most event/attribute JSON parsing and per-match metric computation still remain.
- No N+1 query was found in snapshot loading; competition facts still make multiple bounded batch calls.
- Memory was not materially improved. No frontend optimization was justified by this backend change.
- Upstream event completeness remains unknown. No 132-match import, storage growth, concurrency, recovery, or analytics behavior was tested.

**Readiness: PARTIAL.** Keep the optimization because its targeted profile and exact-equivalence evidence are positive, but do not claim a consistent end-to-end speedup or full-season scalability. Further profiling should isolate machine-load variability and profile competition metric construction before additional changes. Do not begin a 132-match import or enable a full-season permit as part of this milestone.

## Milestone 7B — Performance stability investigation

**Verdict: PARTIAL.** The slow path is measurably CPU-bound and concurrency multiplies the cost of recomputing the same 36-match competition overview. The large spread between separate runs is real, but host-level attribution remains incomplete: Windows performance counters were unavailable, process enumeration failed, and the benchmark does not control OS cache state. No further application optimization was justified by this investigation. The SQLite EventLink optimization from Milestone 7 remains unchanged.

### Scope and safety

All measurements used the existing 36-match WSL 2023/24 database at `C:\Users\Anjali\Projects\TACTIQ-pilots\wsl-2023-24-4b73468\databases\intermediate-36.sqlite3`. Every measured SQLite connection used `mode=ro` and `PRAGMA query_only=ON`. Its SHA-256 remained `4746765da5000c95e00681ecd193065f6e87c7b1726d8338a21ed8fef8c1a8ef` (115,064,832 bytes). Read-only integrity check returned `ok`, with zero foreign-key violations, 36 match rows, and 36 ingestion ledger rows.

The frozen source preflight rechecked competition 37, season 281, revision `4b73468fc5b0f1950f9f66fada70ad3a4f9327cb`: all 132 manifest matches and 264/264 event and lineup fingerprints validated; the selected scope remained 36 matches. No source bytes were downloaded or changed. Protected database hashes still match their baselines:

| Database | SHA-256 |
|---|---|
| Production `data/tactiq.sqlite3` | `8a0ad2f067e0865bb3b379f6e6877024b4ccbd878f2e45ed574b1ab4ea7342d6` |
| Development `tactiq-dev.db` | `480ed502be46cdb6e40b6194fe329f71af718d918594b775658a1399fc936ea5` |
| Original 12-match pilot `pilot.sqlite3` | `b517aa2af04f7d34d2b5da51865ded8968d51b8da1ae43fb83907e65347040bf` |
| Intermediate 36-match pilot | `4746765da5000c95e00681ecd193065f6e87c7b1726d8338a21ed8fef8c1a8ef` |

No 132-match database, authorization, or import was created.

### Environment and benchmark conditions

Environment: Windows 11 build `10.0.26300`, Python 3.12.10, SQLite 3.49.1, 36-match SQLite file. The standard harness `scripts/benchmark_operational.py` opens the database through a read-only URI, uses SQLAlchemy `NullPool`, creates a new session for each snapshot reconstruction, and leaves the Windows filesystem cache uncontrolled. Its “first” request is not a guaranteed cold request. The harness reports p95 using nearest rank; with seven observations p95 is the maximum observation.

A complete seven-repeat run of the standard harness took 279.16 seconds. Its seven warm snapshot reconstructions were 4,817.68, 4,524.17, 4,679.94, 4,491.52, 4,354.75, 4,470.05, and 4,382.79 ms (median 4,491.52 ms; range 4,354.75–4,817.68 ms; p95 4,817.68 ms, n=7). The harness's four-worker light match-list check made eight requests: p50 28.03 ms, p95 31.41 ms (n=8). The benchmark process peak working set was 572,506,112 bytes. During the full run, native Windows APIs sampled system CPU busy time at 14.7% aggregate and memory load at 63–68%, with at least 5,115.9 MiB available RAM. These whole-run samples do not show sustained system-wide CPU or memory exhaustion.

A second full standard-harness attempt ran for more than ten minutes and was stopped before completion. It produced no complete result set and is excluded from latency comparisons. This is evidence of poor benchmark turnaround under that run, not an endpoint measurement.

### Focused operation measurements

A separate seven-sample sequential pass used the exact 36-match database and created a fresh SQLAlchemy session per operation. The snapshot, `facts()`, overview, and trends values below are wall time. p95 is nearest-rank and therefore equals the maximum with n=7.

| Operation | n | Median | Min | Max / p95 | Response bytes |
|---|---:|---:|---:|---:|---:|
| `load_snapshots` (all 36) | 7 | 21,008.22 ms | 13,089.22 ms | 24,202.37 ms | n/a |
| `competition_service.facts()` | 7 | 27,539.54 ms | 26,807.42 ms | 28,999.48 ms | n/a |
| Competition overview, per-request TestClient | 7 | 27,944.32 ms | 6,622.52 ms | 28,361.67 ms | 6,917 |
| Competition trends, per-request TestClient | 7 | 28,010.16 ms | 24,709.93 ms | 28,798.64 ms | 58,661 |

The per-request TestClient route numbers include creating and entering a new TestClient inside every timed sample, unlike the standard harness, which reuses one client. They must not be compared as pure endpoint latency. Their discrepancy exposed a benchmark-harness condition that had not been held constant.

A comparable focused API measurement then reused one TestClient for both sequential and concurrent cases. Seven sequential overview requests took 42.53 seconds total, consumed 42.02 seconds of Python-process CPU, and made 522,635,733 logical process-read bytes with zero writes. Latency was median 6,006.80 ms, min 5,823.14 ms, max/p95 6,450.37 ms (n=7); each response was 6,917 bytes.

Seven requests through the same shared TestClient with four worker threads all returned HTTP 200. The batch took 108.34 seconds, consumed 150.31 seconds of process CPU, and made 522,635,733 logical process-read bytes with zero writes. Per-request latency was median 70,940.95 ms, min 35,273.04 ms, max/p95 74,078.86 ms (n=7). The first four requests took 70.33–74.08 seconds; the second wave of three took 35.27–37.28 seconds. The same seven response bodies were 6,917 bytes each. This is an in-process TestClient concurrency measurement, not an external-server load test.

The concurrent batch took 2.55 times the sequential batch wall time and 3.58 times its process CPU for the same request count and logical read volume. Per-request p50 was 11.81 times the sequential p50. This is direct evidence that overlapping competition requests contend while independently repeating expensive analytics work. It does not isolate GIL effects or physical storage wait. A prior four-request experiment that created a separate TestClient in every worker measured 70–72 seconds per response, but the shared-client seven-sample result above is the comparison to retain.

A direct call to `competition_service.facts()` (outside TestClient) took 29,347.99 ms and consumed 28,875 ms of process CPU (CPU/wall ratio 0.984). Windows `GetProcessIoCounters` reported 74,655,252 logical read bytes and zero write bytes. This independently demonstrates a CPU-bound sequential `facts()` run. Process read bytes are logical I/O requests; they do not prove physical disk reads.

### Profiling and root causes

The Milestone 7 cProfile comparison applies to this same code and dataset. After the retained SQLite EventLink change, profiled snapshot loading took 25.805 seconds versus 29.620 seconds before; function calls fell from 13,925,672 to 11,289,452, SQLAlchemy UUID result conversions from 578,948 to 173,456, and SQL result-iteration cumulative time from 23.887 to 18.224 seconds. JSON deserializations remained 357,378. The focused loader uses 11 batched statements per 36-match reconstruction. `competition_service.facts()` processes the 36 IDs in eight batches of five and accounted for 91 statements including its scope query in the existing profile. No per-match N+1 loader query was identified.

Evidence supports these causes:

1. Snapshot row materialization, JSON decoding, and per-match metric construction are substantial CPU work. A slow direct facts run used nearly one CPU second per wall second.
2. Competition overview and trends rebuild the selected match facts on every request. Under four-way overlap, seven identical overview requests did the same database reads but used substantially more process CPU and wall time than sequential requests.
3. Measurements depend strongly on execution condition. A full harness run had snapshot p50 4.49 seconds, while a later focused pass measured 21.01 seconds. Re-entering TestClient per sample added a separate harness cost; reusing the client reduced sequential route p50 to 6.01 seconds. The second full harness attempt also failed to complete in a reasonable interval.
4. `NullPool` means each request or reconstruction obtains a new SQLite connection and its SQLite page cache is not reused across those connections. The Windows filesystem cache was not reset or directly observed, so cache warmth cannot explain or rule out the run-to-run spread. SQLAlchemy session creation is included in measured request timings, but its component cost was not isolated; the multi-second CPU and data work dominate the observed slow cases.
5. System-wide CPU counters via `GetSystemTimes` worked for one full run, but PowerShell performance counters returned Windows error `c0000bb8`. `tasklist` failed with an account error. There is no reliable background-process inventory or device-level disk-activity sample in this environment. Therefore no particular external process, physical disk bottleneck, or memory-pressure event is claimed as the cause.

### Optimization and equivalence

No new source, API, analytics, or cache code was changed in Milestone 7B. The existing SQLite-only EventLink optimization is retained: it reduces typed UUID conversion while restoring the exact SQLAlchemy UUID string form; other dialects keep the typed path. No global or unbounded cache was added. There was no code change requiring a new before/after API equivalence run. Milestone 7's recorded complete JSON equality across all ten API routes remains the applicable equivalence evidence. Metric formulas, `events_usable`, coverage, appearances, exposure, provenance, null handling, and invalidation behavior remain unchanged.

No further optimization is justified from these data alone. A process-wide competition-facts cache could become stale without a proven invalidation key; changing concurrency limits would alter serving behavior without a representative external-server load test. Re-profile isolated parsing and metric stages and instrument a real ASGI server before selecting either approach.

### Tests and final status

- Frontend unit tests: 41 passed.
- Direct no-emit TypeScript checks for application and Vite config: passed.
- Production frontend build: passed.
- Complete Playwright suite: 9 passed.
- Backend pytest suites: **NOT RUN**. The project `.venv` runs Python 3.12.10 and has FastAPI, HTTPX, SQLAlchemy, Alembic, Pydantic, and Starlette available, but pytest is absent; `python -B -m pytest -q` exits with `No module named pytest`. Test collection did not start: 0 passed, 0 failed, 0 skipped; test execution time is not applicable.
- System Python 3.12.10 has neither pytest nor the backend runtime dependencies. `py -0p` reports no registered Python installations, and no separate backend or repository test environment was found. No packages were installed and no environment was changed.
- Read-only source preflight: 132 catalog entries and 264/264 fingerprints verified; selected scope 36.
- Read-only database integrity: production, development, pilot, and intermediate DB hashes match their baselines; intermediate integrity `ok`, zero FK violations, 36 matches and ledger rows.
- No new application optimization or test file was made; only this documentation was updated. No full-season import, push, database write, source write, or full-season authorization occurred.

**Readiness remains PARTIAL.** The investigation confirms CPU-heavy fact construction and severe latency amplification under in-process concurrent competition requests. It does not establish the host-level cause of the full-run variability or production-server behavior. Backend regression execution remains blocked until an already-approved environment with pytest is available.
