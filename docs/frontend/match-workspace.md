# Match workspace

## Local setup

Use Python with the project virtual environment, Node.js 24 and pnpm 11.25.0. Run the commands from the repository root unless noted.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-api.txt
```

Skip environment creation if `.venv` already exists. The default SQLite file is `data/tactiq.sqlite3`. The separate `tactiq-dev.db` file is not the default. The API and loader refuse a missing file, so an incorrect path cannot silently create a replacement.

For an existing database, confirm the path and make a backup before migration. Apply migrations to a new or backed-up, intended database only

```powershell
Remove-Item Env:DATABASE_URL -ErrorAction SilentlyContinue
.\.venv\Scripts\python.exe -m alembic upgrade head
```

For a new database, import the existing local canonical snapshots after migration

```powershell
.\.venv\Scripts\python.exe -m backend.tactiq_db.load
```

Repeated imports verify existing records and do not overwrite them. Snapshot files must already exist under `data/processed/`. See [loading](../database/loading.md). The loader does not download data.

Start the API from the repository root

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.tactiq_api.app:app --reload
```

In a second terminal

```powershell
Set-Location frontend
pnpm install --frozen-lockfile --ignore-scripts
pnpm dev
```

Open the Vite URL. Select a match to open its Match Center. The default archive contains Argentina–France (3869685), Argentina–Croatia (3869519) and France–Croatia (8658) when the supplied local database is present.

## Configuration

`DATABASE_URL` optionally selects a different SQLite file URL. Relative paths resolve from the backend working directory. Use forward slashes in Windows SQLAlchemy URLs. Environment variables are read from the process. The backend does not automatically load the example file.

The frontend defaults to `/api/v1`. Set `VITE_API_BASE_URL` in the frontend environment to change the API path. The Vite development and preview proxy forwards `/api` to `http://127.0.0.1:8000`. Set `TACTIQ_DEV_API_TARGET` in the frontend environment to change the target. A deployed static build needs an HTTP host that serves the API on the same origin. Cross-origin integration is not configured.

## Verification

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -q
Set-Location frontend
pnpm typecheck
pnpm test
pnpm build
pnpm test:e2e
```

The browser test starts its own API and Vite processes on ports 18000 and 14173. It requires the populated local database and Edge at the standard Windows location. Optional `TACTIQ_PYTHON` and `TACTIQ_BROWSER_PATH` select executable paths. `TACTIQ_SCREENSHOT_DIR` optionally saves screenshots to an existing directory. Tests use a simulated incomplete response only to verify unavailable-value rendering.

## Metrics and limits

The center displays backend-calculated values. Passing completion divides completed passes by classified passes. Unclassified outcomes are excluded. Shot and xG metrics exclude shootouts. Null values are displayed as unavailable, while numeric zero remains zero. The source match score is shown without inferring a shootout winner.

StatsBomb events provide action locations and do not provide continuous optical tracking. Full shot maps, passing networks, profiles and other workspace pages remain planned. PostgreSQL and Docker are not required.
