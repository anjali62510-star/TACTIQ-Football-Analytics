"""Adapt one stored match to the canonical analytics contract."""
from sqlalchemy import select

from backend.tactiq_analytics.passing import calculate_passing_analytics
from backend.tactiq_analytics.passing_network_view import build_network_view
from backend.tactiq_analytics.player import calculate_player_metrics
from backend.tactiq_analytics.shot_map import build_shot_map
from backend.tactiq_analytics.shots import calculate_shot_analytics, summarize
from backend.tactiq_analytics.team import calculate_team_metrics
from backend.tactiq_db.models import (Event, EventLink, IngestionRun, Lineup, Pass, Player,
                                      PositionInterval, Shot, Substitution, Team)

from .read_service import require_match


def load_snapshot(session, match_id):
    match = require_match(session, match_id)
    run = session.execute(select(IngestionRun.__table__).where(IngestionRun.match_id == match_id)
                          .order_by(IngestionRun.created_at.desc()).limit(1)).mappings().first()
    source = None if run is None else {k: run[k] for k in (
        "source_revision", "input_fingerprint", "canonical_version", "normalization_version")}
    if source is not None:
        source["snapshot_fingerprint"] = (run["provenance"] or {}).get("snapshot_fingerprint")
    match["date"] = match["date"].isoformat() if match["date"] else None
    teams = session.execute(select(Team.__table__).where(
        Team.team_id.in_((match["home_team_id"], match["away_team_id"])))).mappings().all()
    players = session.execute(select(Player.__table__).join(Lineup, Player.player_id == Lineup.player_id)
                              .where(Lineup.match_id == match_id)).mappings().all()
    snapshot = {"match": match, "teams": [dict(r) for r in teams], "players": [dict(r) for r in players]}
    for name, model in (("lineups", Lineup), ("position_intervals", PositionInterval), ("events", Event),
                        ("passes", Pass), ("shots", Shot), ("substitutions", Substitution),
                        ("event_links", EventLink)):
        table = model.__table__
        rows = [dict(r) for r in session.execute(select(table).where(table.c.match_id == match_id)).mappings()]
        if model is PositionInterval:
            for row in rows:
                row["from"], row["to"] = row.pop("from_time"), row.pop("to_time")
        snapshot[name] = rows
    # Restore source event order for analytics that preserve input ordering.
    snapshot["events"].sort(key=lambda e: (e["event_index"], e["event_id"]))
    order = {e["event_id"]: e["event_index"] for e in snapshot["events"]}
    for name in ("passes", "shots", "substitutions"):
        snapshot[name].sort(key=lambda r: (order[r["event_id"]], r["event_id"]))
    return snapshot, source


def metrics(session, match_id):
    doc, source = load_snapshot(session, match_id)
    complete = source is not None
    return {"match_id": match_id, "source": source,
            "team": calculate_team_metrics(doc, events_complete=complete),
            "player": calculate_player_metrics(doc, events_complete=complete),
            "shots": calculate_shot_analytics(doc, events_complete=complete),
            "passing": calculate_passing_analytics(doc, events_complete=complete)}


def shots(session, match_id, side=None, category=None):
    doc, source = load_snapshot(session, match_id)
    complete = source is not None
    shot_map = build_shot_map(doc, events_complete=complete)
    analytics = calculate_shot_analytics(doc, events_complete=complete)
    records = [r for r in shot_map["records"] if (side is None or r["side"] == side)
               and (category is None or r["category"] == category)]
    selection = {"side": side, "category": category,
                 "metrics": summarize(records, complete=shot_map["coverage_complete"]),
                 "teams": [{"team_id": t["team_id"], "team_name": t["team_name"],
                            "metrics": summarize([r for r in records if r["team_id"] == t["team_id"]],
                                                 complete=shot_map["coverage_complete"])}
                           for t in analytics["teams"]]}
    return {"match_id": match_id, "source": source, "analytics": analytics,
            "map": shot_map, "selection": selection}


def network(session, match_id, limit, offset, team_id=None, player_id=None, min_volume=1):
    doc, source = load_snapshot(session, match_id)
    data = build_network_view(doc, events_complete=source is not None, team_id=team_id,
                              player_id=player_id, min_volume=min_volume)
    data["source"] = source
    edges = data["edges"]
    data["edges"] = {"items": edges[offset:offset + limit], "total": len(edges), "limit": limit, "offset": offset}
    return data
