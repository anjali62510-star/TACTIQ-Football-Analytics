"""Read-only player scouting orchestration over imported match snapshots."""
from backend.tactiq_ingest.coverage import events_usable, source_status, coverage_summary
from .snapshot_scope import snapshot_request, calculated
from collections import defaultdict
from sqlalchemy import select
from backend.tactiq_analytics.player import calculate_player_metrics
from backend.tactiq_analytics.passing import calculate_passing_analytics
from backend.tactiq_analytics.player_scouting import summarize, appearance
from backend.tactiq_analytics.selection import validate_selection
from backend.tactiq_analytics.sample_context import sample_context
from backend.tactiq_db.models import Lineup, Match, Player, PositionInterval, Team, Competition, Season, CompetitionSeason
from .analytics_service import load_snapshots
from .read_service import ResourceNotFound


class ScoutingFilterError(ValueError):
    pass


def validate_scope(session, team_id=None, competition_id=None, season_id=None):
    for value, model in ((team_id, Team), (competition_id, Competition), (season_id, Season)):
        if value is not None and session.get(model, value) is None:
            raise ScoutingFilterError("Unknown " + model.__name__.lower() + " ID.")
    if competition_id is not None and season_id is not None:
        if session.get(CompetitionSeason, (competition_id, season_id)) is None:
            raise ScoutingFilterError("Season does not belong to competition.")


def scope_matches(session, *, team_id=None, competition_id=None, season_id=None):
    validate_scope(session, team_id, competition_id, season_id)
    stmt = select(Match.match_id).join(Lineup, Lineup.match_id == Match.match_id).distinct()
    for value, column in ((team_id, Lineup.team_id), (competition_id, Match.competition_id),
                          (season_id, Match.season_id)):
        if value is not None:
            stmt = stmt.where(column == value)
    return set(session.scalars(stmt))


def match_rows(session, match_ids, *, team_id=None):
    """Compute each match once, regardless of the number of players returned."""
    result = defaultdict(list)
    ids = sorted(match_ids)
    for start in range(0, len(ids), 5):
        snapshots = load_snapshots(session, ids[start:start+5])
        for mid, (doc, source) in snapshots.items():
            complete = events_usable(source)
            player_data = calculated(doc, complete, "players", lambda: calculate_player_metrics(doc, events_complete=complete))
            passing = calculated(doc, complete, "passing", lambda: calculate_passing_analytics(doc, events_complete=complete))
            passes = {(r["team_id"], r["player_id"]): r["metrics"] for r in passing["players"]}
            match = doc["match"]
            names = {t["team_id"]: t.get("name") for t in doc["teams"]}
            positions = defaultdict(set)
            for interval in doc["position_intervals"]:
                if interval.get("position"):
                    positions[interval["player_id"]].add(interval["position"])
            for player in player_data["players"]:
                tid, pid = player["team_id"], player["player_id"]
                if team_id is not None and tid != team_id:
                    continue
                metrics = dict(player["metrics"])
                pm = passes.get((tid, pid))
                for field in ("crosses", "through_balls", "progressive_passes"):
                    metrics[field] = pm[field] if pm else (0 if passing["coverage_complete"] else None)
                metrics["goal_contribution"] = (metrics["goals"] + metrics["assists"]
                    if metrics["goals"] is not None and metrics["assists"] is not None else None)
                opponent = match["away_team_id"] if tid == match["home_team_id"] else match["home_team_id"]
                result[pid].append({"match_id": mid, "date": match["date"],
                    "competition_id": match["competition_id"], "season_id": match["season_id"],
                    "team_id": tid, "team_name": names.get(tid), "opponent_id": opponent,
                    "opponent_name": names.get(opponent), "positions": sorted(positions[pid]),
                    "started": player["started"], "appearance_status": player["appearance_status"],
                    "side": "home" if tid == match["home_team_id"] else "away",
                    "substituted_on": player["substituted_on"],
                    "substituted_off": player["substituted_off"], "playing_seconds": player["playing_seconds"],
                    "metrics": metrics, "source_coverage": source_status(source),
                    "observed_events": len(doc["events"]) if complete else None, "source_revision": source.get("source_revision") if source else None,
                    "snapshot_fingerprint": source.get("snapshot_fingerprint") if source else None,
                    "warnings": player_data["warnings"]})
    for rows in result.values():
        rows.sort(key=lambda r: (r["date"] or "", r["match_id"]), reverse=True)
    return result


def selected_rows(session, player_id, *, team_id=None, competition_id=None, season_id=None, match_ids=None):
    player = session.get(Player, player_id)
    if player is None:
        raise ResourceNotFound("Player not found.")
    scope = scope_matches(session, team_id=team_id, competition_id=competition_id, season_id=season_id)
    roster_stmt = select(Lineup.match_id).where(Lineup.player_id == player_id)
    if team_id is not None:
        roster_stmt = roster_stmt.where(Lineup.team_id == team_id)
    roster = set(session.scalars(roster_stmt))
    eligible = scope & roster
    try:
        eligible = validate_selection(eligible, match_ids)
    except ValueError as exc:
        raise ScoutingFilterError(str(exc)) from exc
    return player, match_rows(session, eligible, team_id=team_id).get(player_id, [])


@snapshot_request
def report(session, player_id, **scope):
    player, rows = selected_rows(session, player_id, **scope)
    warnings = ["Playing time is estimated from event clocks. Findings describe the selected sample only.",
                "Upstream event completeness is unknown. Recurrence requires reconciled source records."]
    if len({(r["competition_id"], r["season_id"]) for r in rows}) > 1:
        warnings.append("Multiple competition or season scopes are pooled. Interpret comparisons with care.")
    return {"player_id": player_id, "name": player.name, **summarize(rows),
            "sample_context": sample_context(rows, "player"),
            "matches": rows, "scope": scope,
            "warnings": warnings}


SORTS = ("name", "appearances", "playing_seconds", "goals", "assists", "shots", "xg",
         "goal_contribution", "passes_attempted", "tackles")


@snapshot_request
def directory(session, *, limit, offset, q=None, team_id=None, competition_id=None, season_id=None,
              position=None, min_appearances=1, min_estimated_minutes=None, sort="name", order="asc"):
    if sort not in SORTS or order not in ("asc", "desc"):
        raise ScoutingFilterError("Unsupported sort.")
    scope = scope_matches(session, team_id=team_id, competition_id=competition_id, season_id=season_id)
    try:
        validate_selection(scope)
    except ValueError as exc:
        raise ScoutingFilterError(str(exc)) from exc
    if position is not None and session.scalar(select(PositionInterval.position).where(
            PositionInterval.position == position).limit(1)) is None:
        raise ScoutingFilterError("Unknown recorded position.")
    data = match_rows(session, scope, team_id=team_id)
    names = dict(session.execute(select(Player.player_id, Player.name).where(Player.player_id.in_(data))).all())
    items = []
    for pid, rows in data.items():
        name = names.get(pid)
        if q and q.strip().casefold() not in (name or "").casefold():
            continue
        positions = sorted({p for r in rows for p in r["positions"]})
        if position and position not in positions:
            continue
        summary = summarize(rows)
        part = summary["participation"]
        if part["confirmed_appearances"] < min_appearances:
            continue
        if min_estimated_minutes is not None and (part["playing_seconds"] is None or
                part["playing_seconds"] < min_estimated_minutes * 60):
            continue
        cov = summary["source_coverage"]
        items.append({"player_id": pid, "name": name, "positions": positions,
            "ranking_eligible": bool(cov["selected_matches"] and cov["reconciled_matches"] == cov["selected_matches"]
                                     and not part["unknown_appearances"]),
            "teams": [{"team_id": tid, "name": next(r["team_name"] for r in rows if r["team_id"] == tid)}
                      for tid in sorted({r["team_id"] for r in rows})],
            "participation": part, "source_coverage": coverage_summary([r for r in rows if appearance(r) is True]), "metrics": {k:v for k,v in summary["metrics"].items()
                if k in ("goals", "assists", "shots", "xg", "goal_contribution", "passes_attempted", "tackles")}})
    def key(item):
        if sort == "name":
            return (item["name"] or "").casefold()
        if sort == "appearances":
            return item["participation"]["appearances"]
        if sort == "playing_seconds":
            return item["participation"]["playing_seconds"]
        if not item["ranking_eligible"]:
            return None
        return item["metrics"][sort]["total"]
    items.sort(key=lambda r: r["player_id"])
    known = [r for r in items if key(r) is not None]
    unknown = [r for r in items if key(r) is None]
    known.sort(key=key, reverse=order == "desc")
    items = known + unknown
    return {"items": items[offset:offset+limit], "total": len(items), "limit": limit, "offset": offset}
