"""Adapt one stored match to the canonical analytics contract."""
from sqlalchemy import bindparam, select, text

from backend.tactiq_analytics.passing import calculate_passing_analytics
from backend.tactiq_analytics.passing_network_view import build_network_view
from backend.tactiq_analytics.player import calculate_player_metrics
from backend.tactiq_analytics.shot_map import build_shot_map
from backend.tactiq_analytics.shots import calculate_shot_analytics, summarize
from backend.tactiq_analytics.team import calculate_team_metrics
from backend.tactiq_db.models import (Match, Event, EventLink, IngestionRun, Lineup, Pass, Player,
                                      PositionInterval, Shot, Substitution, Team)

from .read_service import ResourceNotFound
from .snapshot_scope import current, MAX_SNAPSHOTS
from backend.tactiq_ingest.coverage import coverage_status, events_usable


def _sqlite_uuid_text(value):
    """Restore SQLAlchemy's UUID string form for compact SQLite UUID storage."""
    if value is None:
        return None
    value = str(value)
    if len(value) == 32 and "-" not in value:
        value = value.lower()
        return f"{value[:8]}-{value[8:12]}-{value[12:16]}-{value[16:20]}-{value[20:]}"
    if len(value) == 36 and value[8:9] == "-" and value[13:14] == "-":
        return value.lower()
    return value


def _load_snapshots(session, match_ids):
    """Load canonical inputs in batches for shared comparison requests."""
    ids = list(dict.fromkeys(match_ids))
    result = {}
    for start in range(0, len(ids), 100):
        batch = ids[start:start + 100]
        matches = {r["match_id"]: dict(r) for r in session.execute(
            select(Match.__table__).where(Match.match_id.in_(batch))).mappings()}
        team_ids = {m[k] for m in matches.values() for k in ("home_team_id", "away_team_id")}
        teams = {r["team_id"]: dict(r) for r in session.execute(
            select(Team.__table__).where(Team.team_id.in_(team_ids)).order_by(Team.team_id)).mappings()}
        runs = {}
        for run in session.execute(select(IngestionRun.__table__).where(IngestionRun.match_id.in_(batch))
                                   .order_by(IngestionRun.created_at.desc())).mappings():
            runs.setdefault(run["match_id"], run)
        players = {r["player_id"]: dict(r) for r in session.execute(select(Player.__table__)
            .join(Lineup, Player.player_id == Lineup.player_id).where(Lineup.match_id.in_(batch)).distinct()).mappings()}
        for mid, match in matches.items():
            match["date"] = match["date"].isoformat() if match["date"] else None
            run = runs.get(mid)
            source = None if run is None else {k: run[k] for k in (
                "source_revision", "input_fingerprint", "canonical_version", "normalization_version")}
            if source is not None:
                source["snapshot_fingerprint"] = (run["provenance"] or {}).get("snapshot_fingerprint")
            snapshot = {"match": match, "teams": [teams[t] for t in sorted(
                (match["home_team_id"], match["away_team_id"]))], "players": []}
            if source is not None:
                if (run["provenance"] or {}).get("coverage") is not None:
                    source["coverage"] = dict(run["provenance"]["coverage"])
                snapshot["_evidence_source"] = dict(source)
                snapshot["_evidence_provenance"] = (run["provenance"] or {}).get("sources")
            result[mid] = (snapshot, source)
        for name, model in (("lineups", Lineup), ("position_intervals", PositionInterval), ("events", Event),
                            ("passes", Pass), ("shots", Shot), ("substitutions", Substitution),
                            ("event_links", EventLink)):
            table = model.__table__
            for mid in matches:
                result[mid][0][name] = []
            if model is EventLink and session.get_bind().dialect.name == "sqlite":
                statement = text(
                    "SELECT match_id, event_id, target_event_id, kind "
                    "FROM event_links WHERE match_id IN :match_ids"
                ).bindparams(bindparam("match_ids", expanding=True))
                rows = session.execute(statement, {"match_ids": batch}).mappings()
            else:
                rows = session.execute(select(table).where(table.c.match_id.in_(batch))).mappings()
            for row in rows:
                row = dict(row)
                if model is PositionInterval:
                    row["from"], row["to"] = row.pop("from_time"), row.pop("to_time")
                elif model is EventLink and session.get_bind().dialect.name == "sqlite":
                    row["event_id"] = _sqlite_uuid_text(row["event_id"])
                    row["target_event_id"] = _sqlite_uuid_text(row["target_event_id"])
                result[row["match_id"]][0][name].append(row)
        for mid in matches:
            snapshot = result[mid][0]
            snapshot["players"] = [players[pid] for pid in sorted({r["player_id"] for r in snapshot["lineups"]})]
            if result[mid][1] is not None:
                result[mid][1]["event_coverage_status"] = coverage_status(result[mid][1], snapshot["events"])
                snapshot["_evidence_source"] = dict(result[mid][1])
            snapshot["events"].sort(key=lambda e: (e["event_index"], e["event_id"]))
            order = {e["event_id"]: e["event_index"] for e in snapshot["events"]}
            for name in ("passes", "shots", "substitutions"):
                snapshot[name].sort(key=lambda r: (order[r["event_id"]], r["event_id"]))
    return {mid: result[mid] for mid in ids if mid in result}


def load_snapshots(session, match_ids):
    """Reuse read-only snapshots only within an explicitly bounded request scope."""
    ids = list(dict.fromkeys(match_ids))
    scope = current()
    if scope is None:
        return _load_snapshots(session, ids)
    result, missing = {}, []
    transaction = session.get_transaction()
    for mid in ids:
        key = (session, transaction, mid)
        if key in scope.items:
            result[mid] = scope.items[key]
            scope.items.move_to_end(key)
            scope.hits += 1
        else:
            missing.append(mid)
            scope.misses += 1
    if missing:
        loaded = _load_snapshots(session, missing)
        transaction = session.get_transaction()
        for mid, value in loaded.items():
            result[mid] = value
            scope.items[(session, transaction, mid)] = value
            while len(scope.items) > MAX_SNAPSHOTS:
                scope.items.popitem(last=False)
    return {mid: result[mid] for mid in ids if mid in result}


def load_snapshot(session, match_id):
    snapshots = load_snapshots(session, [match_id])
    if match_id not in snapshots:
        raise ResourceNotFound("Match not found.")
    return snapshots[match_id]


def metrics(session, match_id):
    doc, source = load_snapshot(session, match_id)
    complete = events_usable(source)
    return {"match_id": match_id, "source": source,
            "team": calculate_team_metrics(doc, events_complete=complete),
            "player": calculate_player_metrics(doc, events_complete=complete),
            "shots": calculate_shot_analytics(doc, events_complete=complete),
            "passing": calculate_passing_analytics(doc, events_complete=complete)}


def shots(session, match_id, side=None, category=None):
    doc, source = load_snapshot(session, match_id)
    complete = events_usable(source)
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
    data = build_network_view(doc, events_complete=events_usable(source), team_id=team_id,
                              player_id=player_id, min_volume=min_volume)
    data["source"] = source
    edges = data["edges"]
    data["edges"] = {"items": edges[offset:offset + limit], "total": len(edges), "limit": limit, "offset": offset}
    return data
