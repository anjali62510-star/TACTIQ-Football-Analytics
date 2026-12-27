# Intelligence Brief

The Intelligence Brief combines a stored StatsBomb match with existing deterministic analytics and tactical rules. Select a match, choose sections and generate the report. Changing the match clears the previous report. Refresh reads the stored data again.

## Data flow

The read-only `GET /api/v1/matches/{match_id}/intelligence-brief` endpoint loads one canonical match snapshot and its ingestion provenance. It uses existing team, player, shot, passing, network and insight calculations. The response contains match context, source metadata, a report version and ordered sections. Repeated `section` query parameters restrict the returned sections. Invalid section names return 422 and missing matches return 404.

The frontend requests the report once per generation. Section controls filter the returned report locally. The preview and PDF share the same view model. Generating a report never calls an AI provider.

## Sections

| Section | Contents |
| --- | --- |
| Executive summary | Source score and a selected deterministic observation with supporting evidence |
| Match statistics | Source goals, shots, shots on target, supplied xG and non-penalty xG, classified pass completion |
| Attacking analysis | Existing shot outcome and xG summaries |
| Passing and progression | Classified completion, progressive totals and coverage, network pass counts |
| Defensive analysis | Recorded tackles, interceptions, recoveries, clearances, blocks and fouls, including unattributed team actions |
| Player contributions | Up to eight players ordered by recorded goals, assists, key passes, tackles and interceptions |
| Tactical findings | Up to eight distinct rule findings with evidence, references, sample sizes and limitations |
| AI explanations | Up to three selected findings, with individual on-demand generation |
| Methodology and limitations | Source, versions, coverage warnings and event-data limitations |

The contribution ordering is a display selection. It provides no player rating. Findings prioritize existing significance and include category diversity. See [tactical insights](tactical-insights.md), [metrics](metrics.md), [passing](passing-analytics.md) and [AI explanations](ai-explanations.md) for definitions.

## Evidence and missing data

The report preserves source revision and snapshot fingerprint. Finding IDs, rule versions, selected event references and formulas remain visible. Evidence IDs can be a subset of the events counted by a rule. Missing values are shown as unavailable. Progressive totals remain unavailable when classification is incomplete. Passing completion uses classified attempts. Goals use the source match score. Event metrics exclude shootout kicks.

AI explanations use the existing validated endpoint and are requested individually. Provider failures leave the deterministic report usable. Hypotheses cannot establish causation or player intent. Event locations and passing networks provide no continuous tracking.

## Print and PDF

Print uses the browser print dialog with a report-specific print stylesheet. Download PDF lazily loads jsPDF and AutoTable, formats the selected view model into paginated tables and text, and adds page numbers. Only explanations already generated in the preview appear in the export. Unrequested explanations are labeled as such. Export errors can be retried.

The built-in PDF font supports Latin text. Unsupported glyphs are replaced with question marks. Browser downloads are generated locally. AI generation follows the separate provider policy.

## Limitations

The report uses local SQLite development data and does not modify match records. It is designed for a small imported match archive. Assembly performs existing analytics in memory and may be slow for larger matches. PDF content and pagination are covered by generated-stream checks and browser downloads. The report provides no continuous tracking, predictive ratings or independently verified tactical causation.
