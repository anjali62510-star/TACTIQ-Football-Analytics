# TACTIQ Milestone 9C — Profiling Harness and Safe Reuse Investigation

**Verdict: profiling harness improved; no analytics cache or application optimization justified.** The two endpoints each calculate competition facts once. The measured work is dominated by loading/materializing snapshots and per-match analytics. Reusing facts between separate requests would require process-wide caching, which is out of scope and has unproven invalidation semantics.

## Repository and scope

- Starting branch `main`, HEAD `27223f7126ba12f2b2f9d1b70ce2714cf467fc184`, upstream `origin/main`; eight commits ahead, zero behind. Tracked tree was clean. Existing untracked `.agents/` and `artifacts/` were preserved.
- Reviewed the M9B profiling report, analytical performance report, M9A capacity/recovery report, M8 readiness assessment, competition services/routes, `analytics_service._load_snapshots()`, and `snapshot_scope.py`.
- No application analytics, route, API, schema, DB, source-cache, permit, or allowlist code was changed. `FULL_SEASON_TARGETS` remains `()`.
- One specific profiling script was added: `scripts/profile_competition_request.py`.
- Diagnostic JSON and logs were written outside the repository under `C:\Users\Anjali\OneDrive\Documents\ChatGPT\taqtic\TACTIQ-m9c-output\`.

## Harness behavior

The script runs one endpoint in an isolated worker process. It accepts only the exact existing 36-match intermediate database and its expected SHA-256. SQLite opens with `mode=ro`; each connection sets and verifies `PRAGMA query_only=ON`. Its parent enforces a hard timeout by terminating the worker. The output directory must resolve outside the repository.

The two commands used were:

```powershell
.\.venv\Scripts\python.exe -B scripts\profile_competition_request.py C:\Users\Anjali\Projects\TACTIQ-pilots\wsl-2023-24-4b73468\databases\intermediate-36.sqlite3 overview --timeout 120 --output-dir C:\Users\Anjali\OneDrive\Documents\ChatGPT\taqtic\TACTIQ-m9c-output
.\.venv\Scripts\python.exe -B scripts\profile_competition_request.py C:\Users\Anjali\Projects\TACTIQ-pilots\wsl-2023-24-4b73468\databases\intermediate-36.sqlite3 trends --timeout 120 --output-dir C:\Users\Anjali\OneDrive\Documents\ChatGPT\taqtic\TACTIQ-m9c-output
```

The TestClient and app lifespan are entered before profiling and timing. The timed/profiled interval wraps only `client.get(...)`; client and application shutdown occur after it. Each run records request wall time, process CPU time, HTTP status, response size and hash, SQL statement count and cursor execution duration, facts/snapshot-loader stage durations, cProfile call count, and top 30 cumulative/self-time rows. The worker emits progress before and after fact construction and each snapshot batch. cProfile still adds substantial overhead; these numbers are profiling observations and must not be represented as unprofiled endpoint latency.

## Environment and database identity

- Windows 11, project `.venv`, Python 3.12.10; one request per process, sequential, no warm-up and no concurrency.
- Database: `C:\Users\Anjali\Projects\TACTIQ-pilots\wsl-2023-24-4b73468\databases\intermediate-36.sqlite3`.
- SHA-256 before and after both completed requests: `4746765da5000c95e00681ecd193065f6e87c7b1726d8338a21ed8fef8c1a8ef`.
- This is the existing 36-match database. No database was created or written. No source file was opened for mutation or changed.

## Bounded request profiles

Each endpoint was run once. Results are separate observations, not a repeatability distribution. Wall and CPU include the HTTP request dispatch but exclude TestClient startup/shutdown. The cProfile values include profiler overhead.

| Endpoint | Request | HTTP | Bytes | Response SHA-256 | Request wall / CPU | cProfile calls | Cursor execute time | `facts()` | Snapshot loader |
|---|---|---:|---:|---|---:|---:|---:|---:|---:|
| Overview | `GET /api/v1/competition-intelligence/37?season_id=281` | 200 | 6,917 | `451ad17687196d7a6d29d5d81de2c623fd1a7d0325ca4fbd5e7f045a6d84c650` | 60.786 / 60.172 s | 30,379,961 | 0.122 s / 92 statements | 60.687 s, 1 call | 36.451 s, 8 batches |
| Trends | `GET /api/v1/competition-intelligence/37/trends?season_id=281` | 200 | 58,661 | `5e4d152f25d2d8d5dd37a319f0511fe84dc92520f67051b7743ee18bd4349b8a` | 61.658 / 61.078 s | 30,374,309 | 0.124 s / 91 statements | 61.571 s, 1 call | 36.798 s, 8 batches |

Both response hashes match the saved M9B response hashes byte-for-byte. This confirms these runs produced the same serialized response bodies as the recorded baseline for these two requests. It does not establish equivalence for other routes or other database states.

### Leading profile costs

The leading cProfile cumulative rows are the request dispatch and event-loop path, because that call contains the endpoint. The measured endpoint function itself is reached once. These cumulative values are nested and must not be summed.

| Operation | Overview evidence | Trends evidence |
|---|---|---|
| Snapshot loader | 8 calls; 36.451 s cumulative wrapper time; 4.942 s self in cProfile | 8 calls; 36.798 s cumulative wrapper time; 4.996 s self in cProfile |
| SQL result materialization | `Result.iterrows`: 380,482 calls, 24.928 s cumulative; `sqlite3.Cursor.fetchone`: 379,193 calls, 4.903 s self | `Result.iterrows`: 380,482 calls, 25.066 s cumulative; `sqlite3.Cursor.fetchone`: 379,193 calls, 4.928 s self |
| JSON decode | `json.loads`: 357,378 calls, 9.521 s cumulative; `raw_decode`: 4.259 s self | `json.loads`: 357,378 calls, 9.5 s cumulative; `raw_decode`: 4.357 s self |
| Per-match team analytics | `calculate_team_metrics`: 108 calls, 10.424 s cumulative | `calculate_team_metrics`: 108 calls, 10.825 s cumulative |
| Per-match player analytics | `calculate_player_metrics`: 36 calls, 9.739 s cumulative | `calculate_player_metrics`: 36 calls, 9.962 s cumulative |
| UUID handling | `_sqlite_uuid_text`: 405,492 calls, 2.065 s cumulative; UUID initialization 173,456 calls, 2.572 s cumulative | `_sqlite_uuid_text`: 405,492 calls, 2.050 s cumulative; UUID initialization 173,456 calls, 2.585 s cumulative |
| Cursor statement execution | 92 statements, 0.122 s accumulated | 91 statements, 0.124 s accumulated |

SQL execute duration excludes fetching, SQLAlchemy row conversion, JSON decoding, and downstream metric work. `Result.iterrows`, fetch calls, `json.loads`, UUID conversion, metric construction, and cursor execute calls overlap hierarchically; their timing figures are not additive.

## Request-local reuse decision

`competition_service.overview()` calls `facts()` once and aggregates that returned list. `trend_report()` also calls `facts()` once and derives its trend report. Each request therefore constructs its own facts once; these routes do not call `facts()` twice or request the same snapshot twice within that facts pass. The request-local snapshot scope does not currently reduce these eight distinct five-match batches.

`snapshot_scope.py` provides a bounded ContextVar scope with thread-owner checking. Snapshot entries are keyed by `(session, transaction, match_id)`; derived values use `(id(doc), complete, name)`. It clears on flush, commit, rollback, and ORM writes. The scope is established by decorated service functions and is discarded at request exit. No existing competition-facts value is shared between these overview and trends requests.

For a future request-local facts cache to be correct, its key/lifetime would have to include at least the exact Session and transaction, competition ID, optional season ID, selected and ordered match IDs, and any source/coverage/provenance state that can affect facts. It must not outlive the transaction or request; writes, rollback, commit, and invalidation must clear it. Consumers must not mutate cached facts. Concurrent requests need independent scopes. The present endpoints have no second in-request consumer, so these requirements would add complexity without a demonstrated cache hit. Reusing results across HTTP requests would be process-wide caching and is not justified or implemented.

## Correctness and optimization candidates

No formulas, ranking, match-selection, `events_usable`, coverage, confidence, evidence lineage, provenance, null handling, or API schemas changed. The only reuse finding is that a future combined endpoint or orchestration path could benefit if it demonstrably requests identical facts more than once under one transaction. That duplication does not exist in the inspected route paths.

If a later change introduces reuse, first add an explicit repeated-facts request-local test with mutation/rollback and concurrent-scope cases, then compare complete response bytes or parsed JSON across overview and trends. Assertions should cover schemas, all metric values and rankings, selected match IDs, coverage/confidence, evidence IDs/provenance, and null-versus-zero behavior. Run the existing competition and snapshot scope suites plus full backend tests in an approved environment.

## Tests and checks

- `python -B -m unittest tests.test_competition tests.test_snapshot_optimization tests.test_multimatch_scalability -v` — **12 passed**, 0 failed/errors/skipped; 14.198 seconds; exit code 0.
- Both isolated profiler workers — exit code 0; HTTP 200; response body hashes match M9B.
- `git diff --cached --check` passed; the staged diff contained only this report and was reviewed.
- Frontend tests and build were not run: no frontend files changed.
- The complete backend suite was not run in this milestone; the focused suites cover the affected competition and request-local snapshot behavior.

## Limitations and remaining blockers

- Each route has one profiled observation only. No p50/p95 or repeatability claim is supported.
- cProfile makes the requests substantially slower than prior unprofiled observations. The ~61-second values here are profiled request times, not production latency.
- The TestClient request includes in-process ASGI scheduling and is not a live-server benchmark.
- CPU profiles do not isolate system background load, physical storage latency, or cache temperature.
- These 36-match observations do not prove 132-match capacity or performance.
- No application cache optimization was implemented because there is no repeated request-local facts computation to reuse safely.
- No full-season import, permit activation, source modification, database write, dependency installation, or Git push occurred.
