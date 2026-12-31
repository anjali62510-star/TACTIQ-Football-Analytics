"""Structured report contract shared by preview and export."""
from typing import Literal
from typing import Any
from pydantic import BaseModel
from .schemas import MatchOut
from .insights_schema import TacticalInsight

SectionId = Literal["summary", "statistics", "attacking", "passing", "defensive", "players",
                    "findings", "ai", "methodology"]

class ReportTable(BaseModel):
    headers: list[str]
    rows: list[list[str]]

class ReportSection(BaseModel):
    id: SectionId
    title: str
    paragraphs: list[str]
    tables: list[ReportTable]
    insights: list[TacticalInsight]

class IntelligenceBrief(BaseModel):
    match: MatchOut
    source: dict[str, Any] | None
    report_version: str
    sections: list[ReportSection]
