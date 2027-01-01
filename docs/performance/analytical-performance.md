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
