"""Product discovery API contracts."""
from datetime import date
from typing import Literal
from pydantic import BaseModel

class Scope(BaseModel):
    competition_id: int | None
    season_id: int | None

class Counts(BaseModel):
    matches: int
    teams: int
    players: int
    matches_with_events: int
    matches_with_provenance: int

class CatalogRow(BaseModel):
    competition_id: int
    name: str | None
    season_id: int
    season_name: str | None
    matches: int

class RecentMatch(BaseModel):
    match_id: int
    competition_id: int
    season_id: int
    home_team_id: int
    away_team_id: int
    date: date | None
    home_score: int | None
    away_score: int | None
    home_team_name: str | None
    away_team_name: str | None
    competition_name: str | None
    season_name: str | None

class QualityStatus(BaseModel):
    run_id: str
    generated_at: str
    match_ids: list[int]
    severity_counts: dict[str, int]

class Dashboard(BaseModel):
    scope: Scope
    counts: Counts
    catalog: list[CatalogRow]
    recent_matches: list[RecentMatch]
    quality: QualityStatus | None
    coverage_note: str

EntityType = Literal["competition", "team", "player", "match"]

class SearchItem(BaseModel):
    id: int
    title: str
    detail: str
    href: str

class SearchGroup(BaseModel):
    type: EntityType
    items: list[SearchItem]
    has_more: bool

class SearchResults(BaseModel):
    query: str
    groups: list[SearchGroup]
