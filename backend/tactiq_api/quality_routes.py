"""Data Quality & Reliability Center endpoints."""
import csv
import io
import json
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Query, Request, Response
from .router import DB, Limit, Offset, IdFilter
from . import quality_schema as schema, quality_service as service
from backend.tactiq_quality import store

router = APIRouter(prefix="/data-quality", tags=["data quality"])


@router.get("/overview", response_model=schema.QualityOverview)
def overview(db: DB, request: Request):
    return service.overview(db, request)


@router.post("/validate", response_model=schema.Report)
def validate(db: DB, request: Request, match_id: IdFilter = None):
    return service.validate(db, request, match_id)


@router.get("/issues", response_model=schema.IssuePage)
def issues(db: DB, request: Request, run_id: UUID | None = None, severity: schema.Severity | None = None,
           q: Annotated[str | None, Query(max_length=100)] = None,
           sort: Literal["severity", "rule", "count"] = "severity", order: Literal["asc", "desc"] = "asc",
           limit: Limit = 50, offset: Offset = 0):
    return service.issue_page(db, request, run_id, severity, q, sort, order, limit, offset)


@router.get("/validation-runs", response_model=schema.RunPage)
def validation_runs(db: DB, request: Request, limit: Limit = 50, offset: Offset = 0):
    history = service.runs(db, request)
    return {"items": [service.summary(r, history) for r in history[offset:offset+limit]],
            "total": len(history), "limit": limit, "offset": offset}


@router.get("/reliability", response_model=schema.Reliability)
def reliability(db: DB, request: Request, run_id: UUID | None = None):
    return service.reliability(db, request, run_id)


@router.get("/provenance/{entity_type}/{entity_id}", response_model=schema.Provenance)
def provenance(entity_type: schema.Entity, entity_id: str, db: DB, limit: Limit = 50, offset: Offset = 0):
    return service.provenance(db, entity_type, entity_id, limit, offset)


@router.get("/report", response_model=schema.Report)
def report(db: DB, request: Request, run_id: UUID | None = None, format: Literal["json", "csv"] = "json"):
    item = service.select_run(service.runs(db, request), run_id)
    if item is None:
        from .read_service import ResourceNotFound
        raise ResourceNotFound("Run validation before exporting a report.")
    if format == "json":
        return item
    out = io.StringIO(newline="")
    writer = csv.writer(out)
    writer.writerow(["run_id", "generated_at", "rules_version", "match_scope", "limitations", "validation_rules",
                     "issue_id", "rule", "severity", "entity", "match_id", "count", "description", "investigation", "source_ids"])
    def safe(value):
        value = str(value) if value is not None else ""
        return "'" + value if value.startswith(("=", "+", "-", "@", "\t", "\r")) else value
    for issue in item["issues"] or [{}]:
        row = [item["run_id"], item["generated_at"], item["rules_version"],
               json.dumps(item["match_ids"]), " | ".join(item["limitations"]), json.dumps(item["rules"], sort_keys=True),
               issue.get("id"), issue.get("rule"), issue.get("severity"), issue.get("entity"),
               issue.get("match_id"), issue.get("count"), issue.get("description"),
               issue.get("investigation"), " | ".join(issue.get("source_ids", []))]
        writer.writerow([safe(v) for v in row])
    return Response(out.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": 'attachment; filename="tactiq-quality-report.csv"'})
