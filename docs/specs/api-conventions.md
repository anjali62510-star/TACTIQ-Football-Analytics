# API response conventions

These conventions describe the planned FastAPI interface. No endpoints are implemented on Day 2.

## Resources

Use /api/v1 as the base path. Resource routes use stable source IDs where appropriate, for example /matches and /matches/{id}/metrics. Query filters must have documented types and defaults. Use ISO 8601 dates and timestamps with timezone offsets where applicable.

## Responses

Collection responses contain data, pagination and meta. Single-resource responses contain data and meta. Empty collections return an empty array. Missing resources return 404. Unavailable metrics use null with a reason where useful.

Pagination contains limit, offset and total. Use a stable documented sort with an ID tie-breaker. Cap limit and reject negative offsets. Pagination applies after filtering.

## Metadata

Meta includes source name, source revision and relevant match IDs or a source reference. Analytical responses include metric version, filters and sample size or denominator where applicable. Include normalization version when relevant. Avoid implying a result covers matches that were not ingested.

## Validation errors

Return 422 for invalid query parameters or request fields. Provide a consistent error object with a code, message and field-level details. Return 404 for unknown resources and 500 for unexpected failures with a generic message. Document expected errors in the API schema.

## Evidence

Insight responses identify their kind as deterministic observation or AI interpretation. Include metric references, filters, calculation versions and relevant event IDs where available. Keep measured values in structured fields. Interpretations must not introduce unsupported numbers or assert tactical intent as fact.
