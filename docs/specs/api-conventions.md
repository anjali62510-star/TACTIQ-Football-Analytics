# API response conventions

The implemented API is under `/api/v1`. See [the API guide](../api/overview.md) and the running OpenAPI documentation for exact routes and schemas.

## Collections and filtering

Paginated resources return `items`, `total`, `limit` and `offset`. Limits are validated per route, generally 1–200. Filters apply before pagination. Stable source identifiers and explicit sorting support reproducible navigation.

## Errors

Errors use an `error` object with `code`, `message` and optional `details`. Invalid parameters return 422 with field locations and messages. Unknown resources return 404. Database unavailability returns 503. Unexpected errors return a generic 500 message.

## Source and metrics

Response shapes vary by resource. Analytics responses include relevant source metadata and versioned metric results where available. Preserve null values and coverage indicators. A missing metric is not zero. Reports describe imported matches within the requested scope.

Deterministic insights reference metric evidence. Optional AI explanations are requested separately and validated against that evidence. Provider failures return sanitized errors while deterministic insights remain accessible.
