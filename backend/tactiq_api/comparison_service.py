"""Compare existing profile analytics within one explicit, shared scope."""
from .snapshot_scope import snapshot_request
from sqlalchemy import select

from backend.tactiq_db.models import Competition, CompetitionSeason, Season
from . import analytics_service, player_service, team_service
from backend.tactiq_analytics.selection import validate_selection
from backend.tactiq_analytics.sample_context import appearance, sample_context, compare_context
from backend.tactiq_ingest.coverage import source_status


class ComparisonFilterError(ValueError):
    pass


def validate_scope(session, competition_id, season_id, date_from, date_to):
    if date_from and date_to and date_from > date_to:
        raise ComparisonFilterError("Start date must be on or before end date.")
    if competition_id is not None and session.get(Competition, competition_id) is None:
        raise ComparisonFilterError("Competition not found.")
    if season_id is not None and session.get(Season, season_id) is None:
        raise ComparisonFilterError("Season not found.")
    if competition_id is not None and season_id is not None:
        if session.get(CompetitionSeason, (competition_id, season_id)) is None:
            raise ComparisonFilterError("Season does not belong to the selected competition.")


def select_matches(records, date_from, date_to, sample_limit):
    # Existing services return newest first, with undated matches last.
    rows = [r for r in records if (date_from is None or r["date"] is not None and r["date"] >= date_from)
            and (date_to is None or r["date"] is not None and r["date"] <= date_to)]
    chosen = rows[:sample_limit] if sample_limit is not None else rows
    try:
        validate_selection(range(len(chosen)))
    except ValueError as exc:
        raise ComparisonFilterError(str(exc)) from exc
    return chosen


def prepare(session, mode, entity_id, scope):
    service = team_service if mode == "team" else player_service
    entity = service.identity(session, entity_id)
    records = service.matches(session, entity_id, competition_id=scope["competition_id"],
                              season_id=scope["season_id"]) if mode == "team" else (
        service.performances(session, entity_id, competition_id=scope["competition_id"], season_id=scope["season_id"]))
    return entity, select_matches(records, scope["date_from"], scope["date_to"], scope["sample_limit"])


def compare_entity(session, mode, entity_id, prepared, snapshots, competition_names):
    entity, selected = prepared
    service = team_service if mode == "team" else player_service
    rows = [service.performance(session, entity_id, m, snapshot_source=snapshots[m["match_id"]],
                                competition_names=competition_names) for m in selected]
    if mode == "team":
        combined = team_service.combine(rows)
        context = {k: combined[k] for k in ("home_matches", "away_matches", "wins", "draws", "losses")}
        for side in ("home", "away"):
            subset = [r for r in rows if r["side"] == side]
            venue = team_service.combine(subset) if subset else None
            for key in ("wins", "draws", "losses"):
                context[side + "_" + key] = venue[key] if venue else None
        metrics = combined["metrics"]
        version = team_service.VERSION
    else:
        combined = player_service.combine(entity_id, rows)
        context = {k: combined["participation"][k] for k in ("appearances", "starts", "playing_seconds")}
        metrics = combined["metrics"]
        version = combined["metric_version"]
    for r, m in zip(rows, selected):
        r["source_available"] = snapshots[m["match_id"]][1] is not None
        r["source_coverage"] = source_status(snapshots[m["match_id"]][1])
    sample_details = sample_context(rows, mode)
    player_exposure = combined.get("exposure") if mode == "player" else None
    if not rows:
        metrics = dict.fromkeys(metrics)
    eligible = [r for r in rows if appearance(r) is True] if mode == "player" else rows
    coverage = {key: sum(r["metrics"].get(key) is not None for r in eligible) for key in metrics}
    dates = [m["date"] for m in selected if m["date"] is not None]
    sources = []
    for m in selected:
        source = snapshots[m["match_id"]][1] or {}
        sources.append({"match_id": m["match_id"], "date": m["date"],
                        "source_revision": source.get("source_revision"),
                        "input_fingerprint": source.get("input_fingerprint")})
    return {"id": entity_id, "name": entity["name"], "metric_version": version, "metrics": metrics,
            "context": context, "sample_context": sample_details, "exposure": player_exposure, "sample": {"matches": len(rows), "first_date": min(dates) if dates else None,
            "last_date": max(dates) if dates else None, "undated_matches": len(rows) - len(dates),
            "sources": sources}, "coverage": coverage,
            "warnings": list(dict.fromkeys(w for r in rows for w in r["warnings"]))}


@snapshot_request
def compare(session, mode, left_id, right_id, **scope):
    if left_id == right_id:
        raise ComparisonFilterError("Choose two different entities.")
    validate_scope(session, scope["competition_id"], scope["season_id"], scope["date_from"], scope["date_to"])
    prepared = [prepare(session, mode, entity_id, scope) for entity_id in (left_id, right_id)]
    matches = [m for _, selected in prepared for m in selected]
    snapshots = analytics_service.load_snapshots(session, [m["match_id"] for m in matches])
    comp_ids = {m["competition_id"] for m in matches}
    names = dict(session.execute(select(Competition.competition_id, Competition.name)
                                 .where(Competition.competition_id.in_(comp_ids))).all()) if comp_ids else {}
    left, right = [compare_entity(session, mode, entity_id, item, snapshots, names)
                   for entity_id, item in zip((left_id, right_id), prepared)]
    window = lambda e: [r["date"] for r in e["sample"]["sources"]]
    quality = compare_context(left["sample_context"], right["sample_context"], left["exposure"], right["exposure"])
    return {"mode": mode, "scope": scope, "left": left, "right": right, "quality": quality,
            "sample_windows_differ": window(left) != window(right) or
            bool(left["sample"]["undated_matches"] or right["sample"]["undated_matches"]),
            "source": "StatsBomb Open Data"}
