# TACTIQ API

## Architecture

The FastAPI application lives in `backend/tactiq_api/`. The application registers versioned routes, settings and exception handlers. Routers validate HTTP parameters and delegate to read services. Pydantic schemas serialize responses. A request-scoped SQLAlchemy session reads the existing relational schema and closes after each request.

Analytics services reconstruct one match's canonical-shaped records from the database and call the existing Days 8–12 analytics functions. Calculations remain in the analytics package. Source metadata identifies the stored ingestion revision when available. Metrics can contain nulls or incomplete coverage indicators. Timeline entries come from recorded events, including goals, substitutions and cards.

## Coverage conventions

Aggregate responses include source coverage where applicable. `selected_matches`, `reconciled_matches`, `unknown_matches`, `incomplete_matches` and `unavailable_matches` describe match-level source status. `observed_events` is nullable and `event_count_known_matches` identifies its scope. `upstream_completeness` remains `unknown`, including for reconciled parsed files.

Team and player aggregates also expose `metric_eligible_matches`. Comparison sample contexts include coverage and warnings. Scouting metrics report their own eligible match counts. A null metric or rate indicates unavailable inputs or a missing denominator. Rule-level `coverage_complete` describes the rule inputs only. See [coverage methodology](../methodology/multi-match-coverage.md) for ranking, recurrence and AI limits.

## Local setup

From the repository root in PowerShell, using the project's Python environment

```powershell
python -m pip install -r requirements-api.txt
Remove-Item Env:DATABASE_URL -ErrorAction SilentlyContinue
python -m alembic upgrade head
python -m backend.tactiq_db.load
python -m uvicorn backend.tactiq_api.app:app --reload
```

The commands select the default local SQLite file, apply migrations and load existing canonical snapshots. See the [database workflow](../database/loading.md). The API does not create tables or import data.

`DATABASE_URL` optionally selects a different SQLite file. Optional `TACTIQ_SERVICE_NAME` sets the service name. Settings are read from the process environment. Health and methodology do not require a database. Health reports application availability only.

Interactive documentation is available at `http://127.0.0.1:8000/docs` and the OpenAPI schema at `/openapi.json`.

## Endpoints

All paths below start with `/api/v1`.

| GET path | Purpose |
| --- | --- |
| `/health` | Service status and version |
| `/competitions` | Available competitions |
| `/competitions/{competition_id}/seasons` | Seasons for a competition |
| `/matches` | Match catalog |
| `/matches/{match_id}` | Match details |
| `/matches/{match_id}/events` | Recorded events |
| `/matches/{match_id}/metrics` | Team, player, shot and passing analytics |
| `/matches/{match_id}/shots` | Shot analytics and map records |
| `/matches/{match_id}/passing-network` | Directed weighted edges and nodes |
| `/matches/{match_id}/timeline` | Recorded goals, substitutions and cards |
| `/methodology` | Metric definitions and limitations |

## Pagination and filters

Catalogs, events, timelines and network edges accept `limit` (1–200, default 50) and `offset` (zero or greater, default 0). Pages contain `items`, `total`, `limit` and `offset`.

Match filters are `competition_id`, `season_id`, `team_id` and `date` (YYYY-MM-DD). Event filters are `team_id`, `player_id`, `event_type` (source name) and `period` (1–5). Match and event IDs are source IDs.

```text
GET /api/v1/health
GET /api/v1/matches?team_id=123&limit=10
GET /api/v1/matches/{match_id}/events?event_type=Shot&limit=20
GET /api/v1/matches/{match_id}/passing-network?limit=20
```

Example health response

```json
{"status":"ok","service":"TACTIQ API","version":"1.0.0"}
```

## Errors

Errors use an `error` object with `code`, `message` and optional `details`. Missing resources return 404, invalid parameters 422, unavailable database connections 503, and unexpected failures 500. An empty collection returns 200 with an empty page.

```json
{"error":{"code":"not_found","message":"Match not found.","details":null}}
```

## Limitations

Analytics currently load the records for one match into memory per request. Network edges are paginated after calculation. Source provenance depends on an ingestion-run record. Event coordinates and pass-origin averages describe recorded actions, without continuous player tracking. Consult the [methodology](../methodology/metrics.md) for definitions and missing-data policies.

API tests use isolated SQLite and a local snapshot when available. Persistent SQLite and the match workspace are covered by integration tests. See [Match workspace](../frontend/match-workspace.md).

See [integration validation](integration-validation.md) for real-match checks, performance observations and frontend consumption guidance.

Match list and detail responses include nullable `home_team_name`, `away_team_name`, `competition_name` and `season_name` fields.

## Match tactical insights

`GET /api/v1/matches/{match_id}/insights` returns deterministic observations from the stored match snapshot. Optional filters are `category` (attacking, passing, defensive, match_control, player), `team_id`, `player_id` and `significance` (notable, strong). Pagination uses `limit` (1–200, default 50) and `offset` (default 0).

The response includes `match_id`, `source`, `rule_version`, `thresholds`, `warnings`, `items`, `total`, `limit` and `offset`. Each item carries evidence values, units, dataset references, optional event IDs and formulas, sample information and limitations. Filters apply before pagination. A missing match or a team/player outside the match returns 404. Invalid filter values return 422. No qualifying rules returns an empty page.

```text
GET /api/v1/matches/3869685/insights?category=player&limit=10
```

See [tactical insights methodology](../methodology/tactical-insights.md) and [Match Center insights](../frontend/tactical-insights.md).


### Advanced insight evidence

The existing endpoint also returns advanced rules under `tactical-advanced-1` and the `tactical-rules-2` rule set. Existing rule IDs and versions remain stable. Optional fields include `methodology`, `coverage` and `distribution` on insights and `zone` on evidence rows. Distribution rows contain `entity_id`, `zone`, `count`, `completed`, `share` and `denominator`. A null completed count indicates unknown outcomes. Coverage flags describe the required sample and can be false for explicitly bounded or mapped subsets. Filters and pagination apply to the combined deterministic result.

See [advanced rule definitions](../methodology/tactical-insights.md#advanced-rules) for thresholds, coordinate boundaries and missing-data policy.

## On-demand AI explanation

`POST /api/v1/matches/{match_id}/insights/{insight_id}/explanation` accepts no body or query parameters. The server retrieves the deterministic insight and constructs its own evidence packet. Invalid IDs return 422 or 404. A 200 response has `status` of `generated` or `insufficient_evidence`, `explanation`, `message` and `evidence_fingerprint`. The explanation is null when evidence is insufficient.

Provider configuration failures return 503, throttling and provider rate limits 429, timeouts 504, and invalid or failed provider responses 502. Errors follow the existing error envelope. No provider call occurs on ordinary insight GET requests. See [AI explanations](../methodology/ai-explanations.md) for the response fields and configuration.

## Workspace endpoints

All paths below start with `/api/v1`.

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/workspace/dashboard` | Scoped imported counts, competition-season catalog, recent matches and latest recorded quality summary |
| GET | `/workspace/search?q=...` | Bounded grouped search across competitions, teams, players and matches |
| GET | `/data-quality/overview` | Coverage and latest quality run |
| POST | `/data-quality/validate` | Run deterministic checks and save a separate report |
| GET | `/data-quality/issues` | Filter validation findings |
| GET | `/data-quality/validation-runs` | Page report history and comparisons |
| GET | `/data-quality/reliability` | Inspect analytics module inputs |
| GET | `/data-quality/provenance/{entity_type}/{entity_id}` | Follow stored source identifiers |
| GET | `/data-quality/report` | Export JSON or CSV |

Dashboard accepts positive `competition_id` and `season_id` filters. Unknown IDs or a season outside the competition return 404. Catalog entries are competition-season combinations represented by stored matches. Recent match results are limited to six.

Search requires a trimmed query of at least two characters and at most 100 characters. `kind` selects all, competition, team, player or match. `limit` ranges from 1 to 20 per selected type. `has_more` signals additional matches. Search escapes SQL wildcard characters and matches text substrings and source IDs. It does not fetch entire directories.

All routes use existing JSON error envelopes. Invalid parameters return 422. Empty result groups remain present with empty item lists. See [data quality contracts](data-quality.md), [product integration](../frontend/product-integration.md).
