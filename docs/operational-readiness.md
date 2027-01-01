# Full-Season Operational Readiness Controls

## Scope and authorization

This document describes operational controls prepared for a possible future 132-match WSL 2023/24 validation. It does not authorize that run. `FULL_SEASON_TARGETS` remains empty, there is no 132-match import permit, and there is no full-season persistence path. The frozen manifest and source cache remain read-only inputs. An exact database target and a separate execution authorization are still required before any full-season write.

The active approved intermediate database remains the isolated 36-match pilot at `C:\Users\Anjali\Projects\TACTIQ-pilots\wsl-2023-24-4b73468\databases\intermediate-36.sqlite3`. Do not use this helper documentation as an authorization to target that file for backup or restore.

## Operational architecture

A future runner should take one frozen manifest identity (competition 37, season 281, revision `4b73468fc5b0f1950f9f66fada70ad3a4f9327cb`) and verify all source bytes before opening a persistence path. It should use one writer, stream one match's event and lineup files at a time, validate the pair, construct canonical records, then commit that match and its provenance/ledger entry in a single transaction. Completed matches remain durable if a later match fails; the batch is resumable, not globally atomic. No fixture may be silently skipped. A final reconciliation must compare the complete manifest against database matches and ledger entries.

Current building blocks are deliberately separate:

- `backend/tactiq_ingest/intermediate.py` revalidates the frozen 132-match catalog and all 264 validated event/lineup file fingerprints, then reconstructs canonical documents only for the already approved 36-match selection.
- `backend/tactiq_db/isolation.py` retains exact-target protections. `FULL_SEASON_TARGETS` stays empty; the persistent loader still rejects full-season scope.
- `backend/tactiq_db/operational_preflight.py` estimates a capacity plan without creating a directory, database, import permit, or allowlist entry.
- `backend/tactiq_db/backup.py` makes and verifies a SQLite backup at a new destination, or restores to a different new destination. These helpers do not authorize or select a destination.
- `scripts/benchmark_operational.py` benchmarks only the existing database path supplied by the operator, opens it through SQLite read-only mode, and labels cache conditions.
- `frontend/scripts/benchmark-ui.mjs` starts a temporary read-only API bound to the supplied 36-match database, starts Vite and exercises the real dashboard in Playwright.

## Path and capacity safeguards

`capacity_preflight()` requires an absolute target and a second absolute `expected_target`; their resolved paths must match exactly. Lexical parent-directory aliases (`..`) are rejected before resolution. Target components are checked with `lstat`; symlinks, Windows reparse points, and hard-linked target files are rejected. Network/device paths, repository-contained targets, protected paths, and already-existing targets fail closed. The nearest existing parent is used for the volume query; no directory is created. Failure to inspect the path or establish available space is an error.

The function is a capacity check, not an allowlist. The `expected_target` argument is supplied by its caller and does not make that target globally approved. A future runner must independently pass the existing exact-path ingestion guard and the separately authorized scope permit. Neither may be bypassed or inferred from a successful capacity result. In particular, the function does not make the current 132-match target writable.

Capacity is checked as:

`available >= estimated_database + backup + temporary_working_space + reserve`

The default reserve is 3 GiB, configurable by the caller. Estimates must be recorded with their derivation and replaced with measured values when available. The preflight must be run immediately before the future run and rechecked after large batches or when source/database growth differs from the estimate. A measured 36-match database is not a linear guarantee for 132 matches. At this milestone the C: volume reported about 51.2 GB free; this is an environment observation only, not approval or a capacity pass for a nonexistent full-season target.

A single writer is required for SQLite imports. Analytics reads may run concurrently only after the writer has finished or under the defined read policy. A full-season process must use a lock on its exact authorized target and should fail if another writer owns it.

## Source manifest and validation contract

The immutable full-season manifest SHA-256 is `1a2b064cc526d9b63afb12cd0a83c1b40d6852eda61867b91f9a9665512c0b0c`; it has 132 unique match IDs for competition 37 and season 281. Its pinned source revision is `4b73468fc5b0f1950f9f66fada70ad3a4f9327cb`. Each match requires one event path and one lineup path beneath the validated source revision. The existing source-validation report records per-file URL, revision, SHA-256, status, retrieval data, and structural findings.

A future per-run execution record should capture, for each fixture and source kind:

- Manifest SHA-256, competition/season, match ID, source revision, expected source URL/path, expected SHA-256.
- Observed file size, SHA-256, parse/structure validation, and validation timestamp.
- State: `pending`, `validated`, `imported`, `existing`, `failed`, or `quarantined`, plus a bounded error code/message.
- Database ledger fingerprint and the resulting record counts after commit.

Only files whose pinned revision, URL, digest, JSON array structure, and pair-level validation agree may enter the validated input path. Unverified, mismatched, malformed, or failed bytes must remain separate from validated inputs and must never be promoted based on an HTTP success status. Existing source-cache validation already applies content validation, digest checks, bounded retries, lock protection, and quarantine. Milestone 6 did not download, rewrite, or move source files.

Detect duplicate manifest IDs, missing/unknown IDs, competition/season mismatches, source revision mismatches, fingerprint conflicts, malformed nested structures, and any count truncation before writing a match. A retry may reuse bytes only after rechecking the pinned fingerprint. Conflicting source revisions require an explicit new manifest/version and a new isolated target; never overwrite an existing ledger row silently.

The current verified source state was rechecked read-only: 132/132 match entries and 264/264 event/lineup files validated, with no failed, invalid, unvalidated, duplicate-ID, or structural failures in the recorded report. `upstream_completeness` remains `unknown`: successful local parse and reconciliation do not establish that StatsBomb supplied every expected upstream event.

## Import, ledger, and recovery state machine

Recommended fixture states are:

`pending -> source_validated -> transaction_open -> imported`

Failure before commit rolls back only the active match. Previously committed matches remain `imported`. A deterministic failure is recorded as `failed`; source or identity mismatch is `quarantined` until reviewed. A fresh process rechecks manifest identity, source fingerprints, database identity, and ledger/database agreement before resume. It skips only exact matches whose ledger fingerprint and row state verify. A record with the same source ID but a conflicting fingerprint is a conflict and stops that fixture; it is not overwritten.

Required semantics:

1. One transaction per match includes relational records and its durable provenance/ledger entry.
2. Commit only after foreign-key and source-to-canonical count checks pass for that match.
3. Resume the same exact authorized target and manifest; do not create a replacement target on an implicit resume.
4. Repeated import of the same verified source makes zero inserts and reports existing records.
5. A process exit during an uncommitted transaction leaves no partial match or ledger entry; a new process retries that match.
6. Final batch reconciliation requires exactly 132 unique manifest IDs, 132 matching database match rows and 132 ledger entries, and per-match reconciled records.

The existing Milestone 4 disposable on-disk subprocess test exercises termination after three match commits and during the fourth transaction, then restart/resume and repeat. Milestone 6 adds fail-closed source, manifest, and database identity mismatch cases. These results apply to the tested 36-match path; they do not prove a 132-match runner exists.

## Backup and restore procedure

Use a quiescent SQLite source. `backup_database()` opens the source read-only, verifies SQLite integrity, foreign keys, the intermediate manifest/revision identity, match/ledger identity, source revision and provenance fingerprints, then uses SQLite's online backup API into a destination that does not already exist. The copied file is fsynced and independently rechecked; every table's row count must match the verified source. `restore_database()` applies the same process from a verified backup to a separate new destination and checks row-count equality.

The helper refuses existing destinations, linked/reparse-point destination paths, hard-linked destination files, relative paths, and missing destination parents. It never overwrites a backup or restore target. On failure it attempts to remove only the file and SQLite sidecars created by that call. Callers are responsible for ensuring the source is quiescent and for selecting a separately permitted destination. The helper does not provide a backup retention policy, remote replication, encryption, atomic target promotion, a lock against a concurrently writing source, or an authorization decision. It does not promise power-loss durability of directory metadata. Do not run backup/restore against production, development, or the existing 12/36-match databases as a destination.

Milestone 6 tests copy the existing 36-match database through SQLite's backup API into disposable temporary paths, restore to another new temp path, compare identity and all table counts, verify integrity/FKs, reject existing targets, and detect tampered/mismatched backups. Hashes confirm the original source database was unchanged.

## Resource limits and benchmark procedure

The full-season runner should process one fixture at a time, with at most one writer and a bounded read concurrency. It should avoid holding whole-season raw event bodies or canonical documents in memory. Set per-request and per-fixture timeouts, a maximum source file size, bounded retry with backoff for transient retrieval errors, and explicit cancellation behavior that leaves the current transaction rolled back. A disk-space check should account for target DB growth, one verified backup, temp/journal/WAL overhead, and the reserve. If space falls below the reserve, stop before starting the next fixture and preserve the completed ledger.

Run the backend benchmark from the repository root with the project virtual environment and an existing, quiescent database:

```powershell
.\.venv\Scripts\python.exe -B -m scripts.benchmark_operational `
  'C:\Users\Anjali\Projects\TACTIQ-pilots\wsl-2023-24-4b73468\databases\intermediate-36.sqlite3' `
  --repeats 3 --concurrency 4
```

Run the UI benchmark from the repository root:

```powershell
$env:TACTIQ_BENCH_DATABASE = 'C:\Users\Anjali\Projects\TACTIQ-pilots\wsl-2023-24-4b73468\databases\intermediate-36.sqlite3'
$env:TACTIQ_BENCH_REPEATS = '3'
node frontend/scripts/benchmark-ui.mjs
```

The UI harness binds its temporary API to a SQLite `mode=ro` connection with `PRAGMA query_only=ON`, uses Chromium/Edge via Playwright at 1440x1000, waits for populated dashboard content and a completed refresh after each real competition/season selector change, and records repeat timings plus dashboard response sizes. Neither harness clears the Windows filesystem or browser cache. The first sample is not a guaranteed cold-cache measurement. Do not extrapolate these 36-match measurements into guaranteed 132-match performance.

### Measured intermediate results (Windows 11, Python 3.12.10, SQLite 3.49.1)

Read-only DB size: 115,064,832 bytes, 36 matches. Measurements below use three repeats; p95 is the nearest-rank maximum with only three samples and is descriptive, not a stable service-level estimate.

| Operation | p50 | p95 | Response bytes |
|---|---:|---:|---:|
| Match metrics API | 706 ms | 749 ms | 61,169 |
| Competition overview API | 6,546 ms | 6,690 ms | 6,917 |
| Competition trends API | 6,498 ms | 6,523 ms | 58,661 |
| Team leaderboard API | 6,491 ms | 6,558 ms | 15,934 |
| Player leaderboard API | 6,623 ms | 6,725 ms | 59,006 |
| Team scouting API | 1,039 ms | 1,055 ms | 44,253 |
| Player scouting API | 193 ms | 202 ms | 5,246 |
| Opposition API | 1,326 ms | 1,390 ms | 109,397 |
| Team comparison API | 1,973 ms | 2,006 ms | 8,042 |
| Player comparison API | 958 ms | 1,005 ms | 7,046 |
| 4-worker list reads (8 requests) | 18 ms | 40 ms | 10,472 |
| Snapshot reconstruction, 36 matches | 24,716 ms | 25,270 ms | n/a |
| Peak Python working set | 571,355,136 bytes | n/a | n/a |
| Dashboard browser render, 1440x1000 | 82 ms | 1,757 ms | 2,125 unfiltered |
| Dashboard competition+season filter completion | 191 ms | 245 ms | 2,122 filtered; 2,123 competition-only |

API operations returned HTTP 200 and browser page errors were zero. Browser render p50 excludes the first startup sample; reported p95 is the maximum of all three navigation samples. Concurrent read latency is specific to the lightweight match-list route and must not be generalized to concurrent heavy analytics.

## Proposed acceptance budgets for a separately approved 132-match run

These are proposed gates, not established guarantees. Review them against actual workload and environment before authorizing a run.

| Area | Proposed criterion | Reason |
|---|---|---|
| Scope and correctness | Exactly 132 manifest IDs, 132 match rows, 132 ledger entries; no unknown, duplicate, or skipped fixture; all per-match counts reconcile | Prevent silent truncation or partial acceptance |
| Integrity | `PRAGMA integrity_check = ok`; zero `foreign_key_check` rows; all source revisions/fingerprints match | Preserve DB and provenance consistency |
| Recovery | On-disk forced process exit after committed matches and inside an active transaction; fresh process resumes; retry inserts zero duplicates | Demonstrate restart safety rather than exception-only rollback |
| Disk | Free space at least estimated DB + verified backup + temporary/journal allowance + 3 GiB reserve; fail closed when volume query is unavailable | Cover operational overhead and retain safety headroom |
| API latency | Standard profile/scouting/comparison p95 <= 5 s; competition overview/trends/leaderboards p95 <= 15 s; match metrics p95 <= 2 s | Proposed based on current 36-match results; must be reassessed at full scope |
| Response size | <= 1 MiB for ordinary API responses, with pagination for larger collections | Avoid oversized browser payloads |
| Memory | Peak process working set <= 1.5 GiB | Proposed ceiling with headroom; verify machine capacity and process count |
| Concurrency | Four read workers have no failures/lock errors; heavy endpoint p95 is within a separately measured budget | Current list-route test alone is not representative |
| Browser | Dashboard render p95 <= 5 s, filter completion p95 <= 2 s; no page errors or horizontal overflow at 1440, 820, and 390 px | Proposed usability checks; current harness measures dashboard desktop only |

Acceptance must also report import elapsed time, per-match duration distribution, total DB/source/backup bytes, peak memory, API body bytes, cache conditions, OS/Python/SQLite/browser versions, all failed/retried/quarantined fixtures, and analytical reconciliation. Do not infer 132-match capacity by multiplying 36-match results.

## Coverage and evidence restrictions

Keep the shared `events_usable` eligibility policy. Missing event files are unavailable; unknown upstream completeness stays unknown; structurally invalid or mismatched source is rejected/quarantined. Parsed and normalized count agreement means local source reconciliation, not upstream completeness. Only eligible observations may feed recurrence/player coverage. Profiles, scouting, insights, and UI must disclose incomplete/unknown coverage. Deterministic evidence remains linked to source event IDs and fingerprints; AI explanations remain interpretations that do not create or replace measured values. StatsBomb event data and event-specific 360 snapshots are not continuous optical tracking data.

## Validation record for this milestone

- Starting HEAD was `ed3dd4cd5e9e6f2c71575a21c91cf6dcf7953ae8`, branch `main`, with clean tracked files. The previously requested 16 commits were already published: local `main` and `origin/main` matched this HEAD. No push is part of this milestone.
- Frozen manifest verification passed; the 36-match database read-only check found 36 match rows and 36 ledger entries, SQLite integrity `ok`, and zero foreign-key violations.
- Original 12-match pilot read-only check found the expected 12 IDs, 44,056 events, 12 ledger rows, integrity `ok`, and zero FK violations.
- The 132-match source preflight rehashed 264 event/lineup files against the pinned report. No source was downloaded or modified.
- Backend regression: 249 tests passed, 2 skipped. Frontend unit tests: 41 passed. TypeScript check and production build passed. Complete Playwright suite: 9 passed.
- Focused capacity, backup/restore, crash-recovery, and source-cache tests: 28 passed, 1 skipped due Windows link-creation restrictions; mocked reparse/hard-link guard tests passed.
- Production, development, original pilot, and intermediate database hashes matched their established baselines. The exact values are recorded in the external Milestone 6 report.
- All tests and benchmarks used the existing read-only source/database inputs or disposable temporary databases. No extra fixtures were imported; no 132-match database was created.

## Remaining gates and decision

**Readiness recommendation: CONDITIONAL GO for a future separately authorized full-season validation design, but NO-GO for execution now.** A full-season target and permit are intentionally absent. The actual 132-match runner, a full-scope durable ledger, target-specific backup/restore drill, full-season interrupted-run validation, and 132-match analytical/performance measurements do not exist. Capacity estimates and proposed budgets must be reviewed. Upstream completeness and StatsBomb redistribution/hosting/commercial-use terms remain unresolved. Obtain a new explicit authorization for an exact external target and full-season scope before implementing any persistence path or importing data.
