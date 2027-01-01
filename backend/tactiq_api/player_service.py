"""Player directory and profiles over stored lineups and existing match analytics."""
from backend.tactiq_ingest.coverage import events_usable, source_status, coverage_summary
from .snapshot_scope import snapshot_request, calculated
from collections import defaultdict
import math

from sqlalchemy import func, select

from backend.tactiq_analytics.passing import calculate_passing_analytics
from backend.tactiq_analytics.player import COUNTS, METRIC_VERSION, calculate_player_metrics
from backend.tactiq_analytics.sample_context import appearance, exposure
from backend.tactiq_db.models import Competition, Lineup, Match, Player, PositionInterval, Season, Team

from .analytics_service import load_snapshot
from .read_service import ResourceNotFound

TOTAL_FIELDS = (*COUNTS, "assists", "xg", "non_penalty_xg", "progressive_passes")


def scoped_lineups(team_id=None, competition_id=None, season_id=None):
    stmt = select(Lineup.match_id, Lineup.team_id, Lineup.player_id).join(Match, Match.match_id == Lineup.match_id)
    if team_id is not None:
        stmt = stmt.where(Lineup.team_id == team_id)
    if competition_id is not None:
        stmt = stmt.where(Match.competition_id == competition_id)
    if season_id is not None:
        stmt = stmt.where(Match.season_id == season_id)
    return stmt.subquery()


def identities(session, players, scope):
    if not players:
        return []
    ids = [p["player_id"] for p in players]
    teams, positions, matches = defaultdict(dict), defaultdict(set), defaultdict(set)
    stmt = (select(scope.c.player_id, scope.c.match_id, Team.team_id, Team.name)
            .join(Team, Team.team_id == scope.c.team_id).where(scope.c.player_id.in_(ids)))
    for pid, mid, tid, name in session.execute(stmt):
        teams[pid][tid] = name
        matches[pid].add(mid)
    stmt = (select(scope.c.player_id, PositionInterval.position)
            .join(PositionInterval, (PositionInterval.match_id == scope.c.match_id) &
                  (PositionInterval.player_id == scope.c.player_id))
            .where(scope.c.player_id.in_(ids), PositionInterval.position.is_not(None)))
    for pid, position in session.execute(stmt):
        positions[pid].add(position)
    return [{**p, "teams": [{"team_id": tid, "name": name} for tid, name in sorted(teams[p["player_id"]].items())],
             "positions": sorted(positions[p["player_id"]]), "listed_matches": len(matches[p["player_id"]])}
            for p in players]


def directory(session, limit, offset, q=None, **filters):
    scope = scoped_lineups(**filters)
    stmt = select(Player.__table__).where(Player.player_id.in_(select(scope.c.player_id)))
    if q and q.strip():
        stmt = stmt.where(func.lower(Player.name).contains(q.strip().lower(), autoescape=True))
    total = session.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = [dict(r) for r in session.execute(stmt.order_by(func.lower(Player.name), Player.player_id)
                                           .limit(limit).offset(offset)).mappings()]
    return {"items": identities(session, rows, scope), "total": total, "limit": limit, "offset": offset}


def identity(session, player_id):
    row = session.execute(select(Player.__table__).where(Player.player_id == player_id)).mappings().first()
    if row is None:
        raise ResourceNotFound("Player not found.")
    return identities(session, [dict(row)], scoped_lineups())[0]


def performances(session, player_id, **filters):
    identity(session, player_id)
    scope = scoped_lineups(**filters)
    stmt = (select(Match.__table__, scope.c.team_id.label("player_team_id"))
            .join(scope, scope.c.match_id == Match.match_id).where(scope.c.player_id == player_id)
            .order_by(Match.date.desc().nulls_last(), Match.match_id.desc()))
    matches = [dict(r) for r in session.execute(stmt).mappings()]
    return matches


def performance(session, player_id, match, *, snapshot_source=None, competition_names=None):
    snapshot, source = snapshot_source if snapshot_source is not None else load_snapshot(session, match["match_id"])
    result = calculated(snapshot, events_usable(source), "players", lambda: calculate_player_metrics(snapshot, events_complete=events_usable(source)))
    row = next(p for p in result["players"] if p["player_id"] == player_id)
    passing = calculated(snapshot, events_usable(source), "passing", lambda: calculate_passing_analytics(snapshot, events_complete=events_usable(source)))
    pass_row = next((p for p in passing["players"] if p["player_id"] == player_id), None)
    progressive = (pass_row["metrics"]["progressive_passes"] if pass_row else
                   0 if passing["coverage_complete"] else None)
    metrics = {**row["metrics"], "progressive_passes": progressive}
    if "assists" not in metrics:
        metrics["assists"] = 0 if metrics["passes_attempted"] is not None else None
    teams = {t["team_id"]: t.get("name") for t in snapshot["teams"]}
    tid = row["team_id"]
    opponent = match["away_team_id"] if tid == match["home_team_id"] else match["home_team_id"]
    competition = session.get(Competition, match["competition_id"]) if competition_names is None else None
    return {"match_id": match["match_id"], "source_coverage": source_status(source),
            "observed_events": len(snapshot["events"]) if events_usable(source) else None,
            "date": match["date"], "competition_id": match["competition_id"],
            "competition_name": competition_names.get(match["competition_id"]) if competition_names is not None else competition.name if competition else None, "season_id": match["season_id"],
            "team_id": tid, "team_name": teams.get(tid), "opponent_id": opponent, "opponent_name": teams.get(opponent),
            "started": row["started"], "appearance_status": row["appearance_status"],
            "side": "home" if tid == match["home_team_id"] else "away", "substituted_on": row["substituted_on"],
            "substituted_off": row["substituted_off"], "playing_seconds": row["playing_seconds"],
            "metrics": metrics, "warnings": result["warnings"]}


def history(session, player_id, limit, offset, **filters):
    matches = performances(session, player_id, **filters)
    return {"items": [performance(session, player_id, m) for m in matches[offset:offset + limit]],
            "total": len(matches), "limit": limit, "offset": offset}


@snapshot_request
def aggregate(session, player_id, **filters):
    matches = performances(session, player_id, **filters)
    rows = [performance(session, player_id, m) for m in matches]
    return combine(player_id, rows)


def combine(player_id, rows):
    def total(values):
        return None if any(v is None for v in values) else sum(values)
    played = [r for r in rows if appearance(r) is True]
    unknown = any(appearance(r) is None for r in rows)
    metrics = {}
    for field in TOTAL_FIELDS:
        values = [r["metrics"].get(field) for r in played]
        metrics[field] = None if not played or unknown or any(v is None for v in values) else (
            math.fsum(values) if field in ("xg", "non_penalty_xg") else sum(values))
    classified = (None if metrics["completed_passes"] is None or metrics["incomplete_passes"] is None else
                  metrics["completed_passes"] + metrics["incomplete_passes"])
    metrics["pass_completion_pct"] = 100 * metrics["completed_passes"] / classified if classified else None
    metrics["shot_accuracy_pct"] = (100 * metrics["shots_on_target"] / metrics["shots"]
        if metrics["shots"] and metrics["shots_on_target"] is not None and metrics["unclassified_shots"] == 0 else None)
    appearances = [appearance(r) for r in rows]
    participation = {"listed_matches": len(rows), "appearances": total(appearances),
                     "starts": total([r["started"] for r in rows]),
                     "substituted_on": total([r["substituted_on"] for r in rows]),
                     "substituted_off": total([r["substituted_off"] for r in rows]),
                     "playing_seconds": total([r["playing_seconds"] for r in rows])}
    eligible = {k: sum(r["metrics"].get(k) is not None for r in played)
                for k in (*TOTAL_FIELDS, "pass_completion_pct", "shot_accuracy_pct")}
    return {"player_id": player_id, "metric_version": METRIC_VERSION, "source_coverage": coverage_summary(rows),
            "metric_eligible_matches": eligible, "participation": participation,
            "exposure": exposure(rows, metrics), "metrics": metrics, "warnings": list(dict.fromkeys(w for r in rows for w in r["warnings"]))}

def teams(session, limit, offset):
    stmt = select(Team.team_id, Team.name).join(Lineup, Team.team_id == Lineup.team_id).distinct()
    total = session.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = session.execute(stmt.order_by(Team.name, Team.team_id).limit(limit).offset(offset)).mappings()
    return {"items": [dict(r) for r in rows], "total": total, "limit": limit, "offset": offset}
