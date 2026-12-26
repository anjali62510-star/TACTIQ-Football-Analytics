# Database schema and migrations

TACTIQ defines a PostgreSQL schema using SQLAlchemy 2 and Alembic. Day 6 creates the schema foundation. Day 7 adds a snapshot loader. No database deployment is included.

## Entities and keys

| Table | Key and purpose |
|---|---|
| competitions, seasons | Source integer IDs. |
| competition_seasons | Composite competition and season key. |
| teams, players | Source integer IDs and optional names. |
| matches | Source match ID, competition-season reference and home/away teams. |
| lineups | Match, team and player key. A unique match/player pair prevents duplicate membership. |
| position_intervals | Match, player and ordinal key. References the lineup. |
| events | Match and source UUID key. Optional player, team, possession and location fields remain nullable. |
| passes, shots | Match/event key references the generic event. |
| substitutions | Match/event key and optional lineup player references. |
| event_links | Match, source event, target event and kind key. |
| ingestion_runs | Internal UUID key, match reference, revision, versions, fingerprint and provenance. |

Events preserve source ordering, period, timestamp and elapsed milliseconds. The match/index pair is unique. Match teams must differ. Shot xG must be null or between zero and one. Position ordinals and elapsed time cannot be negative.

A player reference on an event uses the match/team/player lineup key. Pass recipients and substitution players reference match lineups. Application-level validation must also check recipient team membership and match participation for team-only events. Event link targets use a deferred foreign key. Future import must resolve links or explicitly report unresolved source links before persistence.

## Indexes and JSON

Indexes cover competition-season matches, player lineups, event type and period/time within a match, event players, pass recipients, link targets and ingestion runs by match. Primary keys cover other leading-key lookups.

PostgreSQL uses JSONB for flexible source attributes, outcomes, coordinates and provenance. Python None maps to SQL NULL. SQLite uses JSON for isolated tests. No continuous tracking is stored.

## Configuration

Use Python 3.12 and install the database dependencies in a local environment.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-db.txt
```

Set DATABASE_URL in the current terminal to your own PostgreSQL connection URL using the SQLAlchemy driver prefix `postgresql+psycopg://`. Keep credentials private. The application reads the environment variable directly. It does not load .env automatically.

## Migration commands

Run from the repository root after setting DATABASE_URL.

```powershell
.\.venv\Scripts\python.exe -m alembic current
.\.venv\Scripts\python.exe -m alembic upgrade head --sql
.\.venv\Scripts\python.exe -m alembic upgrade head
```

The last command changes the configured database. Confirm the target and backup before running it.

Downgrade removes the initial schema and its data. Use only on a disposable database or after a verified backup.

```powershell
.\.venv\Scripts\python.exe -m alembic downgrade base
```

No migration runs automatically on import or application startup.

## Verification

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Tests use temporary SQLite databases with foreign keys enabled for relationship checks. Alembic upgrade/downgrade and metadata parity are tested in isolation. Offline PostgreSQL SQL generation checks UUID, JSONB and deferred constraints. A live PostgreSQL migration and PostgreSQL-specific runtime behavior remain unverified.

See [database loading](loading.md) for import commands.
