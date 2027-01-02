# TACTIQ Milestone 9A — Capacity Model and Benchmark Recovery

**Scope:** read-only capacity analysis and bounded endpoint diagnostics against the existing 36-match intermediate DB. No application code or benchmark harness was changed.

## Repository and safety state

At start: branch `main`, HEAD `6f20247bbdf31f9443029a72b3bbb1cdc9290ecb`, `origin/main` `54b5adad3745bf983045cd2053a85751e3025a98`, six local commits ahead, zero behind. The six commits were inspected and preserved. Pre-existing untracked `.agents/` and `artifacts/` were not touched. `FULL_SEASON_TARGETS` was verified as `()`.

Only database used: `C:\Users\Anjali\Projects\TACTIQ-pilots\wsl-2023-24-4b73468\databases\intermediate-36.sqlite3`, opened by every diagnostic with SQLite `mode=ro` and `PRAGMA query_only=ON`. Before diagnostics its size was 115,064,832 bytes and SHA-256 `4746765da5000c95e00681ecd193065f6e87c7b1726d8338a21ed8fef8c1a8ef`; read-only integrity check was `ok`, foreign-key violations 0, matches 36, ingestion ledger entries 36. No write occurred.

## Storage measurements and capacity model

Current read-only C: volume observation at the external pilot location: total 214,958,075,904 bytes, used 162,793,607,168 bytes, free 52,164,468,736 bytes (about 48.6 GiB free). Free space is a point-in-time observation, not authorization or proof that a future run fits.

Measured data:

| Item | Measured bytes | Method |
|---|---:|---|
| 12-match pilot SQLite DB | 37,535,744 | Existing file size |
| 36-match intermediate SQLite DB | 115,064,832 | Existing file size |
| 132-match validated event + lineup source cache | 431,814,790 | Sum of 264 validated JSON source files |
| Event files | 429,077,050 | Sum of 132 validated event JSON files |
| Lineup files | 2,737,740 | Sum of 132 validated lineup JSON files |
| Largest validated source file | 3,835,459 | Maximum byte size of the 264 files |

Database sizes per selected match: 3,127,979 bytes/match for the 12-match pilot and 3,196,245 bytes/match for the 36-match intermediate DB. Straight linear extensions to 132 are 412,893,184 and 421,904,384 bytes. These are estimates only: samples differ in match selection, data volume and possible SQLite page/index overhead. For planning, round the larger extension upward to a **500,000,000-byte database allowance** (about 1.16x the 36-match linear estimate). It is a conservative allowance, not a measured 132-match database size or a guarantee.

| Capacity component | Planning requirement | Basis / uncertainty | Available capacity | Decision |
|---|---:|---|---:|---|
| Final SQLite DB | 500,000,000 B | Rounded planning allowance from both 12/36 per-match observations; actual 132 DB UNKNOWN | 52,164,468,736 B | Space appears ample against this component only |
| Temporary ingestion/source staging | 431,814,790 B allowance | One additional full copy of the existing validated source cache; actual concurrent copies, canonicalization peaks and staging behavior UNKNOWN | Same volume | Allowance only; no staging was created |
| Backup | 500,000,000 B | Reserve equal to rounded DB allowance; actual backup size UNKNOWN until a real target exists | Same volume | Allowance only |
| Restore workspace | 500,000,000 B | Reserve a separate full DB-sized destination for a restore drill; actual UNKNOWN | Same volume | Allowance only |
| Journal, WAL/SHM, logs, reports | UNKNOWN; reserve 100,000,000 B for planning | No 132-run journal/log measurement; value is a planning reserve, not empirical | Same volume | Must measure/validate before run |
| Safety margin | 3,221,225,472 B (3 GiB) | Existing operational-preflight default reserve | Same volume | Keep intact |
| **Total with explicit planning allowances** | **5,253,040,262 B** (~4.89 GiB) | Sum above, with unknown components represented by conservative placeholders where stated | **52,164,468,736 B** | Current point-in-time headroom ~46.9 GiB; target-specific approval still required |

The full-season validated cache already exists and is included in the volume’s current used bytes; it is not added as new allocation in this incremental total. The temporary allowance is an additional full source-sized copy. If implementation retains multiple copies, builds whole-season canonical exports, uses rollback journals, or makes a backup and restore copy simultaneously, actual peak space can exceed this model. The 100 MB log/journal reserve and 500 MB DB/backup/restore allowances are planning assumptions, not guarantees. Recheck volume free space immediately before any separately authorized operation and establish exact per-process peak storage with a disposable representative run. No dummy files or databases were created.

## Existing benchmark harness review

`scripts/benchmark_operational.py` has no per-request progress output, writes its final JSON only after all work succeeds, and does not persist intermediate samples. For `--repeats 7`, it first reconstructs all 36 snapshots eight times (first plus seven repeats), then issues eight requests per each of ten routes (one first request plus seven measured requests), followed by eight light match-list requests at four workers. Thus one invocation may perform 80 route calls and 8 snapshot reconstructions before printing. It has no overall route timeout or progress log. A failure or very slow request hides all earlier completed timing results. Concurrency is only the final, lightweight list endpoint; it is not the cause of the sequential route phase, though prior M7B heavy-route experiments showed concurrency can amplify CPU contention.

The previous >10-minute run cannot be attributed to one endpoint because the harness did not emit incremental output. Existing M7B evidence shows overview/trends/facts are expensive, but does not prove which operation stalled in that incomplete invocation. The new diagnostics below isolate overview and trends individually.

## Bounded endpoint diagnostics

A temporary standalone script was created under ordinary Windows Temp, outside the repository. It used the existing project `.venv` (Python 3.12.10), SQLAlchemy `NullPool`, SQLite read-only URI and `PRAGMA query_only=ON`, one request, no warm-up, immediate before/after progress, wall/process CPU clocks, response status/size, and per-run JSON output. Each invocation was a separate sequential process. No request ran concurrently. The script printed a 60-second request-timeout setting; Starlette warned that `TestClient` ignores request timeout parameters, but both requests completed under 60 seconds. No diagnostic was stopped by timeout.

| Endpoint | Request | Wall | Process CPU | HTTP | Response | Result |
|---|---|---:|---:|---:|---:|---|
| Competition overview | `GET /api/v1/competition-intelligence/37?season_id=281` | 27,960.05 ms | 27,234.38 ms | 200 | 6,917 B | JSON valid; response identified competition 37, season 281 |
| Competition trends | `GET /api/v1/competition-intelligence/37/trends?season_id=281` | 28,617.54 ms | 27,890.62 ms | 200 | 58,661 B | JSON valid; response identified competition 37, season 281 |

One request per endpoint is diagnostic, not a statistically meaningful baseline; p50/p95 are not reported. Process CPU time was near wall time in both samples, consistent with CPU-heavy work during those requests. Results were written immediately to `C:\Users\Anjali\AppData\Local\Temp\TACTIQ-m9a-overview-result.json` and `...\TACTIQ-m9a-trends-result.json`. The temporary script remains outside the repository. Response checks establish successful shape/scope, not full byte-for-byte equivalence against a saved reference. Existing M7 evidence remains the exact ten-route JSON equivalence result.

No team scouting, opposition, team comparison, or snapshot diagnostic was run in this bounded retry. No concurrent diagnostic was run. Those measurements remain UNKNOWN here; M7B historical measurements remain separately documented and must not be confused with this run.

## Bottleneck interpretation

- M7 cProfile evidence found snapshot row materialization and UUID conversion significant. The EventLink optimization lowered UUID result-conversion calls, while 357,378 JSON decodes remained in the profile.
- The new overview/trends samples spent about 97% of wall time in process CPU. This supports CPU-heavy snapshot materialization/JSON decoding/per-match calculation as a large part of these two requests; the diagnostic does not divide time among those internal functions.
- `competition_service.facts()` reconstructs in five-match batches and calculates team, player, shot and pass analytics before summary/pagination. M7B observed approximately 29.35 seconds for one direct facts call on this same DB.
- The harness itself adds large repeated work and suppresses progress/results until the end. This directly explains why it is difficult to diagnose an overlong run, but not which stage caused the >10-minute elapsed time.
- Prior M7B four-worker overview requests were much slower than sequential requests. This supports concurrency amplification as a risk, but the M9A diagnostics were sequential and cannot establish external-server contention behavior.
- SQLAlchemy connection/session overhead is included in request timing but not isolated; its share is UNKNOWN. Physical disk activity/cache coldness are also UNKNOWN.

No application optimization was made. Current evidence does not justify a global cache, new concurrency limits, or architectural change; correctness, invalidation and real ASGI load effects need focused tests first.

## Remaining unknowns and future conditions

- Actual 132-match database, backup, restore destination, journal/WAL peak and log sizes.
- True peak RSS and physical disk I/O under import and representative heavy API load.
- Full-season import time, restart time, full-scope analytics, sequential p50/p95 after multiple controlled repetitions, and external ASGI concurrency behavior.
- The project has a 36-match validated DB and a verified 132-match source cache only; no full-season DB exists.
- Upstream event completeness is unknown. StatsBomb redistribution, public deployment, commercial scouting and attribution/logo requirements remain subject to written clarification.

Before a future separately authorized validation, review/approve an exact external path and scope permit; do not enable full-season targets without that authorization. Run a disposable 36/representative-scope capacity and recovery drill; measure backup/restore and temporary footprints; bound logs and progress; establish repeated per-endpoint baselines and response equivalence; test heavy concurrency with a real ASGI server; recheck protected hashes and source fingerprints. Do not extrapolate M7/M9A measurements into a 132-match performance guarantee.

**Safety result:** no 132-match database or import, no permit activation, no writes to existing databases, no source changes/downloads, no dependencies installed, and no Git push occurred.
