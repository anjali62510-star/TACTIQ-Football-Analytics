"""Typed competition intelligence response contracts."""
from datetime import date
from typing import Literal
from pydantic import BaseModel
from .context_schema import SourceCoverage

Number = int | float


class SeasonCoverage(BaseModel):
    season_id: int
    name: str | None
    matches: int
    event_matches: int
    provenance_matches: int


class CompetitionItem(BaseModel):
    competition_id: int
    name: str | None
    country: str | None
    matches: int
    seasons: list[SeasonCoverage]


class CompetitionPage(BaseModel):
    items: list[CompetitionItem]
    total: int
    limit: int
    offset: int


class AggregateMetric(BaseModel):
    total: Number | None
    per_match: Number | None
    eligible_matches: int
    matches: int


class VenueSummary(BaseModel):
    matches: int
    metrics: dict[str, dict[str, Number | None]]
    derived: dict[str, Number | None]


class CompetitionOverview(BaseModel):
    coverage: SourceCoverage | None = None
    competition_id: int
    competition_name: str | None
    season_id: int | None
    seasons: list[int]
    version: str
    matches: int
    teams: int
    listed_players: int
    metrics: dict[str, AggregateMetric]
    pass_completion_pct: Number | None
    venues: dict[str, VenueSummary]
    outcomes: dict[str, int]
    warnings: list[str]


class LeaderboardItem(BaseModel):
    source_coverage: SourceCoverage | None = None
    ranking_eligible: bool = False
    id: int
    name: str | None
    appearances: int | None
    listed_matches: int
    metrics: dict[str, Number | None]
    coverage: dict[str, int]


class LeaderboardPage(BaseModel):
    items: list[LeaderboardItem]
    total: int
    limit: int
    offset: int
    sort: str
    order: Literal["asc", "desc"]


class MatchItem(BaseModel):
    match_id: int
    competition_id: int
    season_id: int
    home_team_id: int
    away_team_id: int
    home_team_name: str | None
    away_team_name: str | None
    competition_name: str | None
    season_name: str | None
    date: date | None
    home_score: int | None
    away_score: int | None
    has_events: bool
    has_provenance: bool


class MatchPage(BaseModel):
    items: list[MatchItem]
    total: int
    limit: int
    offset: int


class TrendMatch(BaseModel):
    source_coverage: str = "unverified"
    observed_events: int | None = None
    match_id: int
    date: date | None
    home_team_id: int
    away_team_id: int
    home_name: str | None
    away_name: str | None
    home_outcome: str | None
    metrics: dict[str, Number | None]
    halves: dict[str, dict[str, Number | None]]
    source_revision: str | None
    snapshot_fingerprint: str | None


class TrendEvidence(BaseModel):
    match_id: int
    value: Number | None


class TrendMeasure(BaseModel):
    metric: str
    value: Number | None
    eligible_matches: int
    selected_matches: int
    formula: str
    evidence: list[TrendEvidence]


class TrendReport(BaseModel):
    coverage: SourceCoverage | None = None
    competition_id: int
    season_id: int | None
    version: str
    matches: list[TrendMatch]
    measures: list[TrendMeasure]
