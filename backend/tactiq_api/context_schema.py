"""Additive response models for descriptive comparison context."""
from pydantic import BaseModel
from typing import Literal


class SourceCoverage(BaseModel):
    selected_matches: int
    usable_matches: int
    reconciled_matches: int
    unknown_matches: int
    incomplete_matches: int
    unavailable_matches: int
    observed_events: int | None
    event_count_known_matches: int
    upstream_completeness: Literal["unknown"]


class Exposure(BaseModel):
    selected_matches: int
    confirmed_appearances: int
    unknown_appearances: int
    estimated_seconds: float | None
    time_complete: bool
    timed_appearances: int
    per_90: dict[str, float | None]


class Opponent(BaseModel):
    id: int
    name: str | None
    matches: int


class SampleContext(BaseModel):
    coverage: SourceCoverage | None = None
    selected_matches: int
    context_matches: int
    unknown_appearances: int
    home: int
    away: int
    unknown_venue: int
    unknown_opponents: int
    opponents: list[Opponent]
    dates: list[str]
    undated: int
    missing_provenance: int
    source_reconciliation: dict[str, int] = {}
    event_coverage: Literal["unverified"]


class ContextWarning(BaseModel):
    code: str
    message: str


class ComparisonQuality(BaseModel):
    status: Literal["descriptive", "context_differences", "incomplete"]
    shared_opponent_ids: list[int]
    warnings: list[ContextWarning]
    opponent_adjusted: bool
