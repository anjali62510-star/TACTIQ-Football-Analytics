# StatsBomb ingestion workflow

## Requirements

Python 3.12 is recommended. The pipeline uses the standard library and needs no database or package installation. Run commands from the repository root in PowerShell. The first run needs network access to GitHub.

## Run

```powershell
python --version
python -m backend.tactiq_ingest.cli
python -m backend.tactiq_ingest.cli --match 3869685
python -m backend.tactiq_ingest.cli --match 3869519 --match 8658 --storage data
python -m unittest discover -s tests -v
```

Without --match, all three supported matches are processed. --storage accepts a relative or absolute directory. The CLI prints one JSON report per match with inserted, updated, skipped and rejected event counts, errors and warnings. A nonzero exit indicates failure. No PostgreSQL service is used.

## Supported matches

- 3869685 — Argentina–France, 2022 final, competition 43 / season 106.
- 3869519 — Argentina–Croatia, 2022 semifinal, competition 43 / season 106.
- 8658 — France–Croatia, 2018 final, competition 43 / season 3.

## Storage and provenance

Source files are retrieved from StatsBomb Open Data revision 4b73468fc5b0f1950f9f66fada70ad3a4f9327cb. Original bytes are stored under `<storage>/raw/<revision>/` with adjacent .meta.json files containing URL, revision, retrieval time and SHA-256. Cached files are checked against their metadata before reuse. Competition and match catalogs are retrieved alongside the selected events and lineups.

Normalized snapshots are stored at `<storage>/processed/<match_id>/snapshot.json`. Each includes event records, lineups, source provenance and a normalization version. The default data/raw and data/processed directories are ignored by Git. Keep custom storage outside version control.

A repeated import with the same source fingerprints and normalization version skips the existing snapshot. Changed inputs or versions are rejected to preserve prior results. Use a new storage directory to retain both versions. An interrupted raw write may leave incomplete provenance. Inspect the affected files and use a fresh storage directory for recovery.

## Normalization and validation

Source IDs, event order, period and timestamp are preserved. Elapsed milliseconds are relative to the source period. Source attributes retain nested fields, including pass and shot details and related events. Lineup players retain source position intervals. Missing optional values remain absent or null. Coordinates stay on the source 120 by 80 scale. Shot xG remains a supplied estimate.

Validation checks match and team references, event IDs and duplicates, coordinate bounds, optional pass references, shot xG and lineup references. Errors reject the whole match snapshot. Warnings are reported separately. Updated counts are currently zero because existing snapshots are immutable.

## Limitations

The default workflow supports the three original matches. The dedicated WSL pilot supports its 12 approved matches. The full-season selection is frozen for validation only and cannot be ingested. It does not ingest 360 frames, calculate analytics, derive playing minutes or persist to PostgreSQL. Event locations cannot establish continuous tracking. See [dataset exploration](specs/statsbomb-exploration.md) and [event contract](specs/event-contract.md).

StatsBomb attribution and logo requirements apply to published analyses. Review the [source license](https://github.com/hudl/open-data/blob/master/LICENSE.pdf) and [repository terms](https://github.com/hudl/open-data) before distribution.

For canonical exports, see [canonical model](specs/canonical-model.md).

## Manifest-based isolated WSL pilot

The versioned manifest `ingestion/manifests/wsl-2023-24-pilot.json` selects the
12 approved WSL 2023/24 fixtures at the pinned StatsBomb revision. The manifest
contains explicit IDs only. Catalog preflight checks each ID against the
competition-season match list before fetching match files. Existing World Cup
commands continue to use the original three-match selection.

Manifest workflows require an absolute storage path outside the repository.
The dedicated pilot runner fixes its database and source storage to the approved
pilot directory and checks existing databases and source caches before and after
the run. It sets `DATABASE_URL` in its own process. Generic persistent loading
is blocked. Use the dedicated runner for the approved pilot only.

Run the approved pilot from the repository root in PowerShell.

```powershell
$env:PYTHONDONTWRITEBYTECODE = "1"
.\.venv\Scripts\python.exe -B -m scripts.run_wsl_pilot
```

The runner configures `DATABASE_URL` in its own process. It initializes only
`C:\Users\Anjali\Projects\TACTIQ-pilots\wsl-2023-24-4b73468\pilot.sqlite3`.
Source files and canonical exports live under `source`, and each run writes
a new timestamped directory under `reports`. Review `baseline.json` and
`result.json` for counts, fingerprints, preservation checks and repeat-import
results. An existing pilot database must have the expected schema, revision and
only approved matches.

For a catalog-only preflight, supply an external storage directory. This may
cache the two pinned catalog files without importing matches.

```powershell
.\.venv\Scripts\python.exe -B -m backend.tactiq_ingest.cli --manifest ingestion/manifests/wsl-2023-24-pilot.json --storage C:\Users\Anjali\Projects\TACTIQ-pilots\wsl-2023-24-4b73468\source --preflight
```

Each match is loaded in its own transaction. A failed match rolls back and the
runner stops with its ID in the report. Re-running the runner verifies existing
matches and resumes pending work. Conflicting source data is rejected. Cached
files are published without replacement. If one member of a raw/metadata pair
is missing, recovery requires matching bytes from the pinned source. A damaged
or conflicting pair is preserved for investigation. Use a fresh approved
storage location after review if recovery cannot be verified.

The pilot contains event data and lineups. Missing locations remain null.
The runner checks source-to-canonical IDs, counts, links and xG, verifies
canonical rows against SQLite, checks integrity and foreign keys, and repeats
the import. It does not ingest 360 data or continuous tracking.

StatsBomb's [public data agreement](https://github.com/hudl/open-data/blob/4b73468fc5b0f1950f9f66fada70ad3a4f9327cb/LICENSE.pdf)
applies. Keep raw data, canonical exports and databases out of Git. Credit
StatsBomb and use its logo for published analyses as required by the
[repository terms](https://github.com/hudl/open-data/blob/4b73468fc5b0f1950f9f66fada70ad3a4f9327cb/README.md).
Commercial exploitation and third-party redistribution require separate review
and appropriate permission.

## Isolation and manifest guards

`backend/tactiq_db/isolation.py` resolves absolute paths and requires an exact
allowlist entry before persistent ingestion. Relative paths, repository targets,
protected databases, linked paths, hard-linked files and Windows reparse points
are rejected. The production and development databases are always protected.
The existing pilot database is permitted only through the dedicated fixed-path
pilot runner with its 12-match permit. The generic loader cannot bypass this
check, including in dry-run mode against a persistent engine.

The full-season target allowlist is empty. No environment variable or CLI option
approves a new target. The guard checks paths before opening files. It does not
provide an operating-system security boundary against concurrent filesystem
replacement. A future runner needs a reviewed writer lock and filesystem controls.

The frozen `ingestion/manifests/wsl-2023-24-full-season.json` lists the 132
unique IDs from the verified pinned catalog. `wsl_scope.py` checks exact set
membership, competition 37, season 281 and revision
`4b73468fc5b0f1950f9f66fada70ad3a4f9327cb`. Missing, unknown, duplicate or
truncated selections fail. The original 12-match manifest remains supported.
Loading the full manifest for local validation does not authorize ingestion.
The separate source-only validator below can acquire source files after approval.
Normalization and database loading remain blocked.

In-memory SQLite loading remains available for isolated tests and CLI dry runs
of enabled selections. Use disposable databases for tests. Direct SQL and
administrative Alembic commands are outside the ingestion guard. Review their
targets separately before running them.

## Full-season source validation

The source-only validator uses the frozen 132-match selection at the pinned
StatsBomb revision. It does not normalize, import, open databases or enable
full-season ingestion. The Milestone 1 target allowlist remains empty.

Run the local preflight from the repository root in PowerShell.

```powershell
$env:PYTHONDONTWRITEBYTECODE = "1"
.\.venv\Scripts\python.exe -B -m backend.tactiq_ingest.source_cache --preflight
```

After separate source-download authorization, run without `--preflight`.
The fixed output root is
`C:\Users\Anjali\Projects\TACTIQ-pilots\wsl-2023-24-4b73468\source\full-season-validation`.
No destination override is accepted. The validator checks the pinned catalog,
24 pilot fingerprints and available space before acquisition. The space gate
reserves 1 GiB plus a conservative bound for 264 files at 32 MiB each and
256 MiB of overhead. The pilot-mean estimate is informational.

The 12 pilot pairs are copied only after their hashes, metadata and pinned
fingerprint references match. A pinned HTTP HEAD confirms availability for
those files. Missing files use pinned HTTP GET requests. Each response must
be HTTP 200 from the exact URL. Redirects are rejected. Up to eight workers
handle separate matches under one process-held writer lock. Transient requests
are retried at most three times. Files are staged and synced before validation.

The validator checks JSON, identifiers, indices, timestamps, coordinates,
lineups, team/player membership and event links. Cross-match duplicate IDs
and duplicate file content block batch acceptance. A validated match bundle
is published without replacing an existing bundle. The per-match ledger
records progress and failures. The JSON and Markdown summaries live in
`reports/` under the external cache. Hashes establish byte identity and
internal consistency. Independent upstream event completeness remains unknown.

Run the same command again to resume. Completed bundles are revalidated and
not downloaded again. Valid staged files are reused. Partial files are moved
to quarantine. Conflicting published files are preserved and block validation.
Inspect failures and quarantine before any manual recovery. The command below
revalidates published bundles without network access. It updates ledger and
report files in the external cache.

```powershell
.\.venv\Scripts\python.exe -B -m backend.tactiq_ingest.source_cache --verify-only
```

No source validation result authorizes a database import or public release.

## Source count reconciliation

New snapshots record parsed, normalized and unique event counts with the pinned event checksum. Canonical loading reconciles counts before committing. Existing snapshots remain unchanged. Parsed-source reconciliation cannot establish independent upstream completeness. See [multi-match coverage](methodology/multi-match-coverage.md).

## WSL 2023/24 intermediate 36-match validation

The intermediate validation uses the separate deterministic manifest
`ingestion/manifests/wsl-2023-24-intermediate-36.json`. It selects 36 distinct
fixtures from the frozen 132-match catalog, with all 12 teams appearing three
times at home and three times away. The selection manifest pins the official
revision, catalog fingerprint, and event and lineup fingerprints for every
selected match. The full-season manifest is unchanged.

Before creating the database, the runner verifies the pinned catalog and all
264 event/lineup source files already present in the validated external cache.
It does not download source files. It then normalizes only the selected 36
matches and checks source-to-canonical counts before writing.

The only database path authorized for this runner is
`C:\Users\Anjali\Projects\TACTIQ-pilots\wsl-2023-24-4b73468\databases\intermediate-36.sqlite3`.
It rejects repository paths, production/development databases, the original
12-match pilot, linked or reparse-point paths, a pre-existing target on a new
run, and any persistent loader call outside its manifest-scoped permit. The
permit accepts only the 36 IDs and their pinned source fingerprints. The
runner takes a single-writer lock and records manifest identity in the
database. Do not point the general CLI or Alembic directly at this database.

Run from the repository root in PowerShell:

```powershell
$env:PYTHONDONTWRITEBYTECODE = "1"
.\.venv\Scripts\python.exe -B -m scripts.run_wsl_intermediate
```

Every match uses its own SQL transaction. Its `ingestion_runs` row is the
durable completion ledger and commits with the match records. If the process
stops after earlier match commits, continue with:

```powershell
.\.venv\Scripts\python.exe -B -m scripts.run_wsl_intermediate --resume
```

Resume first checks the database identity, source revision, and that database
match IDs agree with completion-ledger IDs and remain within the selection.
Existing matches are fully compared with reconstructed canonical rows; a
matching import is reported as existing, while conflicting fingerprints or
partial records stop the run. `--resume --verify-only` performs identity and
scope checks without importing. There is no option to authorize a different
path, arbitrary fixture IDs, or all 132 matches.

The end-to-end runner checks source counts for events, lineups, position
intervals, passes, shots, substitutions and event links, then checks SQLite
integrity, foreign keys, and exact completion-ledger coverage. A run is not
batch atomic: matches already committed remain if a later match fails. This
runner is for local validation only; the data remains historical StatsBomb
event data, not continuous tracking or a claim of upstream completeness. Keep
the database and raw/canonical data outside Git. See the external
`intermediate-validation-36-match.md` report for the completed validation
results and limitations.

### Persistent crash-recovery regression

The backend regression
`tests/test_intermediate_crash_recovery.py` exercises the persistent canonical
loader and Alembic schema setup with a disposable database inside a
test-managed temporary directory. A child process commits three of four
manifest-selected match transactions, then exits with `os._exit` during the
fourth match before its transaction commits. A fresh process reloads the same
pinned source fingerprints, verifies the first three ledger entries, imports
the fourth, and repeats all four to check idempotency and relation counts.
SQLite integrity and foreign-key checks must pass, after which the temporary
directory is cleaned up. The temporary exact-path allowlist exists only in
that short-lived test child; production path guards and the approved
36-match database are unchanged.

Run this recovery test from the repository root:

```powershell
python -B -m unittest discover -s tests -p "test_intermediate_crash_recovery.py" -v
```
