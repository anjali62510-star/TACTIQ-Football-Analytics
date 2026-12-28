# Data Quality workspace

Open **Data Quality** in Reference or navigate to `/#data-quality`. The workspace uses the existing Electric Sports-Tech design system.

## Workflow

Overview displays imported counts, source revisions, field coverage and the selected run's per-match coverage. Enter a match ID to validate one match or leave it blank for the dataset. Validation runs on demand and saves a separate report. The latest run is used initially.

Issues supports severity, text search and sorting with pagination. Reliability shows audited module inputs and calculation availability. Provenance looks up source IDs and links to existing match and profile pages. Run history lets users select a prior report and inspect comparable changes. JSON and CSV exports use the selected run.

Loading, empty, failure and retry states use shared components. Tabs support keyboard navigation. Coverage bars include numeric labels. Cards and filters wrap on narrow screens, and tables scroll within their containers. Missing values remain visible as unavailable.

See the [API](../api/data-quality.md) and [methodology](../methodology/data-quality.md) for rule definitions and limitations.
