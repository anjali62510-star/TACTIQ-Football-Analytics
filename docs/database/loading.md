# Canonical database loading

The loader reads local canonical v2 exports and writes the existing SQLAlchemy schema. It does not fetch data, calculate metrics or run migrations automatically.

## Workflow

Run from the repository root with the database environment installed. Generate canonical exports first if needed.

```powershell
.\.venv\Scripts\python.exe -m backend.tactiq_ingest.canonical
.\.venv\Scripts\python.exe -m backend.tactiq_db.load --dry-run
```

Dry runs use disposable in-memory SQLite with foreign keys enabled. They do not connect to DATABASE_URL or inspect existing database records. Each match is rolled back after validation.

For persistent imports, TACTIQ defaults to the SQLite file `data/tactiq.sqlite3`. No database server is required. Clear any previous DATABASE_URL override to use the default. A custom SQLite file URL may be set in the current terminal.

```cmd
set "DATABASE_URL="
.venv\Scripts\python.exe -m alembic upgrade head
.venv\Scripts\python.exe -m backend.tactiq_db.load
.venv\Scripts\python.exe -m backend.tactiq_db.load
```

The second import should report `existing`. Use repeated --match arguments to select matches. --storage points to the directory containing processed/<match_id>/canonical-v2.json. The CLI emits JSON summaries and exits nonzero if any match fails. Persistent imports require a SQLite file URL.

## Import order and validation

The loader inserts competitions, seasons, competition-season links, teams and players first. It then inserts matches, lineups, position intervals, events, passes, shots, substitutions and event links. An ingestion run records the source revision, versions, fingerprint and provenance.

Canonical IDs and relationships are checked before writing. The loader checks match membership, specialized event references, duplicate keys and link targets. It compares all match-scoped rows and shared records with canonical values. Missing values remain SQL NULL where applicable. Database constraints provide another check.

## Transactions and repeat imports

Each match uses one transaction. A validation or integrity failure rolls back that match. Earlier successful matches remain committed. The loader never updates or deletes existing records.

A repeat import checks the revision, canonical fingerprint, source checksums and stored rows. Matching data returns existing counts. Conflicting shared IDs, changed source data or a match without a completed run stop the import. Investigate the conflict before using a separate database or an explicitly reviewed replacement process. No replacement workflow is implemented.

Counts describe source rows and inserted or existing rows per table. Dry-run inserted counts describe changes that would be made. The CLI reports would_import for those matches.

## Verification and limits

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Tests use isolated SQLite databases and include a file-backed migration, import and repeat-import check. The database file and source snapshots stay outside Git.
