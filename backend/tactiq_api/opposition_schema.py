"""Typed opposition workspace response."""
from pydantic import BaseModel
from backend.tactiq_api.scouting_schema import ScoutingReport
from backend.tactiq_api.insights_schema import TacticalInsight
from backend.tactiq_api.player_scouting_schema import Metric, Participation
from typing import Any


class Contributor(BaseModel):
    player_id: int
    name: str | None
    reasons: list[str]
    participation: Participation
    metrics: dict[str, Metric]
    match_ids: list[int]


class MatchObservation(TacticalInsight):
    source_coverage: str = "unverified"
    source_revision: str | None
    snapshot_fingerprint: str | None


class Preparation(BaseModel):
    version: str
    venues: dict[str, dict[str, Any] | None]
    shot_conversion_pct: float | None
    defensive_distribution: dict[str, int | float | None]


class OppositionReport(BaseModel):
    team_id: int
    team_name: str | None
    available_matches: int
    scouting: ScoutingReport
    preparation: Preparation
    contributors: list[Contributor]
    match_observations: list[MatchObservation]
    limitations: list[str]


class BriefTable(BaseModel):
    headers: list[str]
    rows: list[list[str]]


class BriefFinding(BaseModel):
    id: str
    title: str
    lines: list[str]


class BriefSection(BaseModel):
    id: str
    title: str
    paragraphs: list[str]
    tables: list[BriefTable]
    findings: list[BriefFinding]


class PreparationBrief(BaseModel):
    title: str
    score: str
    context: str
    provenance: str
    sections: list[BriefSection]
