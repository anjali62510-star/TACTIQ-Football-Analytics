"""Team profiles over stored matches and existing deterministic analytics."""
from backend.tactiq_ingest.coverage import events_usable, source_status, coverage_summary
from .snapshot_scope import snapshot_request, calculated
import math

from sqlalchemy import func, or_, select

from backend.tactiq_analytics.team import calculate_team_metrics
from backend.tactiq_analytics.shots import calculate_shot_analytics
from backend.tactiq_analytics.passing import calculate_passing_analytics
from backend.tactiq_analytics.player import calculate_player_metrics
from backend.tactiq_db.models import Competition, Match, Team

from .analytics_service import load_snapshot
from .read_service import ResourceNotFound

DEFENSE = ("tackles", "interceptions", "recoveries", "clearances", "blocks",
           "fouls_committed", "yellow_cards", "red_cards")
COUNTS = ("goals_scored", "goals_conceded", "shots", "shots_on_target", "shots_off_target",
          "blocked_shots", "unclassified_shots", "shots_with_xg", "shot_goals",
          "passes_attempted", "completed_passes", "incomplete_passes", "unclassified_passes",
          "key_passes", "progressive_passes", "progressive_evaluable", "progressive_unknown",
          *DEFENSE)
FLOATS = ("xg", "non_penalty_xg")
VERSION = "team-profile-1"


def match_scope(competition_id=None, season_id=None):
    stmt = select(Match.__table__)
    if competition_id is not None:
        stmt = stmt.where(Match.competition_id == competition_id)
    if season_id is not None:
        stmt = stmt.where(Match.season_id == season_id)
    return stmt.subquery()


def directory(session, limit, offset, q=None, competition_id=None, season_id=None):
    matches = match_scope(competition_id, season_id)
    stmt = (select(Team.team_id, Team.name, func.count(matches.c.match_id).label("matches"))
            .join(matches, or_(matches.c.home_team_id == Team.team_id, matches.c.away_team_id == Team.team_id))
            .group_by(Team.team_id, Team.name))
    if q and q.strip():
        stmt = stmt.where(func.lower(Team.name).contains(q.strip().lower(), autoescape=True))
    total = session.scalar(select(func.count()).select_from(stmt.subquery()))
    items = session.execute(stmt.order_by(func.lower(Team.name), Team.team_id).limit(limit).offset(offset)).mappings()
    return {"items": [dict(r) for r in items], "total": total, "limit": limit, "offset": offset}


def identity(session, team_id):
    team = session.get(Team, team_id)
    if team is None:
        raise ResourceNotFound("Team not found.")
    return {"team_id": team.team_id, "name": team.name}


def matches(session, team_id, competition_id=None, season_id=None, side=None, outcome=None, sort="newest"):
    identity(session, team_id)
    stmt = select(Match.__table__)
    condition = (Match.home_team_id == team_id if side == "home" else Match.away_team_id == team_id
                 if side == "away" else or_(Match.home_team_id == team_id, Match.away_team_id == team_id))
    stmt = stmt.where(condition)
    if competition_id is not None:
        stmt = stmt.where(Match.competition_id == competition_id)
    if season_id is not None:
        stmt = stmt.where(Match.season_id == season_id)
    stmt = stmt.order_by(Match.date.asc().nulls_last(), Match.match_id.asc()) if sort == "oldest" else (
        stmt.order_by(Match.date.desc().nulls_last(), Match.match_id.desc()))
    rows = [dict(r) for r in session.execute(stmt).mappings()]
    return [r for r in rows if outcome is None or result(r, team_id) == outcome]


def result(match, team_id):
    a, b = match["home_score"], match["away_score"]
    if a is None or b is None:
        return None
    scored, conceded = (a, b) if match["home_team_id"] == team_id else (b, a)
    return "win" if scored > conceded else "loss" if scored < conceded else "draw"


def performance(session, team_id, match, *, snapshot_source=None, competition_names=None):
    doc, source = snapshot_source if snapshot_source is not None else load_snapshot(session, match["match_id"])
    complete = events_usable(source)
    team = calculated(doc, complete, "team", lambda: calculate_team_metrics(doc, events_complete=complete))
    shot = calculated(doc, complete, "shots", lambda: calculate_shot_analytics(doc, events_complete=complete))
    passing = calculated(doc, complete, "passing", lambda: calculate_passing_analytics(doc, events_complete=complete))
    players = calculated(doc, complete, "players", lambda: calculate_player_metrics(doc, events_complete=complete))
    t = next(r for r in team["teams"] if r["team_id"] == team_id)
    s = next(r["metrics"] for r in shot["teams"] if r["team_id"] == team_id)
    p = next(r["metrics"] for r in passing["teams"] if r["team_id"] == team_id)
    buckets = [r["metrics"] for r in players["players"] + players["unattributed"] if r["team_id"] == team_id]
    def sum_field(key):
        values = [r.get(key) for r in buckets]
        return None if not complete or any(v is None for v in values) else sum(values)
    metrics = {k: t.get(k) for k in ("goals_scored", "goals_conceded", "shots", "shots_on_target",
        "shots_off_target", "blocked_shots", "unclassified_shots", "shots_with_xg", "xg", "non_penalty_xg",
        "passes_attempted", "completed_passes", "incomplete_passes", "unclassified_passes")}
    metrics.update({k: sum_field(k) for k in DEFENSE})
    metrics.update(shot_goals=s["goals"], key_passes=p["key_passes"], progressive_passes=p["progressive_passes"],
                   progressive_evaluable=p["progressive_evaluable"], progressive_unknown=p["progressive_unknown"])
    home = match["home_team_id"] == team_id
    opponent = match["away_team_id"] if home else match["home_team_id"]
    names = {r["team_id"]: r.get("name") for r in doc["teams"]}
    comp = session.get(Competition, match["competition_id"]) if competition_names is None else None
    return {"match_id": match["match_id"], "source_coverage": source_status(source),
            "observed_events": len(doc["events"]) if events_usable(source) else None,
            "date": match["date"], "competition_id": match["competition_id"],
            "competition_name": competition_names.get(match["competition_id"]) if competition_names is not None else comp.name if comp else None, "season_id": match["season_id"],
            "side": "home" if home else "away", "opponent_id": opponent, "opponent_name": names.get(opponent),
            "outcome": result(match, team_id), "home_score": match["home_score"], "away_score": match["away_score"],
            "metrics": finish(metrics), "warnings": list(dict.fromkeys(team["warnings"] + shot["warnings"] + passing["warnings"] + players["warnings"]))}


def finish(m):
    classified = None if m["completed_passes"] is None or m["incomplete_passes"] is None else (
        m["completed_passes"] + m["incomplete_passes"])
    m["shot_accuracy_pct"] = (100 * m["shots_on_target"] / m["shots"] if m["shots"]
        and m["shots_on_target"] is not None and m["unclassified_shots"] == 0 else None)
    m["pass_completion_pct"] = 100 * m["completed_passes"] / classified if classified else None
    m["conversion_pct"] = (100 * m["shot_goals"] / m["shots"]
        if m["shots"] and m["shot_goals"] is not None and m["unclassified_shots"] == 0 else None)
    m["goals_minus_xg"] = (m["shot_goals"] - m["xg"] if m["shot_goals"] is not None
        and m["xg"] is not None and m["unclassified_shots"] == 0 else None)
    m["goal_difference"] = (m["goals_scored"] - m["goals_conceded"]
        if m["goals_scored"] is not None and m["goals_conceded"] is not None else None)
    return m


def combine(rows):
    def total(values, floating=False):
        return None if not values or any(v is None for v in values) else (math.fsum(values) if floating else sum(values))
    metrics = {k: total([r["metrics"].get(k) for r in rows], k in FLOATS) for k in (*COUNTS, *FLOATS)}
    outcomes = [r["outcome"] for r in rows]
    fields = (*COUNTS, *FLOATS, "shot_accuracy_pct", "pass_completion_pct", "conversion_pct",
              "goals_minus_xg", "goal_difference")
    eligible = {k: sum(r["metrics"].get(k) is not None for r in rows) for k in fields}
    return {"matches": len(rows), "source_coverage": coverage_summary(rows), "metric_eligible_matches": eligible, "home_matches": sum(r["side"] == "home" for r in rows),
            "away_matches": sum(r["side"] == "away" for r in rows),
            **{({"win": "wins", "draw": "draws", "loss": "losses"}[k]): None if None in outcomes else outcomes.count(k) for k in ("win", "draw", "loss")},
            "metrics": finish(metrics)}


@snapshot_request
def aggregate(session, team_id, **filters):
    records = matches(session, team_id, **filters)
    rows = [performance(session, team_id, m) for m in records]
    return {"team_id": team_id, "metric_version": VERSION, **combine(rows),
            "trend": [{"match_id": r["match_id"], "date": r["date"], "side": r["side"], "outcome": r["outcome"],
                       **{k: r["metrics"][k] for k in ("goals_scored", "goals_conceded", "xg")}} for r in reversed(rows)],
            "by_side": {side: combine([r for r in rows if r["side"] == side]) if any(r["side"] == side for r in rows)
                        else None for side in ("home", "away")},
            "warnings": list(dict.fromkeys(w for r in rows for w in r["warnings"]))}


def history(session, team_id, limit, offset, **filters):
    records = matches(session, team_id, **filters)
    return {"items": [performance(session, team_id, m) for m in records[offset:offset + limit]],
            "total": len(records), "limit": limit, "offset": offset}
