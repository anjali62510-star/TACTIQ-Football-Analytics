"""Typed response for evidence-backed match observations."""
from typing import Literal
from typing import Any
from pydantic import BaseModel

Category = Literal["attacking", "passing", "defensive", "match_control", "player"]
Significance = Literal["notable", "strong"]

class InsightEvidence(BaseModel):
    metric: str
    value: int | float
    unit: str
    dataset: str
    entity_id: int | None
    period: int | None
    event_ids: list[str]
    formula: str | None
    zone: str | None = None

class DistributionRow(BaseModel):
    entity_id: int
    zone: str
    count: int
    completed: int | None
    share: float
    denominator: int


class TacticalInsight(BaseModel):
    insight_id: str
    match_id: int
    team_id: int | None
    player_id: int | None
    team_name: str | None
    player_name: str | None
    category: Category
    title: str
    explanation: str
    evidence: list[InsightEvidence]
    significance: Significance
    rule_id: str
    rule_version: str
    sample_size: int
    sample_unit: str
    coverage_complete: bool
    limitations: list[str]
    methodology: str | None = None
    coverage: dict[str, int | float] | None = None
    distribution: list[DistributionRow] | None = None

class InsightPage(BaseModel):
    match_id: int
    source: dict[str, Any] | None
    rule_version: str
    thresholds: dict[str, int | float]
    warnings: list[str]
    items: list[TacticalInsight]
    total: int
    limit: int
    offset: int
