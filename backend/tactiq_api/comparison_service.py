"""Compare existing profile analytics within one explicit, shared scope."""
from sqlalchemy import select

from backend.tactiq_db.models import Competition, CompetitionSeason, IngestionRun, Season
from . import player_service, team_service
from .read_service import ResourceNotFound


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
        pair = session.get(CompetitionSeason, (competition_id, season_id))
        if pair is None:
            raise ComparisonFilterError("Season does not belong to the selected competition.")


def select_matches(records, date_from, date_to, sample_limit):
    # Existing services return newest first, with undated matches last.
    rows = [r for r in records if (date_from is None or r["date"] is not None and r["date"] >= date_from)
            and (date_to is None or r["date"] is not None and r["date"] <= date_to)]
    return rows[:sample_limit] if sample_limit is not None else rows


def compare_entity(session, mode, entity_id, scope):
    if mode == "team":
        entity = team_service.identity(session, entity_id)
        records = team_service.matches(session, entity_id, competition_id=scope["competition_id"],
                                       season_id=scope["season_id"])
        selected = select_matches(records, scope["date_from"], scope["date_to"], scope["sample_limit"])
        rows = [team_service.performance(session, entity_id, m) for m in selected]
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
        entity = player_service.identity(session, entity_id)
        records = player_service.performances(session, entity_id, competition_id=scope["competition_id"],
                                              season_id=scope["season_id"])
        selected = select_matches(records, scope["date_from"], scope["date_to"], scope["sample_limit"])
        rows = [player_service.performance(session, entity_id, m) for m in selected]
        combined = player_service.combine(entity_id, rows)
        context = {k: combined["participation"][k] for k in ("appearances", "starts", "playing_seconds")}
        metrics = combined["metrics"]
        version = combined["metric_version"]
    if not rows:
        metrics = dict.fromkeys(metrics)
    coverage = {key: sum(r["metrics"].get(key) is not None for r in rows) for key in metrics}
    dates = [m["date"] for m in selected if m["date"] is not None]
    ids = [r["match_id"] for r in rows]
    runs = {}
    if ids:
        stmt = (select(IngestionRun.match_id, IngestionRun.source_revision, IngestionRun.input_fingerprint)
                .where(IngestionRun.match_id.in_(ids)).order_by(IngestionRun.created_at.desc()))
        for mid, revision, fingerprint in session.execute(stmt):
            runs.setdefault(mid, {"source_revision": revision, "input_fingerprint": fingerprint})
    sources = [{"match_id": m["match_id"], "date": m["date"],
                **runs.get(m["match_id"], {"source_revision": None, "input_fingerprint": None})} for m in selected]
    return {"id": entity_id, "name": entity["name"], "metric_version": version, "metrics": metrics,
            "context": context, "sample": {"matches": len(rows), "first_date": min(dates) if dates else None,
            "last_date": max(dates) if dates else None, "undated_matches": len(rows) - len(dates),
            "sources": sources}, "coverage": coverage,
            "warnings": list(dict.fromkeys(w for r in rows for w in r["warnings"]))}


def compare(session, mode, left_id, right_id, **scope):
    if left_id == right_id:
        raise ComparisonFilterError("Choose two different entities.")
    validate_scope(session, scope["competition_id"], scope["season_id"], scope["date_from"], scope["date_to"])
    left = compare_entity(session, mode, left_id, scope)
    right = compare_entity(session, mode, right_id, scope)
    window = lambda e: [r["date"] for r in e["sample"]["sources"]]
    return {"mode": mode, "scope": scope, "left": left, "right": right,
            "sample_windows_differ": window(left) != window(right) or
            bool(left["sample"]["undated_matches"] or right["sample"]["undated_matches"]),
            "source": "StatsBomb Open Data"}
