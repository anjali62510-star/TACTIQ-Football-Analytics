"""Data quality API contracts."""
from typing import Literal
from typing import Any
from pydantic import BaseModel

Severity = Literal["critical", "warning", "informational"]
Entity = Literal["competition", "season", "match", "team", "player", "event", "ingestion_run"]


class Coverage(BaseModel):
    present: int
    total: int


class Issue(BaseModel):
    id: str
    rule: str
    severity: Severity
    description: str
    entity: str
    match_id: int | None
    count: int
    source_ids: list[str]
    investigation: str
    detected_at: str


class Audit(BaseModel):
    match_id: int
    events: int
    players: int
    shots: int
    passes: int
    missing_xg: int
    unknown_shots: int
    unknown_passes: int
    missing_location: int
    missing_player: int
    source_revision: str | None
    declared_complete: bool
    source_coverage: str = "unverified"
    reconciliation: dict[str, str]
    modules: dict[str, dict[str, int | bool | None]]


class Report(BaseModel):
    run_id: str
    generated_at: str
    rules_version: str
    match_id: int | None
    match_ids: list[int]
    severity_counts: dict[str, int]
    issues: list[Issue]
    audits: list[Audit]
    limitations: list[str]
    rules: dict[str, str]


class RunSummary(BaseModel):
    run_id: str
    generated_at: str
    rules_version: str
    match_id: int | None
    match_ids: list[int]
    severity_counts: dict[str, int]
    comparison: dict[str, str | int] | None


class QualityOverview(BaseModel):
    counts: dict[str, int]
    coverage: dict[str, Coverage]
    source_revisions: list[str]
    ingestion_status: dict[str, int] | None
    matches_with_provenance: int
    latest_ingestion_at: str | None
    latest_run: RunSummary | None


class IssuePage(BaseModel):
    items: list[Issue]
    total: int
    limit: int
    offset: int
    run_id: str | None


class RunPage(BaseModel):
    items: list[RunSummary]
    total: int
    limit: int
    offset: int


class ModuleReliability(BaseModel):
    module: str
    source_matches: int
    sample_size: int
    available_observations: int
    missing_required_fields: int | None
    unavailable_classifications: int | None
    calculation_available: bool | None
    methodology: str
    limitations: list[str]


class Reliability(BaseModel):
    run_id: str | None
    modules: list[ModuleReliability]
    limitations: list[str]


class ProvenanceRecord(BaseModel):
    identifiers: dict[str, str | int | None]
    source: dict[str, Any] | None
    links: list[dict[str, str]]
    methodology: list[str]


class Provenance(BaseModel):
    entity_type: Entity
    entity_id: str
    records: list[ProvenanceRecord]
    total: int
    limit: int
    offset: int
