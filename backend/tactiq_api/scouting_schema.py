"""Typed cross-match scouting responses."""
from datetime import date
from typing import Literal
from pydantic import BaseModel
from .context_schema import SampleContext

Number = int | float

class ScopeMatch(BaseModel):
    match_id: int
    date: date | None
    competition_id: int
    season_id: int
    competition_name: str | None
    season_name: str | None
    side: Literal["home", "away"]
    opponent_id: int
    opponent_name: str | None

class MatchPage(BaseModel):
    selection_limit: int = 200
    items: list[ScopeMatch]
    total: int
    limit: int
    offset: int

class MetricAggregate(BaseModel):
    total: Number | None
    per_match: Number | None
    eligible_matches: int
    selected_matches: int

class SpatialBin(BaseModel):
    count: int
    event_ids: list[str]

class SpatialMatch(BaseModel):
    total: int | None
    mapped: int | None
    complete: bool
    bins: dict[str, SpatialBin]

class SpatialSummary(BaseModel):
    counts: dict[str, int]
    total: int | None
    mapped: int | None
    eligible_matches: int
    selected_matches: int

class MatchAnalysis(ScopeMatch):
    observed_events: int | None = None
    source_coverage: str = "unverified"
    source_revision: str | None
    snapshot_fingerprint: str | None
    metrics: dict[str, Number | None]
    spatial: dict[str, SpatialMatch | dict[str, int] | None]
    warnings: list[str]

class EvidenceRef(BaseModel):
    match_id: int
    source_revision: str | None
    snapshot_fingerprint: str | None
    metric: str
    value: Number
    matches_rule: bool
    event_ids: list[str] = []

class TrendFinding(BaseModel):
    qualification: str = "descriptive_variation"
    confidence: str = "descriptive"
    thresholds: dict[str, int | float] = {}
    kind: Literal["recurrence", "variation"]
    rule_id: str
    title: str
    team_id: int
    sample_size: int
    matching_matches: int
    coverage: dict[str, int]
    evidence: list[EvidenceRef]
    methodology: str

class Exclusion(BaseModel):
    match_id: int
    reason: str

class ScoutingReport(BaseModel):
    sample_context: SampleContext | None = None
    team_id: int
    team_name: str | None
    version: str
    scope: dict[str, int | float | str | None]
    selected_matches: int
    excluded_count: int
    exclusions: list[Exclusion]
    competitions: list[dict[str, int]]
    metrics: dict[str, MetricAggregate]
    derived: dict[str, Number | None]
    variability: dict[str, dict[str, Number] | None]
    fingerprint: dict[str, SpatialSummary | dict[str, int] | None]
    matches: list[MatchAnalysis]
    findings: list[TrendFinding]
    warnings: list[str]
