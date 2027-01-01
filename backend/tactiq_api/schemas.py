"""Public API response schemas."""
from datetime import date
from typing import Any, Generic, TypeVar, Literal

from pydantic import BaseModel
from .context_schema import Exposure, SampleContext, ComparisonQuality, SourceCoverage

T = TypeVar("T")


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int
    limit: int
    offset: int


class Health(BaseModel):
    status: str
    service: str
    version: str


class ErrorDetail(BaseModel):
    code: str
    message: str
    details: list[dict[str, Any]] | None = None


class ErrorResponse(BaseModel):
    error: ErrorDetail


class CompetitionOut(BaseModel):
    competition_id: int
    name: str | None
    country: str | None


class SeasonOut(BaseModel):
    season_id: int
    name: str | None


class MatchOut(BaseModel):
    home_team_name: str | None
    away_team_name: str | None
    competition_name: str | None
    season_name: str | None
    match_id: int
    competition_id: int
    season_id: int
    home_team_id: int
    away_team_id: int
    date: date | None
    home_score: int | None
    away_score: int | None


class EventOut(BaseModel):
    match_id: int
    event_id: str
    event_index: int
    period: int
    timestamp: str
    elapsed_ms: int
    team_id: int | None
    player_id: int | None
    event_type_id: int
    event_type_name: str | None
    possession_id: int | None
    possession_team_id: int | None
    location: list | None
    attributes: dict[str, Any]


class MetricsOut(BaseModel):
    match_id: int
    source: dict[str, Any] | None
    team: dict[str, Any]
    player: dict[str, Any]
    shots: dict[str, Any]
    passing: dict[str, Any]


class ShotDataOut(BaseModel):
    match_id: int
    source: dict[str, Any] | None
    analytics: dict[str, Any]
    map: dict[str, Any]
    selection: dict[str, Any]


class NetworkOut(BaseModel):
    match_id: int
    source: dict[str, Any] | None
    network_version: str
    coverage_complete: bool
    coordinate_system: str
    teams: list[dict[str, Any]]
    nodes: list[dict[str, Any]]
    edges: Page[dict[str, Any]]
    warnings: list[str]
    view: dict[str, Any]


class TimelineEvent(BaseModel):
    event_index: int
    category: str
    team_name: str | None
    player_name: str | None
    recipient_id: int | None
    recipient_name: str | None
    event_id: str
    period: int
    timestamp: str
    elapsed_ms: int
    event_type: str
    team_id: int | None
    player_id: int | None
    attributes: dict[str, Any]


class MethodologyOut(BaseModel):
    version: str
    metrics: list[dict[str, Any]]

class PlayerTeam(BaseModel):
    team_id: int
    name: str | None


class PlayerIdentity(BaseModel):
    player_id: int
    name: str | None
    nickname: str | None
    teams: list[PlayerTeam]
    positions: list[str]
    listed_matches: int


class PlayerMetrics(BaseModel):
    goals: int | None = None
    assists: int | None = None
    shots: int | None = None
    shots_on_target: int | None = None
    shots_off_target: int | None = None
    blocked_shots: int | None = None
    unclassified_shots: int | None = None
    passes_attempted: int | None = None
    completed_passes: int | None = None
    incomplete_passes: int | None = None
    unclassified_passes: int | None = None
    key_passes: int | None = None
    tackles: int | None = None
    interceptions: int | None = None
    recoveries: int | None = None
    clearances: int | None = None
    blocks: int | None = None
    fouls_committed: int | None = None
    yellow_cards: int | None = None
    red_cards: int | None = None
    progressive_passes: int | None = None
    xg: float | None = None
    non_penalty_xg: float | None = None
    pass_completion_pct: float | None = None
    shot_accuracy_pct: float | None = None


class PlayerParticipation(BaseModel):
    listed_matches: int
    appearances: int | None
    starts: int | None
    substituted_on: int | None
    substituted_off: int | None
    playing_seconds: float | None


class PlayerAggregate(BaseModel):
    source_coverage: SourceCoverage | None = None
    metric_eligible_matches: dict[str, int] = {}
    exposure: Exposure | None = None
    player_id: int
    metric_version: str
    participation: PlayerParticipation
    metrics: PlayerMetrics
    warnings: list[str]


class PlayerPerformance(BaseModel):
    source_coverage: str = "unverified"
    observed_events: int | None = None
    appearance_status: Literal["confirmed", "listed", "unknown"] | None = None
    side: Literal["home", "away"] | None = None
    match_id: int
    date: date | None
    competition_id: int
    competition_name: str | None
    season_id: int
    team_id: int
    team_name: str | None
    opponent_id: int
    opponent_name: str | None
    started: bool | None
    substituted_on: bool | None
    substituted_off: bool | None
    playing_seconds: float | None
    metrics: PlayerMetrics
    warnings: list[str]

class TeamIdentity(BaseModel):
    team_id: int
    name: str | None


class TeamDirectoryItem(TeamIdentity):
    matches: int


class TeamProfileMetrics(BaseModel):
    shot_accuracy_pct: float | None = None
    goals_scored: int | None
    goals_conceded: int | None
    goal_difference: int | None
    shots: int | None
    shots_on_target: int | None
    shots_off_target: int | None
    blocked_shots: int | None
    unclassified_shots: int | None
    shots_with_xg: int | None
    shot_goals: int | None
    passes_attempted: int | None
    completed_passes: int | None
    incomplete_passes: int | None
    unclassified_passes: int | None
    key_passes: int | None
    progressive_passes: int | None
    progressive_evaluable: int | None
    progressive_unknown: int | None
    tackles: int | None
    interceptions: int | None
    recoveries: int | None
    clearances: int | None
    blocks: int | None
    fouls_committed: int | None
    yellow_cards: int | None
    red_cards: int | None
    xg: float | None
    non_penalty_xg: float | None
    pass_completion_pct: float | None
    conversion_pct: float | None
    goals_minus_xg: float | None

class TeamRecord(BaseModel):
    source_coverage: SourceCoverage | None = None
    metric_eligible_matches: dict[str, int] = {}
    matches: int
    home_matches: int
    away_matches: int
    wins: int | None
    draws: int | None
    losses: int | None
    metrics: TeamProfileMetrics


class TeamTrendPoint(BaseModel):
    match_id: int
    date: date | None
    side: str
    outcome: str | None
    goals_scored: int | None
    goals_conceded: int | None
    xg: float | None


class TeamAggregate(TeamRecord):
    team_id: int
    metric_version: str
    trend: list[TeamTrendPoint]
    by_side: dict[str, TeamRecord | None]
    warnings: list[str]


class TeamPerformance(BaseModel):
    source_coverage: str = "unverified"
    observed_events: int | None = None
    match_id: int
    date: date | None
    competition_id: int
    competition_name: str | None
    season_id: int
    side: str
    opponent_id: int
    opponent_name: str | None
    outcome: str | None
    home_score: int | None
    away_score: int | None
    metrics: TeamProfileMetrics
    warnings: list[str]

class ComparisonScope(BaseModel):
    competition_id: int | None
    season_id: int | None
    date_from: date | None
    date_to: date | None
    sample_limit: int | None


class ComparisonSource(BaseModel):
    match_id: int
    date: date | None
    source_revision: str | None
    input_fingerprint: str | None


class ComparisonSample(BaseModel):
    matches: int
    first_date: date | None
    last_date: date | None
    undated_matches: int
    sources: list[ComparisonSource]


class ComparisonEntity(BaseModel):
    sample_context: SampleContext | None = None
    exposure: Exposure | None = None
    id: int
    name: str | None
    metric_version: str
    metrics: dict[str, int | float | None]
    context: dict[str, int | float | None]
    sample: ComparisonSample
    coverage: dict[str, int]
    warnings: list[str]


class ComparisonOut(BaseModel):
    quality: ComparisonQuality | None = None
    mode: Literal["team", "player"]
    scope: ComparisonScope
    left: ComparisonEntity
    right: ComparisonEntity
    sample_windows_differ: bool
    source: str
