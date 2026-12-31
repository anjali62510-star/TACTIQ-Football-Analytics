"""Core TACTIQ REST routes."""
from datetime import date
from typing import Literal, Annotated

from backend.tactiq_analytics.selection import HARD_LIMIT
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Path as ApiPath
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool
from backend.tactiq_explanations.contracts import ExplanationError, ExplanationResponse
from backend.tactiq_explanations.service import explain

from backend.tactiq_analytics.passing_network_view import NetworkFilterError

from backend.tactiq_analytics.scouting_trends import TrendThresholds
from . import scouting_service
from .scouting_schema import ScoutingReport, MatchPage
from . import brief_service
from .brief_schema import IntelligenceBrief, SectionId
from . import analytics_service, read_service, player_service, team_service, comparison_service, insights_service
from .insights_schema import Category, Significance, InsightPage
from .catalog import with_names
from .dependencies import get_session
from .methodology import methodology
from .schemas import (ComparisonOut, TeamIdentity, TeamDirectoryItem, TeamAggregate, TeamPerformance, PlayerIdentity, PlayerTeam, PlayerAggregate, PlayerPerformance, CompetitionOut, EventOut, MatchOut, MethodologyOut, MetricsOut,
                      NetworkOut, Page, SeasonOut, ShotDataOut, TimelineEvent)

router = APIRouter()
DB = Annotated[Session, Depends(get_session)]
Limit = Annotated[int, Query(ge=1, le=200)]
Offset = Annotated[int, Query(ge=0)]
IdFilter = Annotated[int | None, Query(ge=1)]


@router.get("/competitions", response_model=Page[CompetitionOut], tags=["competitions"])
def competitions(db: DB, limit: Limit = 50, offset: Offset = 0):
    return read_service.competitions(db, limit, offset)


@router.get("/competitions/{competition_id}/seasons", response_model=Page[SeasonOut], tags=["competitions"])
def seasons(competition_id: int, db: DB, limit: Limit = 50, offset: Offset = 0):
    return read_service.seasons(db, competition_id, limit, offset)





@router.get("/comparisons", response_model=ComparisonOut, tags=["comparisons"])
def comparison(db: DB, mode: Literal["team", "player"], left_id: Annotated[int, Query(ge=1)],
               right_id: Annotated[int, Query(ge=1)], competition_id: IdFilter = None,
               season_id: IdFilter = None, date_from: date | None = None, date_to: date | None = None,
               sample_limit: Annotated[int | None, Query(ge=1, le=HARD_LIMIT)] = None):
    try:
        return comparison_service.compare(db, mode, left_id, right_id, competition_id=competition_id,
            season_id=season_id, date_from=date_from, date_to=date_to, sample_limit=sample_limit)
    except comparison_service.ComparisonFilterError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/teams", response_model=Page[TeamDirectoryItem], tags=["teams"])
def teams(db: DB, limit: Limit = 50, offset: Offset = 0,
          q: Annotated[str | None, Query(max_length=100)] = None,
          competition_id: IdFilter = None, season_id: IdFilter = None):
    return team_service.directory(db, limit, offset, q, competition_id, season_id)


@router.get("/teams/{team_id}", response_model=TeamIdentity, tags=["teams"])
def team(team_id: int, db: DB):
    return team_service.identity(db, team_id)


@router.get("/teams/{team_id}/metrics", response_model=TeamAggregate, tags=["teams"])
def team_metrics(team_id: int, db: DB, competition_id: IdFilter = None, season_id: IdFilter = None):
    return team_service.aggregate(db, team_id, competition_id=competition_id, season_id=season_id)


@router.get("/teams/{team_id}/matches", response_model=Page[TeamPerformance], tags=["teams"])
def team_matches(team_id: int, db: DB, limit: Limit = 50, offset: Offset = 0,
                 competition_id: IdFilter = None, season_id: IdFilter = None,
                 side: Literal["home", "away"] | None = None, outcome: Literal["win", "draw", "loss"] | None = None,
                 sort: Literal["newest", "oldest"] = "newest"):
    return team_service.history(db, team_id, limit, offset, competition_id=competition_id,
                                season_id=season_id, side=side, outcome=outcome)


@router.get("/players", response_model=Page[PlayerIdentity], tags=["players"])
def players(db: DB, limit: Limit = 50, offset: Offset = 0,
            q: Annotated[str | None, Query(max_length=100)] = None,
            team_id: IdFilter = None, competition_id: IdFilter = None, season_id: IdFilter = None):
    return player_service.directory(db, limit, offset, q, team_id=team_id,
                                    competition_id=competition_id, season_id=season_id)


@router.get("/players/teams", response_model=Page[PlayerTeam], tags=["players"])
def player_teams(db: DB, limit: Limit = 200, offset: Offset = 0):
    return player_service.teams(db, limit, offset)


@router.get("/players/{player_id}", response_model=PlayerIdentity, tags=["players"])
def player(player_id: int, db: DB):
    return player_service.identity(db, player_id)


@router.get("/players/{player_id}/metrics", response_model=PlayerAggregate, tags=["players"])
def player_metrics(player_id: int, db: DB, team_id: IdFilter = None,
                   competition_id: IdFilter = None, season_id: IdFilter = None):
    return player_service.aggregate(db, player_id, team_id=team_id,
                                    competition_id=competition_id, season_id=season_id)


@router.get("/players/{player_id}/matches", response_model=Page[PlayerPerformance], tags=["players"])
def player_matches(player_id: int, db: DB, limit: Limit = 50, offset: Offset = 0,
                   team_id: IdFilter = None, competition_id: IdFilter = None, season_id: IdFilter = None):
    return player_service.history(db, player_id, limit, offset, team_id=team_id,
                                  competition_id=competition_id, season_id=season_id)


@router.get("/matches", response_model=Page[MatchOut], tags=["matches"])
def matches(db: DB, limit: Limit = 50, offset: Offset = 0, competition_id: IdFilter = None,
            season_id: IdFilter = None, team_id: IdFilter = None,
            match_date: Annotated[date | None, Query(alias="date")] = None):
    result = read_service.matches(db, limit, offset, competition_id=competition_id,
                                season_id=season_id, team_id=team_id, match_date=match_date)
    result["items"] = with_names(db, result["items"])
    return result


@router.get("/matches/{match_id}", response_model=MatchOut, tags=["matches"])
def match(match_id: int, db: DB):
    return with_names(db, [read_service.require_match(db, match_id)])[0]


@router.get("/matches/{match_id}/events", response_model=Page[EventOut], tags=["matches"])
def events(match_id: int, db: DB, limit: Limit = 50, offset: Offset = 0, team_id: IdFilter = None,
           player_id: IdFilter = None, event_type: str | None = None,
           period: Annotated[int | None, Query(ge=1, le=5)] = None):
    return read_service.events(db, match_id, limit, offset, team_id=team_id, player_id=player_id,
                               event_type=event_type, period=period)


@router.get("/matches/{match_id}/metrics", response_model=MetricsOut, tags=["analytics"])
def metrics(match_id: int, db: DB):
    return analytics_service.metrics(db, match_id)


@router.get("/matches/{match_id}/shots", response_model=ShotDataOut, tags=["analytics"])
def shots(match_id: int, db: DB, side: Literal["home", "away"] | None = None,
          category: Literal["goal", "saved", "blocked", "off_target", "unclassified"] | None = None):
    return analytics_service.shots(db, match_id, side, category)


@router.get("/matches/{match_id}/passing-network", response_model=NetworkOut, tags=["analytics"])
def network(match_id: int, db: DB, limit: Limit = 50, offset: Offset = 0,
            team_id: IdFilter = None, player_id: IdFilter = None,
            min_volume: Annotated[int, Query(ge=1, le=1000)] = 1):
    try:
        return analytics_service.network(db, match_id, limit, offset, team_id, player_id, min_volume)
    except NetworkFilterError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/matches/{match_id}/timeline", response_model=Page[TimelineEvent], tags=["matches"])
def timeline(match_id: int, db: DB, limit: Limit = 50, offset: Offset = 0):
    return read_service.timeline(db, match_id, limit, offset)


@router.get("/methodology", response_model=MethodologyOut, tags=["methodology"])
def get_methodology():
    return methodology()

@router.get("/matches/{match_id}/insights", response_model=InsightPage, tags=["insights"])
def insights(match_id: int, db: DB, limit: Limit = 50, offset: Offset = 0,
             category: Category | None = None, team_id: IdFilter = None, player_id: IdFilter = None,
             significance: Significance | None = None):
    return insights_service.match_insights(db, match_id, limit, offset, category, team_id, player_id, significance)


@router.post("/matches/{match_id}/insights/{insight_id}/explanation",
             response_model=ExplanationResponse, tags=["insights"])
async def explain_insight(match_id: Annotated[int, ApiPath(ge=1)],
                          insight_id: Annotated[str, ApiPath(pattern=r"^[a-f0-9]{24}$")],
                          db: DB, request: Request):
    if request.query_params:
        raise ExplanationError(422, "invalid_request", "This endpoint accepts no input parameters.")
    async for chunk in request.stream():
        if chunk:
            raise ExplanationError(422, "invalid_request", "This endpoint accepts no request body.")
    snapshot, source, insight = await run_in_threadpool(insights_service.explanation_input, db, match_id, insight_id)
    return await explain(snapshot, source, insight)

@router.get("/matches/{match_id}/intelligence-brief", response_model=IntelligenceBrief, tags=["insights"])
def intelligence_brief(match_id: Annotated[int, ApiPath(ge=1)], db: DB,
                       section: Annotated[list[SectionId] | None, Query()] = None):
    return brief_service.assemble(db, match_id, section)

@router.get("/teams/{team_id}/scouting-matches", response_model=MatchPage, tags=["scouting"])
def scouting_matches(team_id: Annotated[int, ApiPath(ge=1)], db: DB, limit: Limit = 50, offset: Offset = 0,
                      competition_id: IdFilter = None, season_id: IdFilter = None,
                      side: Literal["home", "away"] | None = None):
    return scouting_service.match_page(db, team_id, limit, offset, competition_id, season_id, side)

@router.get("/teams/{team_id}/scouting", response_model=ScoutingReport, tags=["scouting"])
def scouting(team_id: Annotated[int, ApiPath(ge=1)], db: DB, competition_id: IdFilter = None,
             season_id: IdFilter = None, side: Literal["home", "away"] | None = None,
             match_id: Annotated[list[int] | None, Query(max_length=HARD_LIMIT)] = None,
             min_matches: Annotated[int, Query(ge=2, le=10)] = 2,
             recurrence: Annotated[float, Query(gt=.5, le=1)] = .6,
             high_shots: Annotated[int, Query(ge=2, le=100)] = 10,
             low_shots: Annotated[int, Query(ge=1, le=99)] = 8):
    try:
        thresholds = TrendThresholds(min_matches=min_matches, recurrence=recurrence,
                                     high_shots=high_shots, low_shots=low_shots)
        return scouting_service.analyze(db, team_id, competition_id=competition_id, season_id=season_id,
                                        side=side, match_ids=match_id, thresholds=thresholds)
    except (scouting_service.ScoutingInputError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


# Player scouting uses the same imported snapshots and match metric definitions as Player Profiles.
from . import player_scouting_service as player_scouting
from .player_scouting_schema import DirectoryPage as ScoutDirectory, PlayerReport as ScoutReport, HistoryPage as ScoutHistory, EvidenceReport as ScoutEvidence


@router.get("/player-scouting", response_model=ScoutDirectory, tags=["player scouting"])
def scout_directory(db: DB, limit: Limit = 24, offset: Offset = 0,
                    q: Annotated[str | None, Query(max_length=100)] = None,
                    team_id: IdFilter = None, competition_id: IdFilter = None, season_id: IdFilter = None,
                    position: Annotated[str | None, Query(max_length=100)] = None,
                    min_appearances: Annotated[int, Query(ge=0, le=100)] = 1,
                    min_estimated_minutes: Annotated[float | None, Query(ge=0, le=20000)] = None,
                    sort: str = "name", order: Literal["asc", "desc"] = "asc"):
    try:
        return player_scouting.directory(db, limit=limit, offset=offset, q=q, team_id=team_id,
            competition_id=competition_id, season_id=season_id, position=position,
            min_appearances=min_appearances, min_estimated_minutes=min_estimated_minutes, sort=sort, order=order)
    except player_scouting.ScoutingFilterError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


def scout_scope(team_id, competition_id, season_id, match_id):
    return dict(team_id=team_id, competition_id=competition_id, season_id=season_id, match_ids=match_id)


def scout_report(db, player_id, team_id, competition_id, season_id, match_id):
    try:
        return player_scouting.report(db, player_id, **scout_scope(team_id, competition_id, season_id, match_id))
    except player_scouting.ScoutingFilterError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/player-scouting/{player_id}", response_model=ScoutReport, tags=["player scouting"])
def scout_player(player_id: Annotated[int, ApiPath(ge=1)], db: DB, team_id: IdFilter = None,
                 competition_id: IdFilter = None, season_id: IdFilter = None,
                 match_id: Annotated[list[Annotated[int, Query(ge=1)]] | None, Query(max_length=HARD_LIMIT)] = None):
    return scout_report(db, player_id, team_id, competition_id, season_id, match_id)


@router.get("/player-scouting/{player_id}/matches", response_model=ScoutHistory, tags=["player scouting"])
def scout_history(player_id: Annotated[int, ApiPath(ge=1)], db: DB, limit: Limit = 50, offset: Offset = 0,
                  team_id: IdFilter = None, competition_id: IdFilter = None, season_id: IdFilter = None,
                  match_id: Annotated[list[Annotated[int, Query(ge=1)]] | None, Query(max_length=HARD_LIMIT)] = None):
    rows = scout_report(db, player_id, team_id, competition_id, season_id, match_id)["matches"]
    return dict(items=rows[offset:offset+limit], total=len(rows), limit=limit, offset=offset)


@router.get("/player-scouting/{player_id}/evidence", response_model=ScoutEvidence, tags=["player scouting"])
def scout_evidence(player_id: Annotated[int, ApiPath(ge=1)], db: DB, team_id: IdFilter = None,
                   competition_id: IdFilter = None, season_id: IdFilter = None,
                   match_id: Annotated[list[Annotated[int, Query(ge=1)]] | None, Query(max_length=HARD_LIMIT)] = None):
    result = scout_report(db, player_id, team_id, competition_id, season_id, match_id)
    return {k: result[k] for k in ("player_id", "participation", "findings", "matches", "warnings")}


from . import opposition_service
from .opposition_schema import OppositionReport


@router.get("/opposition/{team_id}", response_model=OppositionReport, tags=["opposition"])
def opposition(team_id: Annotated[int, ApiPath(ge=1)], db: DB, competition_id: IdFilter = None,
               season_id: IdFilter = None, side: Literal["home", "away"] | None = None,
               match_id: Annotated[list[Annotated[int, Query(ge=1)]] | None, Query(max_length=HARD_LIMIT)] = None):
    try:
        return opposition_service.analyze(db, team_id, competition_id=competition_id,
            season_id=season_id, side=side, match_ids=match_id)
    except (scouting_service.ScoutingInputError, player_scouting.ScoutingFilterError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


from . import opposition_brief
from .opposition_schema import PreparationBrief


@router.get("/opposition/{team_id}/brief", response_model=PreparationBrief, tags=["opposition"])
def opposition_preparation_brief(team_id: Annotated[int, ApiPath(ge=1)], db: DB,
        competition_id: IdFilter = None, season_id: IdFilter = None, side: Literal["home", "away"] | None = None,
        match_id: Annotated[list[Annotated[int, Query(ge=1)]] | None, Query(max_length=HARD_LIMIT)] = None):
    try:
        return opposition_brief.assemble(db, team_id, competition_id=competition_id,
            season_id=season_id, side=side, match_ids=match_id)
    except (scouting_service.ScoutingInputError, player_scouting.ScoutingFilterError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


from . import competition_service
from . import competition_schema as cs


def competition_call(function, *args, **kwargs):
    try:
        return function(*args, **kwargs)
    except competition_service.CompetitionFilterError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/competition-intelligence", response_model=cs.CompetitionPage, tags=["competition intelligence"])
def competition_directory(db: DB, limit: Limit = 50, offset: Offset = 0,
                          q: Annotated[str | None, Query(max_length=100)] = None, season_id: IdFilter = None):
    return competition_call(competition_service.directory, db, limit, offset, q, season_id)


@router.get("/competition-intelligence/{competition_id}", response_model=cs.CompetitionOverview,
            tags=["competition intelligence"])
def competition_overview(competition_id: Annotated[int, ApiPath(ge=1)], db: DB, season_id: IdFilter = None):
    return competition_call(competition_service.overview, db, competition_id, season_id)


@router.get("/competition-intelligence/{competition_id}/matches", response_model=cs.MatchPage,
            tags=["competition intelligence"])
def competition_matches(competition_id: Annotated[int, ApiPath(ge=1)], db: DB, season_id: IdFilter = None,
                        limit: Limit = 50, offset: Offset = 0):
    return competition_call(competition_service.match_directory, db, competition_id, season_id, limit, offset)


@router.get("/competition-intelligence/{competition_id}/leaderboards", response_model=cs.LeaderboardPage,
            tags=["competition intelligence"])
def competition_leaderboards(competition_id: Annotated[int, ApiPath(ge=1)], db: DB,
        kind: Literal["team", "player"] = "team", season_id: IdFilter = None,
        sort: Annotated[str | None, Query(max_length=50)] = None, order: Literal["asc", "desc"] = "desc",
        q: Annotated[str | None, Query(max_length=100)] = None, min_appearances: Annotated[int, Query(ge=0)] = 0,
        limit: Limit = 50, offset: Offset = 0):
    if sort is not None and sort not in competition_service.SORTS[kind]:
        raise HTTPException(status_code=422, detail="Unsupported leaderboard sort.")
    rows = competition_service.leaderboards_for_scope(db, competition_id, season_id, kind)
    return competition_call(competition_service.leaderboard_page, rows, kind, sort=sort, order=order,
        q=q, min_appearances=min_appearances, limit=limit, offset=offset)


@router.get("/competition-intelligence/{competition_id}/trends", response_model=cs.TrendReport,
            tags=["competition intelligence"])
def competition_trends(competition_id: Annotated[int, ApiPath(ge=1)], db: DB, season_id: IdFilter = None):
    return competition_call(competition_service.trend_report, db, competition_id, season_id)
