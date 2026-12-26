# Canonical database loading

The loader reads local canonical v2 exports and writes the existing SQLAlchemy schema. It does not fetch data, calculate metrics or run migrations automatically.

## Workflow

Run from the repository root with the database environment installed. Generate canonical exports first if needed.

```powershell
.\.venv\Scripts\python.exe -m backend.tactiq_ingest.canonical
.\.venv\Scripts\python.exe -m backend.tactiq_db.load --dry-run
```

Dry runs use disposable in-memory SQLite with foreign keys enabled. They do not connect to DATABASE_URL or inspect existing database records. Each match is rolled back after validation.

For PostgreSQL, privately set DATABASE_URL in the current terminal and apply the migration to the intended database first. Confirm the target and backup before upgrading.

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m backend.tactiq_db.load
.\.venv\Scripts\python.exe -m backend.tactiq_db.load --match 3869685
```

Use repeated --match arguments to select matches. --storage points to the directory containing processed/<match_id>/canonical-v2.json. The CLI emits JSON summaries and exits nonzero if any match fails.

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

Tests use isolated SQLite. PostgreSQL UUID, JSONB, deferred constraints and transaction behavior still need a live PostgreSQL import test. SQLite verification does not establish PostgreSQL runtime compatibility. Source snapshots remain outside Git.
