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

The default workflow supports the three original matches. Additional explicitly selected matches require a validated manifest. It does not ingest 360 frames, calculate analytics, derive playing minutes or persist to PostgreSQL. Event locations cannot establish continuous tracking. See [dataset exploration](specs/statsbomb-exploration.md) and [event contract](specs/event-contract.md).

StatsBomb attribution and logo requirements apply to published analyses. Review the [source license](https://github.com/hudl/open-data/blob/master/LICENSE.pdf) and [repository terms](https://github.com/hudl/open-data) before distribution.

For canonical exports, see [canonical model](specs/canonical-model.md).

## Manifest-based isolated WSL pilot

The versioned manifest `ingestion/manifests/wsl-2023-24-pilot.json` selects the
12 approved WSL 2023/24 fixtures at the pinned StatsBomb revision. The manifest
contains explicit IDs only. Catalog preflight checks each ID against the
competition-season match list before fetching match files. Existing World Cup
commands continue to use the original three-match selection.

Manifest workflows require an absolute storage path outside the repository.
Persistent manifest loading also requires an explicit absolute external
`DATABASE_URL`. The dedicated runner fixes both targets to the approved pilot
directory and checks the existing databases and source caches before and after
the run.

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

## Source count reconciliation

New snapshots record parsed, normalized and unique event counts with the pinned event checksum. Canonical loading reconciles counts before committing. Existing snapshots remain unchanged. Parsed-source reconciliation cannot establish independent upstream completeness. See [multi-match coverage](methodology/multi-match-coverage.md).
