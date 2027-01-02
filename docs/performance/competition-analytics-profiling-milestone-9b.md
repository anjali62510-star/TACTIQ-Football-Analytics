# TACTIQ Milestone 9B — Competition Analytics Deep Profiling

**Verdict: profiling identifies repeatable internal work, but does not justify or implement an optimization in this milestone.** Both routes rebuild facts for the same 36 selected matches. Snapshot loading/result materialization and the 36 per-match analytics calls are the dominant application work. SQL statement execution itself is a small measured component. The saved cProfile wall totals are contaminated by TestClient/AnyIO event-loop teardown and must not be read as endpoint-only latency.

## Environment, identity, and method

- Windows 11 build 10.0.26300, project `.venv`, Python 3.12.10, SQLite 3.49.1.
- Existing 36-match database: `C:\Users\Anjali\Projects\TACTIQ-pilots\wsl-2023-24-4b73468\databases\intermediate-36.sqlite3`, 115,064,832 bytes, SHA-256 `4746765da5000c95e00681ecd193065f6e87c7b1726d8338a21ed8fef8c1a8ef`.
- Read-only SQLite URI (`mode=ro`) with `PRAGMA query_only=ON`; integrity `ok`, zero foreign-key violations, 36 matches and 36 ledger rows.
- `FULL_SEASON_TARGETS=()`; no write or import.
- Each route was profiled separately, one HTTP request per process, no concurrent workers. cProfile wrapped a Starlette `TestClient` request. Results were persisted in temporary profile JSON outside the repository.
- Overview response: HTTP 200, 6,917 bytes, SHA-256 `451ad17687196d7a6d29d5d81de2c623fd1a7d0325ca4fbd5e7f045a6d84c650`.
- Trends response: HTTP 200, 58,661 bytes, SHA-256 `5e4d152f25d2d8d5dd37a319f0511fe84dc92520f67051b7743ee18bd4349b8a`.

The profile methodology and saved artifacts were the existing M9B one-request runs. The overview profile recorded 30,350,731 calls (30,348,335 primitive) and 63.358 s cProfile elapsed. Trends recorded 30,345,222 calls (30,342,836 primitive) and 62.891 s cProfile elapsed. The TestClient/AnyIO event-loop close/join path accounts for approximately 63.35 s of the overview cumulative profile and 62.88 s of trends. This conflicts with unprofiled M9A route observations near 28 s, demonstrating profiler/harness teardown distortion. Therefore the absolute profile elapsed is not endpoint latency. The relative internal function/call counts are still useful, with normal profiler overhead caveats.

## Overview profile

Request: `GET /api/v1/competition-intelligence/37?season_id=281`
SQLAlchemy statements: 92. Accumulated `before_cursor_execute` to `after_cursor_execute` duration: 0.126060 s. This measures cursor execute calls, not all result fetching/materialization. Response: HTTP 200, 6,917 bytes.

### Top 30 by cumulative time

`Cumulative` is pstats cumulative seconds. `Calls` is pstats call count (recursive/primitive form when shown). The leading TestClient/AnyIO rows are lifecycle/harness time, not application route work.

| # | Calls | Cumulative s | Function |
|---:|---:|---:|---|
| 1 | 316/313 | 63.356 | `builtins.next` |
| 2 | 8/7 | 63.353 | `contextlib.__exit__` |
| 3 | 3 | 63.348 | `contextlib.close` |
| 4 | 6/5 | 63.348 | `contextlib.__exit__` |
| 5 | 1 | 63.348 | `starlette.testclient.TestClient.__exit__` |
| 6 | 2 | 63.348 | `anyio.from_thread.start_blocking_portal` |
| 7 | 80/26 | 63.348 | `_thread.lock.acquire` |
| 8 | 1 | 63.347 | `threading.Thread.join` |
| 9 | 1 | 63.347 | `threading.Thread._wait_for_tstate_lock` |
| 10 | 2/1 | 63.346 | `threading.Thread._bootstrap` |
| 11 | 2/1 | 63.346 | `threading.Thread._bootstrap_inner` |
| 12 | 1 | 63.346 | `threading.Thread.run` |
| 13 | 1 | 63.346 | `anyio.from_thread.run_blocking_portal` |
| 14 | 66 | 63.288 | `asyncio.BaseEventLoop._run_once` |
| 15 | 110/102 | 63.281 | `contextvars.Context.run` |
| 16 | 1 | 63.247 | `anyio._core._eventloop.run` |
| 17 | 1 | 63.226 | `anyio` asyncio backend `run` |
| 18 | 1 | 63.224 | `asyncio.Runner.__exit__` |
| 19 | 3 | 63.224 | `BaseEventLoop.run_until_complete` |
| 20 | 3 | 63.223 | Windows event loop `run_forever` |
| 21 | 3 | 63.222 | Windows event loop `cancel` |
| 22 | 3 | 63.222 | Windows event loop `_cancel_overlapped` |
| 23 | 1 | 63.216 | HTTPX `Client.get` |
| 24 | 1 | 63.216 | Starlette `TestClient.request` |
| 25 | 1 | 63.160 | HTTPX `Client.request` |
| 26 | 1 | 63.160 | HTTPX `Client.send` |
| 27 | 1 | 63.148 | HTTPX `_send_handling_auth` |
| 28 | 1 | 63.148 | HTTPX `_send_handling_redirects` |
| 29 | 1 | 63.148 | HTTPX `_send_single_request` |
| 30 | 1 | 63.148 | Starlette `TestClient.handle_request` |

### Top 30 by self/internal time

`Self s` is time attributed directly to a function, excluding callees. Ordered as captured by pstats `tottime`.

| # | Calls | Self s | Cumulative s | Function |
|---:|---:|---:|---:|---|
| 1 | 13,231,425 | 8.401 | 8.402 | `dict.get` |
| 2 | 8 | 5.247 | 38.229 | `analytics_service._load_snapshots` |
| 3 | 379,191 | 5.062 | 5.062 | `sqlite3.Cursor.fetchone` |
| 4 | 357,378 | 3.613 | 3.613 | `json.decoder.raw_decode` |
| 5 | 380,482 | 3.372 | 26.563 | SQLAlchemy `Result.iterrows` |
| 6 | 357,378 | 2.960 | 8.614 | `json.decoder.decode` |
| 7 | 173,456 | 2.125 | 2.947 | `uuid.UUID.__init__` |
| 8 | 108 | 1.774 | 10.720 | `team.calculate_team_metrics` |
| 9 | 405,492 | 1.684 | 2.107 | `analytics_service._sqlite_uuid_text` |
| 10 | 612 | 1.505 | 2.797 | `team.index_records` |
| 11 | 714,969 | 1.416 | 1.416 | regex pattern `match` |
| 12 | 36 | 1.211 | 5.818 | `passing.build_pass_map` |
| 13 | 380,321 | 1.123 | 1.123 | SQLAlchemy `Result` initialization |
| 14 | 357,378 | 1.073 | 10.236 | `json.loads` |
| 15 | 380,357 | 0.985 | 0.985 | SQLAlchemy `Row._mapping` |
| 16 | 36 | 0.941 | 9.963 | `player.calculate_player_metrics` |
| 17 | 678,285 | 0.933 | 1.771 | `team` generator expression (line 22) |
| 18 | 173,456 | 0.889 | 0.889 | `uuid.UUID.__str__` |
| 19 | 173,456 | 0.857 | 4.693 | SQLAlchemy UUID type `process` |
| 20 | 150,436/150,364 | 0.816 | 3.838 | `builtins.any` |
| 21 | 380,321 | 0.810 | 1.933 | SQLAlchemy `Result.keys` |
| 22 | 813,942 | 0.801 | 1.391 | `team` generator expression (line 65) |
| 23 | 1,463 | 0.793 | 1.831 | `player.metrics` |
| 24 | 146,276 | 0.684 | 1.765 | `pass_rules.normalize_location` |
| 25 | 180 | 0.653 | 3.086 | `team.event_coverage` |
| 26 | 379,191 | 0.605 | 6.198 | SQLAlchemy cursor `_fetchiter_impl` |
| 27 | 387,348 | 0.583 | 10.819 | SQLAlchemy type `process` |
| 28 | 380,321 | 0.577 | 2.510 | SQLAlchemy `Row.keys` |
| 29 | 271,242 | 0.560 | 0.982 | `player._card` |
| 30 | 379,191 | 0.530 | 5.593 | SQLAlchemy cursor `fetchone` |

### Overview internal relationships

`competition_service.overview` calls `facts`, which selects the scoped IDs and loops over 36 matches in batches of five. It calls `load_snapshots` eight times; `_load_snapshots` has 37.973 s cumulative (5.247 s self in the profile), while all 36 `competition.match_facts` calls have 24.283 s cumulative and 0.142 s self. Because these functions are nested and profile time is inclusive, their cumulative seconds overlap and must not be added together.

Within row loading, SQLAlchemy `Result.iterrows` accumulated 26.563 s across 380,482 calls, and `sqlite3.Cursor.fetchone` accumulated 5.062 s across 379,191 calls. The separately instrumented 92 SQL cursor execute calls total 0.126 s. Thus the bottleneck is not SQLite statement execution duration; reading/converting/iterating the returned rows is much more expensive in this profiled request. `json.loads` ran 357,378 times (10.236 s cumulative; `raw_decode` 3.613 s self). `_sqlite_uuid_text` ran 405,492 times (2.107 s cumulative), while `uuid.UUID.__init__` ran 173,456 times (2.947 s cumulative) as reported by this profile. UUID-related work remains measurable but is smaller than result iteration and full facts construction.

`calculate_team_metrics` appears 108 times, not 36: each match fact calculates team analytics and additional `team_metrics` calls occur as part of downstream/related analytics. `calculate_player_metrics` ran 36 times. Passing map construction ran 36 times. This profile alone does not establish every call’s caller; use the call counts and cumulative hierarchy as evidence, not a claim that all repeated metric calls are duplicate work.

## Trends profile

Request: `GET /api/v1/competition-intelligence/37/trends?season_id=281`
SQLAlchemy statements: 91. Accumulated cursor execute duration: 0.119101 s. Response: HTTP 200, 58,661 bytes.

### Top 30 by cumulative time

| # | Calls | Cumulative s | Function |
|---:|---:|---:|---|
| 1 | 313/310 | 62.890 | `builtins.next` |
| 2 | 8/7 | 62.889 | `contextlib.__exit__` |
| 3 | 78/29 | 62.884 | `_thread.lock.acquire` |
| 4 | 6/5 | 62.884 | `contextlib.__exit__` |
| 5 | 3 | 62.884 | `contextlib.close` |
| 6 | 1 | 62.883 | `starlette.testclient.TestClient.__exit__` |
| 7 | 2 | 62.883 | `anyio.from_thread.start_blocking_portal` |
| 8 | 1 | 62.883 | `threading.Thread.join` |
| 9 | 1 | 62.883 | `threading.Thread._wait_for_tstate_lock` |
| 10 | 2/1 | 62.882 | `threading.Thread._bootstrap` |
| 11 | 2/1 | 62.882 | `threading.Thread._bootstrap_inner` |
| 12 | 1 | 62.882 | `threading.Thread.run` |
| 13 | 1 | 62.882 | `anyio.from_thread.run_blocking_portal` |
| 14 | 67 | 62.824 | `asyncio.BaseEventLoop._run_once` |
| 15 | 110/102 | 62.810 | `contextvars.Context.run` |
| 16 | 1 | 62.787 | `anyio._core._eventloop.run` |
| 17 | 1 | 62.767 | `anyio` asyncio backend `run` |
| 18 | 3 | 62.767 | `asyncio.Runner.__exit__` |
| 19 | 3 | 62.767 | `BaseEventLoop.run_until_complete` |
| 20 | 3 | 62.766 | Windows event loop `run_forever` |
| 21 | 1 | 62.765 | `asyncio.Runner.close` |
| 22 | 1 | 62.765 | `ProactorEventLoop.close` |
| 23 | 1 | 62.757 | HTTPX `Client.get` |
| 24 | 1 | 62.757 | Starlette `TestClient.request` |
| 25 | 1 | 62.705 | HTTPX `Client.request` |
| 26 | 1 | 62.705 | HTTPX `Client.send` |
| 27 | 1 | 62.695 | HTTPX `_send_handling_auth` |
| 28 | 1 | 62.695 | HTTPX `_send_handling_redirects` |
| 29 | 1 | 62.694 | HTTPX `_send_single_request` |
| 30 | 1 | 62.694 | Starlette `TestClient.handle_request` |

### Top 30 by self/internal time

| # | Calls | Self s | Cumulative s | Function |
|---:|---:|---:|---:|---|
| 1 | 13,228,953 | 8.355 | 8.355 | `dict.get` |
| 2 | 8 | 5.142 | 37.972 | `analytics_service._load_snapshots` |
| 3 | 379,191 | 5.002 | 5.002 | `sqlite3.Cursor.fetchone` |
| 4 | 357,378 | 3.719 | 3.719 | `json.decoder.raw_decode` |
| 5 | 380,482 | 3.436 | 26.469 | SQLAlchemy `Result.iterrows` |
| 6 | 357,378 | 2.767 | 8.500 | `json.decoder.decode` |
| 7 | 173,456 | 2.101 | 2.937 | `uuid.UUID.__init__` |
| 8 | 108 | 1.759 | 10.727 | `team.calculate_team_metrics` |
| 9 | 405,492 | 1.682 | 2.110 | `analytics_service._sqlite_uuid_text` |
| 10 | 612 | 1.477 | 2.695 | `team.index_records` |
| 11 | 714,972 | 1.387 | 1.387 | regex pattern `match` |
| 12 | 36 | 1.167 | 5.694 | `passing.build_pass_map` |
| 13 | 380,321 | 1.112 | 1.112 | SQLAlchemy `Result` initialization |
| 14 | 357,378 | 1.090 | 10.167 | `json.loads` |
| 15 | 380,357 | 0.991 | 0.991 | SQLAlchemy `Row._mapping` |
| 16 | 36 | 0.948 | 9.925 | `player.calculate_player_metrics` |
| 17 | 678,285 | 0.928 | 1.758 | `team` generator expression (line 22) |
| 18 | 173,456 | 0.878 | 0.878 | `uuid.UUID.__str__` |
| 19 | 173,456 | 0.839 | 4.653 | SQLAlchemy UUID type `process` |
| 20 | 150,437/150,365 | 0.817 | 3.838 | `builtins.any` |
| 21 | 813,942 | 0.804 | 1.404 | `team` generator expression (line 65) |
| 22 | 380,321 | 0.782 | 1.894 | SQLAlchemy `Result.keys` |
| 23 | 1,463 | 0.778 | 1.805 | `player.metrics` |
| 24 | 146,276 | 0.671 | 1.726 | `pass_rules.normalize_location` |
| 25 | 180 | 0.657 | 3.082 | `team.event_coverage` |
| 26 | 379,191 | 0.615 | 6.144 | SQLAlchemy cursor `_fetchiter_impl` |
| 27 | 380,321 | 0.583 | 2.477 | SQLAlchemy `Row.keys` |
| 28 | 387,348 | 0.579 | 10.746 | SQLAlchemy type `process` |
| 29 | 271,242 | 0.557 | 0.969 | `player._card` |
| 30 | 379,191 | 0.527 | 5.529 | SQLAlchemy cursor `fetchone` |

### Trends internal relationships

`competition_service.trend_report` calls `facts` and then `competition.trends`. It has the same 36 match selection, eight `load_snapshots`/`_load_snapshots` calls, 36 `competition.match_facts` calls, 357,378 JSON decodes and 379,191 cursor fetches as the overview run. `_load_snapshots` cumulative is 37.972 s (5.142 s self); `match_facts` cumulative is 24.132 s (0.142 s self). These cumulative values overlap. `competition.trends` consumes the already-built facts and constructs trend evidence/summary rows; it does not trigger a second snapshot reconstruction in this request. SQL cursor execution totals 0.119101 s, again much smaller than result handling.

## Cross-endpoint, cache, and correctness findings

The two routes independently perform essentially identical expensive upstream work because each is a separate HTTP request and each invokes `competition_service.facts()`. They do not share facts across requests. Within a request, `facts()` processes each match once in eight batches; the loader returns snapshots and each becomes a `match_facts` record. The trends endpoint then aggregates those records; overview computes overview totals from them. The overlapping `match_facts` cost is expected shared preparation inside each route, not evidence that both endpoints run together.

The repository has request-local bounded reuse in `backend/tactiq_api/snapshot_scope.py`: ContextVar scope, thread owner check, `MAX_SNAPSHOTS=16`, bounded derived cache, and invalidation on session flush/commit/rollback and ORM insert/update/delete. However `competition_service.facts()` and the overview/trends route functions are not decorated with `snapshot_request`, and they call `load_snapshots` directly. Thus this profile does not demonstrate a cache hit for either route. Each route performs eight loader batches, and separate requests receive distinct scopes/state. `NullPool` in this profile also uses a new SQLite connection/session per request; it is not a cross-request data cache.

Reusing the exact `facts` list across overview and trends could avoid duplicate per-match work only if both results use the same competition ID, season filter, database snapshot/transaction, source revision, metric implementation/version and coverage state. A process-wide cached value would also need invalidation or a robust key over database mutations, match additions/removals, ingestion/provenance changes, metric versions and all scope filters. Existing request-local invalidation does not invalidate values held across requests. Concurrent writes or a stale cache could change rankings, evidence rows, coverage counts, or missing values. No cross-request cache is justified yet by two single-run profiles; a safer next investigation is a request-scoped facts reuse proof for a combined endpoint or explicit caller reuse where both aggregations are requested together, with exact JSON equivalence and mutation invalidation tests. No cache was implemented.

Any future optimization must preserve exact response models and complete JSON values: competition/season selection, ordered match IDs, all numeric values/rankings, metric versions, eligible/selected match counts, unknown/inconsistent coverage, `events_usable`, null-versus-zero semantics, evidence event/match IDs, source revisions/fingerprints, confidence and warnings. Suitable tests: existing `tests/test_competition.py`, `tests/test_coverage_reliability.py`, `tests/test_snapshot_optimization.py`, `tests/test_multimatch_scalability.py`; add deterministic before/after full-response comparisons for overview and trends on the 36-match DB, scope/filter variations, and cache invalidation after writes/rollback. Use disposable DBs for mutation tests and keep real DB connections read-only.

## Recommended next engineering task

Do not implement a process-wide cache from this evidence. First build a profiling harness that measures the ASGI endpoint body separately from TestClient startup/shutdown, emits per-stage progress, and captures caller relationships for `_load_snapshots`, JSON decode, row materialization, team/player/pass/shot calculations, and response serialization. Then prototype the smallest request-local reuse change in an isolated branch only after documenting its cache key/lifetime and invalidation model; compare complete overview/trends JSON and run existing regression suites. Any code proposal should be presented and reviewed before implementation under a separately scoped task.

## Limitations

One profiled request per endpoint is not a repeatability study. cProfile adds overhead and the TestClient/AnyIO teardown dominated cumulative elapsed; absolute cumulative profile seconds are not API wall latency. Execute events’ physical disk/cache behavior and SQL fetch wait were not separated from Python/SQLAlchemy row construction. No caller-level proof was saved for all repeated metric calls. No 132-match database, import, capacity, or performance behavior was tested or inferred. No application optimization, dependency change, database/source write, permit activation, full-season import, or push occurred.
