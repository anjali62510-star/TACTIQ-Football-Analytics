# Architecture

TACTIQ will use a modular monolith with a React and TypeScript client, a FastAPI backend and PostgreSQL storage.

## Planned data flow

StatsBomb JSON → validation and normalization → PostgreSQL → deterministic analytics → evidence-linked insights → API → browser.

Keep source identifiers, source revision and calculation versions so results can be reproduced. Ingestion will be a separate command-line workflow. The API will serve prepared analytical results and metadata. The frontend will distinguish measured statistics from interpretations.

The architecture is planned. Day 1 contains documentation and directory foundations only.
