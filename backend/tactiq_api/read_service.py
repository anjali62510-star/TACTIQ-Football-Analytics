"""Read-only queries over the existing TACTIQ schema."""
from sqlalchemy import func, or_, select

from backend.tactiq_db.models import (Competition, CompetitionSeason, Event, Match,
                                      Season, Shot, Substitution)
from backend.tactiq_analytics.player import _card
from backend.tactiq_analytics.shot_rules import classify_shot


class ResourceNotFound(Exception):
    """A requested source resource does not exist."""


def require_match(session, match_id):
    row = session.execute(select(Match.__table__).where(Match.match_id == match_id)).mappings().first()
    if row is None:
        raise ResourceNotFound("Match not found.")
    return dict(row)


def page(session, statement, limit, offset):
    total = session.scalar(select(func.count()).select_from(statement.order_by(None).subquery()))
    items = session.execute(statement.limit(limit).offset(offset)).mappings().all()
    return {"items": [dict(r) for r in items], "total": total, "limit": limit, "offset": offset}


def competitions(session, limit, offset):
    return page(session, select(Competition.__table__).order_by(Competition.competition_id), limit, offset)


def seasons(session, competition_id, limit, offset):
    if session.get(Competition, competition_id) is None:
        raise ResourceNotFound("Competition not found.")
    stmt = (select(Season.__table__).join(CompetitionSeason, Season.season_id == CompetitionSeason.season_id)
            .where(CompetitionSeason.competition_id == competition_id).order_by(Season.season_id))
    return page(session, stmt, limit, offset)


def matches(session, limit, offset, *, competition_id=None, season_id=None, team_id=None, match_date=None):
    stmt = select(Match.__table__)
    if competition_id is not None:
        stmt = stmt.where(Match.competition_id == competition_id)
    if season_id is not None:
        stmt = stmt.where(Match.season_id == season_id)
    if team_id is not None:
        stmt = stmt.where(or_(Match.home_team_id == team_id, Match.away_team_id == team_id))
    if match_date is not None:
        stmt = stmt.where(Match.date == match_date)
    return page(session, stmt.order_by(Match.match_id.desc()), limit, offset)


def events(session, match_id, limit, offset, *, team_id=None, player_id=None, event_type=None, period=None):
    require_match(session, match_id)
    stmt = select(Event.__table__).where(Event.match_id == match_id)
    for column, value in ((Event.team_id, team_id), (Event.player_id, player_id),
                          (Event.event_type_name, event_type), (Event.period, period)):
        if value is not None:
            stmt = stmt.where(column == value)
    return page(session, stmt.order_by(Event.event_index, Event.event_id), limit, offset)


def timeline(session, match_id, limit, offset):
    require_match(session, match_id)
    ev, sh, sub = Event.__table__, Shot.__table__, Substitution.__table__
    stmt = (select(ev, sh.c.outcome.label("shot_outcome"), sh.c.attributes.label("shot_attributes"),
                   sh.c.xg.label("shot_xg"), sub.c.replacement_player_id, sub.c.outcome.label("sub_outcome"))
            .outerjoin(sh, (ev.c.match_id == sh.c.match_id) & (ev.c.event_id == sh.c.event_id))
            .outerjoin(sub, (ev.c.match_id == sub.c.match_id) & (ev.c.event_id == sub.c.event_id))
            .where(ev.c.match_id == match_id, ev.c.event_type_name.in_(
                ("Shot", "Own Goal For", "Substitution", "Foul Committed", "Bad Behaviour")))
            .order_by(ev.c.event_index, ev.c.event_id))
    items = []
    total = 0
    for row in session.execute(stmt.execution_options(yield_per=250)).mappings():
        r = dict(row)
        kind = r["event_type_name"]
        attrs = {}
        if kind == "Shot":
            shot = classify_shot({"outcome": r["shot_outcome"], "attributes": r["shot_attributes"],
                                  "xg": r["shot_xg"]})
            if shot is None or shot.category != "goal":
                continue
            attrs = {"outcome": r["shot_outcome"], "xg": r["shot_xg"]}
        elif kind == "Substitution":
            attrs = {"replacement_player_id": r["replacement_player_id"], "outcome": r["sub_outcome"]}
        elif kind in ("Foul Committed", "Bad Behaviour"):
            card = _card(r)
            if card is None:
                continue
            attrs = {"card": card}
        if offset <= total < offset + limit:
            items.append({k: r[k] for k in ("event_id", "period", "timestamp", "elapsed_ms", "team_id", "player_id")}
                     | {"event_type": kind, "attributes": attrs})
        total += 1
    return {"items": items, "total": total, "limit": limit, "offset": offset}
