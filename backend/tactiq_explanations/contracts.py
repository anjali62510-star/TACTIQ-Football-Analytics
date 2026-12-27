"""Contracts for provider selection and validated public explanations."""
from typing import Literal
from pydantic import BaseModel, ConfigDict

Interpretation = Literal["chance_quality", "period_variation", "finishing_variance",
                         "circulation", "progression", "defensive_workload",
                         "individual_contribution", "limited_evidence"]
Confidence = Literal["High", "Moderate", "Limited"]


class Selection(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    insight_id: str
    evidence_indices: list[int]
    entity_ids: list[int]
    periods: list[int]
    zones: list[str]
    interpretation: Interpretation


class Explanation(BaseModel):
    insight_id: str
    summary: str
    evidence_explanation: str
    tactical_interpretation: str
    limitations: list[str]
    confidence_label: Confidence
    provider: str
    model: str
    generated_at: str


class ExplanationResponse(BaseModel):
    status: Literal["generated", "insufficient_evidence"]
    explanation: Explanation | None
    message: str | None
    evidence_fingerprint: str


class ExplanationError(Exception):
    def __init__(self, status, code, message):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message
