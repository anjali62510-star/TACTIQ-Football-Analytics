"""Response contracts for player scouting."""
from datetime import date
from pydantic import BaseModel
from typing import Literal
from .context_schema import Exposure, SampleContext, SourceCoverage

Number = int | float


class Metric(BaseModel):
    total: Number | None
    per_appearance: Number | None
    eligible_matches: int
    appearances: int


class Participation(BaseModel):
    listed_matches: int
    appearances: int | None
    confirmed_appearances: int
    unknown_appearances: int
    starts: int | None
    substituted_on: int | None
    substituted_off: int | None
    playing_seconds: float | None


class TeamRef(BaseModel):
    team_id: int
    name: str | None


class DirectoryPlayer(BaseModel):
    source_coverage: SourceCoverage | None = None
    ranking_eligible: bool = False
    player_id: int
    name: str | None
    positions: list[str]
    teams: list[TeamRef]
    participation: Participation
    metrics: dict[str, Metric]


class DirectoryPage(BaseModel):
    items: list[DirectoryPlayer]
    total: int
    limit: int
    offset: int


class MatchPerformance(BaseModel):
    source_coverage: str = "unverified"
    observed_events: int | None = None
    appearance_status: Literal["confirmed", "listed", "unknown"] | None = None
    side: Literal["home", "away"] | None = None
    match_id: int
    date: date | None
    competition_id: int
    season_id: int
    team_id: int
    team_name: str | None
    opponent_id: int
    opponent_name: str | None
    positions: list[str]
    started: bool | None
    substituted_on: bool | None
    substituted_off: bool | None
    playing_seconds: float | None
    metrics: dict[str, Number | None]
    source_revision: str | None
    snapshot_fingerprint: str | None
    warnings: list[str]


class Spread(BaseModel):
    minimum: Number
    maximum: Number
    population_sd: Number


class Evidence(BaseModel):
    match_id: int
    value: Number


class Finding(BaseModel):
    metric: str
    title: str
    eligible_matches: int
    selected_appearances: int
    rule: str
    evidence: list[Evidence]


class PlayerReport(BaseModel):
    source_coverage: SourceCoverage | None = None
    exposure: Exposure | None = None
    sample_context: SampleContext | None = None
    player_id: int
    name: str | None
    version: str
    participation: Participation
    metrics: dict[str, Metric]
    derived: dict[str, Number | None]
    consistency: dict[str, Spread | None]
    findings: list[Finding]
    matches: list[MatchPerformance]
    warnings: list[str]


class HistoryPage(BaseModel):
    items: list[MatchPerformance]
    total: int
    limit: int
    offset: int


class EvidenceReport(BaseModel):
    player_id: int
    participation: Participation
    findings: list[Finding]
    matches: list[MatchPerformance]
    warnings: list[str]
