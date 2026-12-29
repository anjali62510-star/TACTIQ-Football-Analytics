# Data guidance

Source [StatsBomb Open Data](https://github.com/hudl/open-data). Selected competitions, seasons and matches are available as JSON. Event-specific 360 snapshots exist for selected matches.

The local workflow stores raw source files under `data/raw/` and canonical exports under `data/processed/`. These directories and SQLite databases are excluded from Git. Record source revision, match IDs and checksums when preparing data.

StatsBomb requests attribution and use of its logo when publishing, sharing or distributing analyses. Review the [repository terms](https://github.com/hudl/open-data#terms--conditions), [license](https://github.com/hudl/open-data/blob/master/LICENSE.pdf) and [media pack](https://statsbomb.com/media-pack/) before publication. Do not assume commercial rights. Obtain appropriate permissions for any intended commercial use.

See [ingestion](../docs/ingestion-workflow.md) and [database loading](../docs/database/loading.md). Event data does not provide continuous optical tracking.
