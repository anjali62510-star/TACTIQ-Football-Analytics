"""Quality workspace queries and traceability over existing canonical records."""
from uuid import UUID
from sqlalchemy import select, func
from fastapi import HTTPException
from backend.tactiq_db.models import (Competition, Season, CompetitionSeason, Match, Team, Player,
    Event, Lineup, IngestionRun)
from backend.tactiq_quality import engine, store
from .read_service import ResourceNotFound


def path_for(db, request):
    return store.store_path(db, getattr(request.app.state, "quality_database", None))


def runs(db, request):
    return store.read_runs(path_for(db, request))


def summary(report, history):
    if report is None:
        return None
    previous = next((r for r in history if r["run_id"] != report["run_id"]
                     and r["match_ids"] == report["match_ids"]
                     and r["rules_version"] == report["rules_version"]
                     and r["generated_at"] < report["generated_at"]), None)
    return {**{k: report[k] for k in ("run_id", "generated_at", "rules_version", "match_id",
                                      "match_ids", "severity_counts")},
            "comparison": store.compare_runs(report, previous)}


def select_run(history, run_id=None):
    if run_id:
        result = next((r for r in history if r["run_id"] == str(run_id)), None)
        if result is None:
            raise ResourceNotFound("Validation run not found.")
        return result
    return history[0] if history else None


def overview(db, request):
    history = runs(db, request)
    return {**engine.overview(db), "latest_run": summary(select_run(history), history)}


def validate(db, request, match_id):
    path = path_for(db, request)
    try:
        report = engine.validate(db, match_id)
    except LookupError as exc:
        raise ResourceNotFound("Match not found.") from exc
    return store.save_run(path, report)


def issue_page(db, request, run_id, severity, q, sort, order, limit, offset):
    report = select_run(runs(db, request), run_id)
    rows = report["issues"] if report else []
    if severity:
        rows = [i for i in rows if i["severity"] == severity]
    if q:
        rows = [i for i in rows if q.casefold() in " ".join(
            [i["rule"], i["description"], i["entity"], *i["source_ids"]]).casefold()]
    rank = {"critical": 0, "warning": 1, "informational": 2}
    rows = sorted(rows, key=lambda i: (rank[i["severity"]] if sort == "severity" else i[sort], i["id"]),
                  reverse=order == "desc")
    return {"items": rows[offset:offset+limit], "total": len(rows), "limit": limit,
            "offset": offset, "run_id": report["run_id"] if report else None}


def reliability(db, request, run_id):
    report = select_run(runs(db, request), run_id)
    if not report:
        return {"run_id": None, "modules": [], "limitations": engine.LIMITATIONS}
    audits = report["audits"]
    ready = [a for a in audits if a["declared_complete"] and a["events"]]
    n = len(ready)
    events = sum(a["events"] for a in ready)
    players = sum(a["players"] for a in ready)
    shots = sum(a["shots"] for a in ready)
    passes = sum(a["passes"] for a in ready)
    xg = sum(a["missing_xg"] for a in ready)
    sp = sum(a["unknown_shots"] for a in ready)
    pp = sum(a["unknown_passes"] for a in ready)
    modules = []
    for name, method in engine.METHODS.items():
        is_shot = name == "Shot analytics"
        is_pass = name == "Passing analytics"
        observations = shots if is_shot else passes if is_pass else players if "Player" in name else events
        missing = xg if is_shot else None
        unknown = sp if is_shot else pp if is_pass else None
        group = {"Team performance": "team", "Player performance": "player",
                 "Shot analytics": "shot", "Passing analytics": "passing"}.get(name)
        available = (None if not audits else bool(n) and
                     (all(a["reconciliation"].get(group) in ("pass", "partial") for a in ready)
                      if group else True))
        modules.append({"module": name, "source_matches": n, "sample_size": len(audits),
            "available_observations": observations, "missing_required_fields": missing,
            "unavailable_classifications": unknown, "calculation_available": available,
            "methodology": "docs/methodology/" + method + ".md",
            "limitations": ["Availability indicates input eligibility and, for core metrics, reconciliation; individual metrics may remain unavailable.",
                            "Cross-match findings require sufficient comparable matches."] if name in
                ("Team scouting", "Player scouting", "Opposition analysis", "Competition intelligence") else
                ["Missing optional fields can make individual metrics unavailable."]})
    return {"run_id": report["run_id"], "modules": modules, "limitations": engine.LIMITATIONS}


def provenance(db, entity, identifier, limit, offset):
    if entity in ("event", "ingestion_run"):
        try:
            identifier = str(UUID(identifier))
        except ValueError as exc:
            raise HTTPException(422, "Expected a source UUID.") from exc
    else:
        try:
            identifier = int(identifier)
            if identifier < 1 or identifier > 9223372036854775807:
                raise ValueError()
        except ValueError as exc:
            raise HTTPException(422, "Expected a positive source ID.") from exc
    models = {"competition": (Competition, Competition.competition_id), "season": (Season, Season.season_id),
        "match": (Match, Match.match_id), "team": (Team, Team.team_id), "player": (Player, Player.player_id),
        "event": (Event, Event.event_id), "ingestion_run": (IngestionRun, IngestionRun.run_id)}
    model, key = models[entity]
    if db.scalar(select(key).where(key == identifier).limit(1)) is None:
        raise ResourceNotFound("Source entity not found.")
    if entity in ("competition", "season", "team", "player"):
        if entity == "competition":
            scope = select(Match.match_id).where(Match.competition_id == identifier)
        elif entity == "season":
            scope = select(Match.match_id).where(Match.season_id == identifier)
        elif entity == "team":
            scope = select(Match.match_id).where((Match.home_team_id == identifier) | (Match.away_team_id == identifier))
        else:
            scope = select(Lineup.match_id).where(Lineup.player_id == identifier).distinct()
        total = db.scalar(select(func.count()).select_from(scope.subquery())) or 0
        mids = list(db.scalars(scope.order_by("match_id").limit(limit).offset(offset)))
        rows = [(None, mid) for mid in mids]
        if total == 0:
            total, rows = 1, [(None, None)] if offset == 0 else []
    else:
        total = db.scalar(select(func.count()).select_from(model).where(key == identifier)) or 0
        found = db.scalars(select(model).where(key == identifier).order_by(*model.__table__.primary_key.columns)
                           .limit(limit).offset(offset)).all()
        rows = [(row, getattr(row, "match_id", None)) for row in found]
    records = []
    for row, mid in rows:
        fields = {"competition": ("competition_id", "name"), "season": ("season_id", "name"),
            "match": ("match_id", "competition_id", "season_id", "home_team_id", "away_team_id"),
            "team": ("team_id", "name"), "player": ("player_id", "name"),
            "event": ("event_id", "match_id", "team_id", "player_id", "event_type_name"),
            "ingestion_run": ("run_id", "match_id")}[entity]
        ids = {k: getattr(row, k) for k in fields} if row is not None else {entity + "_id": identifier}
        if mid is not None:
            ids["match_id"] = mid
        links = []
        for key_name, route in (("match_id", "match"), ("team_id", "team"), ("player_id", "player")):
            if ids.get(key_name):
                links.append({"label": "Match center" if route == "match" else route.title() + " profile",
                              "href": "#" + route + "/" + str(ids[key_name])})
        if entity == "competition":
            links.append({"label": "Competition intelligence", "href": "#competition-intelligence?competition=" + str(identifier)})
        run = row if entity == "ingestion_run" else (db.scalars(select(IngestionRun)
            .where(IngestionRun.match_id == mid).order_by(IngestionRun.created_at.desc()).limit(1)).first()
            if mid else None)
        source = None if run is None else {"dataset": "StatsBomb Open Data", "source_revision": run.source_revision,
            "input_fingerprint": run.input_fingerprint, "canonical_version": run.canonical_version,
            "normalization_version": run.normalization_version, "run_id": run.run_id}
        records.append({"identifiers": ids, "source": source, "links": links,
                        "methodology": ["docs/methodology/data-quality.md"]})
    return {"entity_type": entity, "entity_id": str(identifier), "records": records,
            "total": total, "limit": limit, "offset": offset}
