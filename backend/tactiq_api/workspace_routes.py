"""Read-only unified workspace endpoints."""
from typing import Annotated, Literal
from fastapi import APIRouter, Query, Request
from .router import DB, IdFilter
from . import workspace_service as service, workspace_schema as schema
from .quality_service import path_for

router = APIRouter(tags=["workspace"])

@router.get("/workspace/dashboard", response_model=schema.Dashboard)
def dashboard(db: DB, request: Request, competition_id: IdFilter = None, season_id: IdFilter = None):
    return service.dashboard(db, path_for(db, request), competition_id, season_id)

@router.get("/workspace/search", response_model=schema.SearchResults)
def search(db: DB, q: Annotated[str, Query(min_length=2, max_length=100)],
           kind: Literal["all", "competition", "team", "player", "match"] = "all",
           limit: Annotated[int, Query(ge=1, le=20)] = 5):
    if len(q.strip()) < 2:
        from fastapi import HTTPException
        raise HTTPException(422, "Enter at least two characters.")
    return service.search(db, q, kind, limit)
