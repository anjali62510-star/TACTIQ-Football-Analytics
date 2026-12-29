"""Bounded, read-only product discovery queries."""
from sqlalchemy import select, func, cast, String, or_, exists
from sqlalchemy.orm import aliased
from backend.tactiq_db.models import (Competition, Season, Match, Team, Player, Lineup, Event,
                                      IngestionRun, CompetitionSeason)
from backend.tactiq_quality import store
from .catalog import with_names
from .read_service import ResourceNotFound


def scope_check(db, competition_id, season_id):
    if competition_id is not None and db.get(Competition, competition_id) is None:
        raise ResourceNotFound("Competition not found.")
    if season_id is not None and db.get(Season, season_id) is None:
        raise ResourceNotFound("Season not found.")
    if competition_id and season_id and db.get(CompetitionSeason, (competition_id, season_id)) is None:
        raise ResourceNotFound("Season does not belong to competition.")


def dashboard(db, quality_path, competition_id=None, season_id=None):
    scope_check(db, competition_id, season_id)
    stmt = select(Match.match_id)
    if competition_id:
        stmt = stmt.where(Match.competition_id == competition_id)
    if season_id:
        stmt = stmt.where(Match.season_id == season_id)
    ids = stmt.subquery()
    def n(query):
        return db.scalar(query) or 0
    matches = n(select(func.count()).select_from(ids))
    teams = select(Match.home_team_id.label("id")).where(Match.match_id.in_(stmt)).union(
        select(Match.away_team_id.label("id")).where(Match.match_id.in_(stmt))).subquery()
    with_events = n(select(func.count()).select_from(Match).where(Match.match_id.in_(stmt),
        exists(select(Event.event_id).where(Event.match_id == Match.match_id))))
    with_source = n(select(func.count()).select_from(Match).where(Match.match_id.in_(stmt),
        exists(select(IngestionRun.run_id).where(IngestionRun.match_id == Match.match_id))))
    players = n(select(func.count(func.distinct(Lineup.player_id))).where(Lineup.match_id.in_(stmt)))
    recent = [dict(r) for r in db.execute(select(Match.__table__).where(Match.match_id.in_(stmt))
        .order_by(Match.date.desc().nulls_last(), Match.match_id.desc()).limit(6)).mappings()]
    # Catalog is global so users can change scope without losing available choices.
    catalog = db.execute(select(Competition.competition_id, Competition.name, Season.season_id,
        Season.name.label("season_name"), func.count(Match.match_id).label("matches"))
        .join(Match, Match.competition_id == Competition.competition_id)
        .join(Season, Season.season_id == Match.season_id)
        .group_by(Competition.competition_id, Competition.name, Season.season_id, Season.name)
        .order_by(Competition.competition_id, Season.season_id)).mappings().all()
    history = store.read_runs(quality_path)
    latest = history[0] if history else None
    return {"scope": {"competition_id": competition_id, "season_id": season_id},
        "counts": {"matches": matches, "teams": n(select(func.count()).select_from(teams)),
                   "players": players, "matches_with_events": with_events, "matches_with_provenance": with_source},
        "catalog": [dict(r) for r in catalog], "recent_matches": with_names(db, recent),
        "quality": None if latest is None else {k: latest[k] for k in
            ("run_id", "generated_at", "match_ids", "severity_counts")},
        "coverage_note": "Imported matches only. Competition completeness is unknown."}


def pattern(q):
    return "%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


def search(db, q, kind, limit):
    term = pattern(q.strip())
    def like(col):
        return col.ilike(term, escape="\\")
    home, away = aliased(Team), aliased(Team)
    match_stmt = (select(Match.match_id, Match.date, home.name.label("home"), away.name.label("away"),
                          Competition.name.label("competition"))
        .join(home, home.team_id == Match.home_team_id).join(away, away.team_id == Match.away_team_id)
        .join(Competition, Competition.competition_id == Match.competition_id)
        .where(or_(like(home.name), like(away.name), like(Competition.name), like(cast(Match.match_id, String))))
        .order_by(Match.date.desc().nulls_last(), Match.match_id.desc()))
    queries = {
        "competition": select(Competition.competition_id, Competition.name, Competition.country)
            .where(or_(like(Competition.name), like(cast(Competition.competition_id, String)))).order_by(Competition.name, Competition.competition_id),
        "team": select(Team.team_id, Team.name).where(or_(like(Team.name), like(cast(Team.team_id, String)))).order_by(Team.name, Team.team_id),
        "player": select(Player.player_id, Player.name, Player.nickname).where(or_(like(Player.name), like(Player.nickname),
            like(cast(Player.player_id, String)))).order_by(Player.name, Player.player_id),
        "match": match_stmt,
    }
    groups = []
    for entity, query in queries.items():
        if kind != "all" and kind != entity:
            continue
        rows = db.execute(query.limit(limit + 1)).mappings().all()
        items = []
        for r in rows[:limit]:
            if entity == "match":
                title = (r["home"] or "Home") + " vs " + (r["away"] or "Away")
                detail = " · ".join(str(x) for x in (r["competition"], r["date"], r["match_id"]) if x is not None)
            else:
                title = r["name"] or entity.title() + " " + str(r[entity + "_id"])
                detail = " · ".join(str(r[k]) for k in ("country", "nickname") if r.get(k))
            identifier = r[entity + "_id"]
            route = {"competition": "competition-intelligence?competition=", "team": "team/",
                     "player": "player/", "match": "match/"}[entity]
            items.append({"id": identifier, "title": title, "detail": detail, "href": "#" + route + str(identifier)})
        groups.append({"type": entity, "items": items, "has_more": len(rows) > limit})
    return {"query": q.strip(), "groups": groups}
