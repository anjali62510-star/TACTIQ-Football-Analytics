# TACTIQ Milestone 8 — Full-Season Readiness Assessment

**Assessment date:** 2027-01-02
**Overall decision: CONDITIONAL GO for planning a separately authorized isolated validation; NO-GO for executing a 132-match import now.**

The pinned source is verified and the complete backend unittest suite passes. These are necessary readiness signals, but they do not provide a full-season database, target-specific capacity result, 132-match recovery proof, representative 132-match analytics/performance measurements, or publication/licensing clearance. This assessment is not an import permit.

## Scope and safety

This is a read-only readiness assessment. The only write made for this milestone is this documentation file and its local Git commit. No database, validated source file, source cache, manifest, or application behavior was changed. No new database was created. No 132-match import was executed. `FULL_SEASON_TARGETS` remains the empty tuple `()`; no full-season permit was created or activated. Nothing was pushed.

Repository: `C:\Users\Anjali\Projects\TACTIQ`, branch `main`. Starting HEAD: `58cdfc6e3bedd1c64ac83a77d5f8580588418fb1`; recorded `origin/main`: `54b5adad3745bf983045cd2053a85751e3025a98`. The five local unpublished commits were inspected and preserved:

| Commit | Subject |
|---|---|
| `e97a6fe5c33b60abe64bbf61370196c2e09cef22` | `perf: optimize SQLite snapshot event-link loading` |
| `81b062789dcb03aea323411e0881c69928fcd7f0` | `test: verify analytical performance equivalence` |
| `36377572dd70b6e2875d307843d9e6948f3df689` | `docs: document analytical performance benchmarks` |
| `ae4f4ee3cf750c20b30b9184c074c56996d324e8` | `docs: document performance stability investigation` |
| `58cdfc6e3bedd1c64ac83a77d5f8580588418fb1` | `docs: record backend regression test blocker` |

Pre-existing untracked `.agents/` and `artifacts/` were left untouched.

## Verification methods and results

The environment supported Python 3.12.10 in `.venv`. The project uses standard-library `unittest`; pytest is not required for its supported suite command. SQLite inspections used `mode=ro`, followed by `PRAGMA query_only=ON`, `PRAGMA integrity_check`, and `PRAGMA foreign_key_check`.

The current source check reran `backend.tactiq_ingest.intermediate.preflight()` and reparsed/revalidated each pinned source pair in memory with the repository's `parse_array()` and `validate_pair()` implementation. The backend suite result was checked against its complete captured log outside the repository.

## Backend regression evidence

Exact command:

```powershell
.\.venv\Scripts\python.exe -X utf8 -m unittest discover -s tests -q
```

For this process only, `TEMP` and `TMP` were set to `C:\Users\Anjali\AppData\Local\Temp`. Python was 3.12.10. The complete captured output is at `C:\Users\Anjali\AppData\Local\Temp\TACTIQ-milestone8-verification\backend-unittest-20270102-114046-822.log`.

Result: **251 tests run in 223.575 seconds; 249 passed, 0 failed, 0 errors, 2 skipped; process exit code 0.** The quiet log does not identify the skipped test names or reasons. They are recorded as unidentified; they are not counted as passes.

The earlier sandbox-temp attempt failed because test-managed paths under the sandbox temp location were detected as reparse/linked paths, and the Windows account could not create a hard link (`WinError 5: Access is denied`). The run using ordinary Windows Temp completed with no errors. This supports an environment-path/permission cause for the prior errors; it does not excuse or suppress them. No tests were omitted or weakened.

## Source integrity — GO

Verified current pinned scope:

- Competition `37`, season `281`.
- Source revision `4b73468fc5b0f1950f9f66fada70ad3a4f9327cb`.
- 132 unique catalog fixtures.
- 132 event files plus 132 lineup files; 264 total files.
- All 264 source SHA-256 fingerprints match the frozen validation report and selection manifest.
- All 132 event/lineup pairs pass structural and cross-reference validation. All 132 stored validation proofs and report summaries reconcile.
- 495,189 event records and unique event IDs; zero cross-match duplicate event IDs.
- 5,102 lineup-player records.
- Total verified event/lineup bytes: 431,814,790.
- No upstream expected event inventory is available. Upstream event completeness remains **unknown**; fingerprint and structural agreement establish local integrity, not exhaustive capture of football actions.

No source download or modification occurred. Source integrity does not authorize importing those fixtures.

## Database isolation and capacity

All four existing databases were inspected read-only. Each returned SQLite integrity `ok` and zero foreign-key violations; each hash matches its established baseline.

| Database | Bytes | Matches | Ledger entries | SHA-256 |
|---|---:|---:|---:|---|
| Production `data/tactiq.sqlite3` | 9,457,664 | 3 | 3 | `8a0ad2f067e0865bb3b379f6e6877024b4ccbd878f2e45ed574b1ab4ea7342d6` |
| Development `tactiq-dev.db` | 159,744 | 0 | 0 | `480ed502be46cdb6e40b6194fe329f71af718d918594b775658a1399fc936ea5` |
| Original 12-match pilot | 37,535,744 | 12 | 12 | `b517aa2af04f7d34d2b5da51865ded8968d51b8da1ae43fb83907e65347040bf` |
| Intermediate 36-match pilot | 115,064,832 | 36 | 36 | `4746765da5000c95e00681ecd193065f6e87c7b1726d8338a21ed8fef8c1a8ef` |

The M6 report recorded 51,217,473,536 bytes free at an earlier observation. A current read-only volume query found 50,861,793,280 bytes free on the external pilot volume. Neither number proves capacity for a full-season target. The existing fail-closed preflight requires an exact expected path, protected-path checks, a new non-existing target, an estimated database size, backup bytes, temporary/journal allowance, and a 3 GiB default reserve. There is no approved 132-match target and no defensible 132-match database-size measurement. The 12/36 database sizes and raw source byte total cannot establish final database, backup, or peak temporary requirements.

Isolation guards are present and full-season targets remain empty. Database isolation mechanics are reviewed and tested for the existing scopes; a future full-season path has not been approved or exercised.

## Backup and recovery — CONDITIONAL GO

Milestone 6 evidence reports that backup and restore were tested on the existing 36-match DB using disposable destinations. The helpers open sources read-only/query-only, verify manifest/revision/match/ledger/provenance identity and SQLite integrity, use SQLite's backup API to write only a new destination, fsync and re-open the destination, and compare table counts. Restore follows the same path. Existing destinations, linked/reparse paths, hard-linked targets, and identity mismatches are refused. Failure cleanup is limited to a destination created by that operation.

The M6 report also records a persistent on-disk subprocess crash test: several match transactions committed, a later process exit occurred with another match transaction open, a fresh process resumed from the durable ledger, and final reconciliation, integrity, foreign keys, and repeat-import idempotency passed. M6 recorded its focused recovery/preflight set as 28 passed and one Windows link-creation skip; mocked link checks passed. The current full-suite run also passed the intermediate crash-recovery tests.

These are tested behaviors for disposable tests and the approved intermediate design, not a full-season backup/restore drill. Backup helpers require a quiescent source and do not provide replication, retention, encryption, or a concurrent-writer lock. No 132-match target backup, recovery duration, or full-scope resume was exercised. A separately designed full-season runner and target-specific backup/recovery acceptance remain required.

## Analytical correctness — CONDITIONAL GO

The shared coverage policy distinguishes source states. `events_usable()` permits locally source-reconciled and legacy unverified observations for descriptive calculations, while rejecting inconsistent/unavailable source states. `coverage_status()` checks parsed/normalized counts and unique event IDs but explicitly cannot establish provider completeness. `recurrence_usable()` requires source-reconciled records, a stricter policy for repeated-pattern claims.

Competition facts are constructed per match. Inconsistent source records are excluded from usable event analytics. Aggregate metric outputs carry metric-specific eligible match counts and selected-scope counts; strict totals remain unavailable when required observations are missing. Player scouting uses confirmed appearances, reports unknown appearances separately, and computes recurrence only on reconciled eligible observations. Evidence packets preserve match/event provenance, coverage and confidence limitations; explanation verification refuses unusable source state. Two or more reconciled appearances and configured coverage thresholds are required for player recurrence findings. M3 coverage tests and the current complete backend suite passed.

Residual risks: upstream completeness is unknown; event-derived minutes remain estimates where source clocks/lineups are incomplete; larger-season composition may expose more missing or inconsistent records; and 132-match aggregate behavior has not been reconciled against a complete imported database. Do not interpret source-reconciled as complete event capture or event data as continuous optical tracking.

## Performance scalability — NO-GO for a full-season claim

All measured API and browser results are from the 36-match DB. M7 profiling found snapshot loading at 25.805 s profiled after the SQLite EventLink optimization versus 29.620 s before; EventLink UUID conversion dropped from 578,948 to 173,456 calls, while 357,378 JSON decodes remained. Competition facts runs in eight five-match batches and performs team, player, shot and pass analytics before overview/trends aggregation. The 36-match loader uses batched SQL; no per-match N+1 loader query was found.

M7's last captured five-sample run showed competition overview p50 27.710 s / p95 28.332 s and trends p50 28.104 s / p95 28.692 s; a prior post-change run measured approximately 6.068 s and 6.004 s p50, respectively. Snapshot reconstruction likewise varied between approximately 4.5 s and 21.1 s p50 across runs. The proposed 15-second competition p95 budget was not consistently met.

M7B added controlled measurements on the same 36-match file. One seven-repeat standard run measured warm snapshot reconstruction median 4.492 s, range 4.355–4.818 s, p95 4.818 s, with a 572,506,112-byte peak working set. A direct slow `facts()` sample took 29.348 s wall and 28.875 s process CPU, showing CPU-bound work during that sample. For seven overview calls, a shared-client sequential batch had p50 6.007 s / p95 6.450 s and used 42.02 CPU seconds total; four-worker concurrency had p50 70.941 s / p95 74.079 s and used 150.31 CPU seconds. Both read 522,635,733 logical bytes and returned 6,917-byte responses. These are in-process TestClient results, not an external ASGI server load test.

Run-to-run variability is established but not fully attributed. Windows performance counters failed, process enumeration failed, and filesystem cache state was uncontrolled. No 132-match DB, response, import runtime, peak memory, concurrent heavy-route, or browser performance measurement exists. No full-season scalability claim is supported. The existing EventLink optimization is retained; no speculative cache/optimization was introduced.

## Publication and licensing — NO-GO pending clarification

Project guidance links the pinned StatsBomb public data agreement and repository terms and records requested StatsBomb attribution/logo usage. Documentation does not establish unrestricted rights to redistribute raw event/lineup files, canonical exports, or SQLite databases; nor does it confirm public production hosting or commercial scouting rights. This assessment is not a legal conclusion.

Obtain written clarification from StatsBomb before publication, public deployment, commercial use, or redistribution of derived data:

1. May raw source files, canonical normalized records, or a database containing StatsBomb records be redistributed, and under what access controls/terms?
2. May a publicly accessible SaaS display derived statistics, event visualizations, evidence references, and AI-generated explanations based on Open Data?
3. Is commercial scouting, player evaluation, or paid access allowed, and are there additional license or attribution terms?
4. What attribution text and logo placement are required on app pages, exports, reports, screenshots, and API outputs? Which logo assets and brand-use rules apply?
5. Are there restrictions on retaining, caching, or serving pinned historical revisions and on distributing derived or aggregated data?

Until answered, do not publish datasets/DBs or assert commercial/public rights. Preserve attribution and logo guidance in any approved publication design.

## Independent readiness decisions

| Gate | Decision | Evidence and outstanding condition |
|---|---|---|
| A. Source integrity | **GO** | All 132 fixtures, 264 pinned files, pair structure, validation proofs, and event IDs reconcile. Upstream completeness remains unknown. |
| B. Database isolation | **CONDITIONAL GO** | Exact-path fail-closed guards exist; production/development/pilot hashes unchanged; `FULL_SEASON_TARGETS=()`. A new external target and separate permit/runner require explicit approval. |
| C. Storage capacity | **NO-GO** | Current free-space observation is not a capacity plan. Full-season DB, backup, temporary footprint and peak-space needs are not measured; no exact target is authorized. |
| D. Backup and recovery | **CONDITIONAL GO** | Disposable 36-match backup/restore, identity checks, process-crash recovery and idempotent resume are recorded as passed. No full-scope backup/restore or recovery drill. |
| E. Analytical correctness | **CONDITIONAL GO** | Coverage eligibility, missing/unknown semantics, per-metric coverage, evidence and recurrence rules are implemented and regression-tested. No 132-match reconciliation; provider completeness unknown. |
| F. Backend regression evidence | **GO** | Supported complete suite: 251 run, 249 passed, 0 failed/errors, 2 unidentified skips, exit 0. Quiet log does not state skip identities/reasons. |
| G. Performance scalability | **NO-GO** | Only 36 matches measured; competition latency exceeded proposed budget in some runs and heavy concurrent requests amplified cost. No 132-match measurements. |
| H. Publication/licensing readiness | **NO-GO** | Written clarification needed for raw/derived redistribution, public hosting, commercial scouting, attribution/logo requirements. |

### Conditions before a separately authorized 132-match import

1. Obtain a new explicit authorization that specifies the exact external database path and scope. Keep `FULL_SEASON_TARGETS` empty until a reviewed implementation and authorization explicitly change policy.
2. Design and review a narrowly scoped 132-match runner/permit that uses only the frozen manifest and validated source bytes; test all path, identity, revision, duplicate, truncation and bypass protections.
3. Establish and approve target-volume storage figures from measured database growth at representative scope, backup size, journals/temp space, and safety reserve; recheck free space immediately before any permitted run.
4. Complete target-specific backup and restore verification plus full-scope process-crash/resume and idempotency tests using disposable equivalent data.
5. Run a separately authorized import only after those gates, one match transaction at a time with durable per-match ledger, and reconcile all 132 fixtures, rows, links, coverage and provenance.
6. Validate cross-match analytics and performance at representative and full scope. Define/approve budgets before execution; measure sequential and heavy concurrent APIs, memory, response size, storage, and browser behavior. Do not extrapolate from 36 matches.
7. Obtain written StatsBomb clarification before public redistribution, public deployment, or commercial scouting.
8. Confirm complete regression checks and protected hashes after any authorized implementation/import.

**No 132-match database was created, no 132-match import was executed, no full-season permit was created or activated, and no publication authorization is implied by the positive source or test results.**
