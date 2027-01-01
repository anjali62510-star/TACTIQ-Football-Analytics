# Multi-match coverage and scalability

## Selection

Team scouting, player scouting, opposition analysis and comparisons use a shared analytical window guard. The default is 200 distinct matches. Set `TACTIQ_ANALYTICAL_MATCH_LIMIT` to an integer from 1 to 500 in the API process to change the limit. Invalid settings fail explicitly. The hard ceiling protects memory and request time. The 100-match limit previously served as an operational guard, not a statistical threshold.

Filters determine eligibility before explicit IDs are checked. Duplicate and out-of-scope IDs fail. An omitted selection means the entire eligible scope and fails if over the limit. Comparison's explicit sample_limit selects the latest listed matches per entity before the guard; it is not pagination. Response pagination never defines the analytical window. Catalog pages have a separate maximum of 200 rows. The scouting UI shows the configured limit and asks users to narrow large catalogs.

A 132-match competition window fits the default guard. Team and player scopes are typically subsets of a competition. Competition intelligence is a separate path and does not use this guard. Full-season runtime and memory have not been validated.

## Recurrence

Team scouting describes repeated observations. It cannot establish persistent tactical characteristics, coaching intent or causation from event data. A finding requires at least two distinct reconciled eligible matches, at least 60% matching among eligible matches and at least 80% eligible coverage of the selected window by default. Thresholds are screening choices, not statistical significance. Findings carry match IDs, source revision, snapshot fingerprint and the metric values used. Missing values are excluded from eligibility, and insufficient coverage suppresses findings. Descriptive confidence is never a high-confidence style claim.

| Signal | Match rule |
| --- | --- |
| Higher / lower shots | At least 10 / at most 8 eligible shots. |
| Half shot difference | More shots in period 1 or 2 than the other, excluding extra time and shootouts. |
| Leading passing channel | Unique largest directed lateral channel among mapped attempts, at least 10 mapped passes and 85% coordinate coverage. |
| Leading progression zone | Unique largest start zone among classified progressive passes, at least 5 identified passes and 85% coordinate coverage. Unknown progression can prevent eligibility. |
| Defensive volume | Recorded tackles plus interceptions at least 12. Counts depend on opportunities. |
| xG range | Maximum minus minimum supplied match xG at least 0.75. This is variation, not recurrence. |

Ties do not establish a leading spatial bin. The 120 × 80 event grid is divided into thirds for zones and lanes. Evidence event IDs are bounded examples of the corresponding bin, not every contributing event. Thresholds can be inspected in `scouting_trends.py`. Evidence references are checked against the selected rows. No tracking or off-ball movement is inferred.

## Source coverage

Retrieval metadata records a pinned source and checksum. Parsing and normalization are separate stages. New snapshots record parsed, normalized and unique event counts bound to the match and event checksum. Canonical loading checks these counts and rejects discrepancies. Existing snapshots and databases are not retroactively rewritten. Legacy records remain unverified.

Source reconciliation means the normalized records agree with the parsed file. A truncated but valid upstream file may still reconcile. No independent expected event count is available from the pinned match catalog, so upstream event coverage remains unknown. Matching fingerprints establish identity, not completeness.

| Match source status | Analytical treatment |
| --- | --- |
| `source_reconciled` | Parsed counts reconcile with normalized records. Eligible for descriptive metrics and recurrence subject to metric-specific checks. Upstream completeness remains unknown. |
| `unverified` | Legacy records with observed events and no reconciliation block. Descriptive metrics are available with disclosure. Excluded from recurrence and metric rankings. |
| `inconsistent` | Parsed and normalized counts or metadata disagree. Event-derived metrics are unavailable. |
| `unavailable` | Source or event collection is unavailable. Event-derived metrics are unavailable. |

A reconciled empty file does not establish a complete match. Analytics require a usable event collection. Zero shots or actions within a usable collection are valid observations when classifications permit them. Missing values remain null. A conflicting or partial load must be rejected and recovered into isolated storage using the documented ingestion workflow.

Match-level source status and metric eligibility are separate. Aggregate responses report selected, reconciled, legacy, inconsistent and unavailable match counts. Observed event counts cover only matches with a known usable source count. A null count means no count was available. Metric eligibility also depends on required fields and classifications. Score-derived metrics can remain available independently of event coverage.

Team recurrence uses reconciled matches with the required metric values. The default minimum is two eligible matches and 80% of the selected window, with at least 60% of eligible matches matching the rule. Player recurrence requires two reconciled confirmed appearances and 80% of confirmed appearances, with a positive value in each eligible appearance. Unknown appearances suppress player recurrence. Opposition contributor thresholds require reconciled source records and confirmed participation. These rules describe the selected sample and cannot establish persistent style.

Metric rankings place unreconciled or incomplete rows after eligible rows and mark them unranked. Comparisons retain descriptive values with explicit coverage warnings. Per-90 rates require complete estimated time for confirmed appearances and a valid total. Missing observations never count as negative observations. AI packets retain single-match provenance and rule scope, and confidence remains Limited. Deterministic findings remain available without an AI provider.

## Request-local reuse

The synchronous analytical request owns a bounded cache of up to 16 canonical snapshots and 64 derived match calculations. Keys include the session, transaction and match ID for snapshots, and document identity, completeness flag and calculation name for derived results. Values are read-only by convention. SQLAlchemy flush, ORM/Core write execution, commit and rollback clear the active scope. A new request starts empty, so subsequent ingestion is visible on the next request. Direct connection writes inside an active scope require explicit invalidation. Thread ownership prevents shared mutable caches across threads. No process-wide analytical cache or external service is required.

## Measurement

Run `python -B -m scripts.benchmark_multimatch <existing-sqlite-path> --repeats 3` from the repository root. The script opens SQLite read-only with immutable mode, measures wall time in one session and compares uncached and request-scoped outputs. It reports each repeat and median. It does not measure HTTP latency, cold disk I/O or concurrent production load. Use a closed, stable database with immutable mode. The isolated 12-match pilot cannot prove 132-match performance. Full-season benchmarks and memory profiling remain pending.

## Pilot measurements

Windows 11, Python 3.12.10, 12 isolated WSL matches, team 968 and player 5000. Three wall-time repeats per case in a read-only SQLite session. Values below are medians in milliseconds. The uncached column disables request reuse in the current implementation. Results are local measurements and vary by machine.

| Case | Uncached | Request-scoped |
| --- | ---: | ---: |
| Reconstruct 12 snapshots | 3933.06 | 3886.98 |
| Team profile | 642.75 | 654.25 |
| Player profile | 633.49 | 698.79 |
| Team comparison | 1214.11 | 1068.10 |
| Team scouting | 806.11 | 833.38 |
| Player scouting | 698.20 | 677.75 |
| Opposition | 2012.83 | 901.07 |
| Single-match insights | 76.21 | 75.46 |
| Three reads of one snapshot | 712.70 | 218.75 |

All nine outputs matched between modes. Before implementation, three-run medians were 3727.91 ms for 12 snapshots, 701.87 ms for the team profile, 699.21 ms for the player profile, 1145.41 ms for comparison, 772.45 ms for team scouting, 663.30 ms for player scouting, 2394.71 ms for opposition and 256.22 ms for three snapshot reads. Those measurements precede the changes and are subject to normal timing variation. Single-pass reconstruction and analytics remain the main costs. Several individual paths showed no improvement.
