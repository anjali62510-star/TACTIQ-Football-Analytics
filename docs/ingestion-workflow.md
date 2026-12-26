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

This first pipeline supports only the three selected matches. It does not ingest 360 frames, calculate analytics, derive playing minutes or persist to PostgreSQL. Event locations cannot establish continuous tracking. See [dataset exploration](specs/statsbomb-exploration.md) and [event contract](specs/event-contract.md).

StatsBomb attribution and logo requirements apply to published analyses. Review the [source license](https://github.com/hudl/open-data/blob/master/LICENSE.pdf) and [repository terms](https://github.com/hudl/open-data) before distribution.

For canonical exports, see [canonical model](specs/canonical-model.md).
