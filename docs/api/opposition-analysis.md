# Opposition Analysis API

All routes use the /api/v1 prefix and read imported records.

| Route | Purpose |
| --- | --- |
| GET /teams/{team_id}/scouting-matches | Paginated historical match catalog |
| GET /opposition/{team_id} | Scouting metrics, coverage, contributors and source-match observations |
| GET /opposition/{team_id}/brief | Structured preparation brief for print and PDF |
| POST /matches/{match_id}/insights/{insight_id}/explanation | Existing validated optional AI explanation |

The opposition routes accept competition_id, season_id, side (home or away), and repeated match_id parameters. Omitting match_id selects all matches in scope. Explicit IDs must be distinct and belong to the opponent and scope. The analytical scope limit defaults to 200 matches and is configurable up to 500. Contributors require reconciled source records. Match observations include source coverage. Invalid filters and selections return 422. The catalog accepts limit and offset.

The analysis response includes available_matches, the typed scouting report, venue summaries, conversion, defensive distributions, contributors, source-match observations and limitations. Scouting findings include match IDs, metric values, coverage, source revisions and fingerprints. Null indicates unavailable data. The brief uses the existing section and table conventions.

AI requests accept no body or query parameters. Only a source-match insight returned by the existing insight engine can be explained. Missing provider configuration returns an unavailable error while the deterministic analysis remains accessible. See [methodology](../methodology/opposition-analysis.md).
