"""Deterministic validation over stored canonical records. Never writes source data."""
from collections import Counter
from datetime import datetime, timezone
import hashlib
import math
import re

from sqlalchemy import select, func, text
from backend.tactiq_db.models import (Competition, Season, Match, Team, Player, Event,
    Lineup, IngestionRun, Pass, Shot)
from backend.tactiq_api.analytics_service import load_snapshots
from backend.tactiq_analytics.pass_rules import classify_pass
from backend.tactiq_analytics.shot_rules import classify_shot
from backend.tactiq_analytics.quality import verify_match
from backend.tactiq_ingest.coverage import events_usable, source_status

VERSION = "quality-1"
LIMITATIONS = [
    "StatsBomb events describe on-ball actions, not continuous optical tracking.",
    "Missing optional fields and unclassified outcomes are coverage limitations unless a rule requires them.",
    "An ingestion run indicates declared source coverage, not proof that every source event exists.",
    "Integrity checks describe the local database at run time; validation never repairs records.",
]
RULES = {
    "database_integrity": "SQLite integrity check failure",
    "foreign_key": "SQLite foreign key violation",
    "snapshot_invalid": "Stored match cannot be assembled",
    "duplicate_event": "Duplicate event ID within a match",
    "event_team": "Event team outside the match",
    "event_player": "Attributed player outside the team lineup",
    "missing_event_team": "Pass or shot lacks a team",
    "missing_event_player": "Pass or shot lacks player attribution",
    "event_location": "Invalid event coordinates",
    "end_location": "Invalid pass or shot end coordinates",
    "timestamp": "Invalid period or inconsistent event clock",
    "subtype_reference": "Event subtype missing or mismatched",
    "event_link": "Event link references an absent event",
    "missing_xg": "Shot has no supplied xG",
    "shot_outcome": "Unclassified shot outcome",
    "invalid_xg": "Invalid supplied xG",
    "pass_outcome": "Unclassified pass outcome",
    "metric_reconciliation": "Equivalent metric totals disagree",
    "analytics_unavailable": "Analytics reconciliation could not run",
}
METHODS = {
    "Team performance": "team-match", "Player performance": "player-match",
    "Shot analytics": "shot-analytics", "Passing analytics": "passing-analytics",
    "Tactical insights": "tactical-insights", "Team scouting": "cross-match-scouting",
    "Player scouting": "player-scouting", "Opposition analysis": "opposition-analysis",
    "Competition intelligence": "competition-intelligence",
}


def now():
    return datetime.now(timezone.utc).isoformat()


def count(db, model):
    return db.scalar(select(func.count()).select_from(model)) or 0


def overview(db):
    def nonnull(model, col):
        return db.scalar(select(func.count(col)).select_from(model)) or 0
    events = count(db, Event)
    shots = count(db, Shot)
    return {
        "counts": {"competitions": count(db, Competition), "seasons": count(db, Season),
                   "matches": count(db, Match), "teams": count(db, Team),
                   "players": count(db, Player), "events": events,
                   "ingestion_runs": count(db, IngestionRun)},
        "coverage": {
            "event_team": {"present": nonnull(Event, Event.team_id), "total": events},
            "event_player": {"present": nonnull(Event, Event.player_id), "total": events},
            "event_location": {"present": nonnull(Event, Event.location), "total": events},
            "shot_xg": {"present": nonnull(Shot, Shot.xg), "total": shots},
        },
        "source_revisions": sorted(set(db.scalars(select(IngestionRun.source_revision).distinct()))),
        "ingestion_status": None,  # The existing ingestion table records successful imports only.
        "latest_ingestion_at": (lambda v: v.isoformat() if v else None)(db.scalar(select(func.max(IngestionRun.created_at)))),
        "matches_with_provenance": db.scalar(select(func.count(func.distinct(IngestionRun.match_id)))) or 0,
    }


def valid_location(loc):
    return (isinstance(loc, (list, tuple)) and len(loc) >= 2
            and all(type(v) in (int, float) and math.isfinite(v) for v in loc[:2])
            and 0 <= loc[0] <= 120 and 0 <= loc[1] <= 80)


def module_coverage(snapshot, source, reconciliation, missing_xg, unknown_shots, unknown_passes):
    """Audit the existing calculation inputs and execute insight/aggregate primitives."""
    from backend.tactiq_insights import generate
    from backend.tactiq_analytics.competition import match_facts
    from backend.tactiq_analytics.cross_match import aggregate
    from backend.tactiq_analytics.player_scouting import summarize, appearance

    complete = events_usable(source)
    events = snapshot["events"]
    players = {r["player_id"] for r in snapshot["lineups"]}
    team_missing = sum(e["team_id"] is None for e in events if e["event_type_name"] in ("Pass", "Shot"))
    player_missing = sum(e["player_id"] is None for e in events if e["event_type_name"] in ("Pass", "Shot"))
    result = {}
    def put(name, observations, missing=None, unknown=None, available=None):
        result[name] = {"observations": observations, "missing": missing, "unknown": unknown,
                        "available": available}
    put("Team performance", 2 if complete else 0, team_missing, None,
        complete and reconciliation.get("team") in ("pass", "partial"))
    put("Player performance", len(players) if complete else 0, player_missing, None,
        complete and reconciliation.get("player") in ("pass", "partial"))
    put("Shot analytics", len(snapshot["shots"]) if complete else 0, missing_xg, unknown_shots,
        complete and reconciliation.get("shot") in ("pass", "partial"))
    put("Passing analytics", len(snapshot["passes"]) if complete else 0, None, unknown_passes,
        complete and reconciliation.get("passing") in ("pass", "partial"))
    try:
        insights = generate(snapshot, events_complete=complete)
        put("Tactical insights", len(insights["insights"]), None, None, complete)
        facts = match_facts(snapshot, source)
        put("Competition intelligence", 1 if complete else 0, None, None, complete)
        for team in facts["teams"]:
            aggregate([{"metrics": team["metrics"]}])
        put("Team scouting", len(facts["teams"]) if complete else 0, None, None, complete)
        put("Opposition analysis", len(facts["teams"]) if complete else 0, None, None, complete)
        played = [r for r in facts["players"] if appearance(r) is True]
        for row in facts["players"]:
            summarize([row])
        put("Player scouting", len(played) if complete else 0,
            len(facts["players"]) - len(played), None, complete and bool(played))
    except (ValueError, KeyError, TypeError, StopIteration):
        # Unexecuted modules remain unavailable rather than receiving invented counts.
        pass
    return result


def validate(db, match_id=None):
    stamp = now()
    ids = list(db.scalars(select(Match.match_id).order_by(Match.match_id)))
    if match_id is not None:
        if match_id not in ids:
            raise LookupError("Match not found.")
        ids = [match_id]
    issues = {}
    audits = []
    def issue(rule, severity, description, entity, mid, source_id, advice):
        key = hashlib.sha256(f"{VERSION}|{rule}|{mid}|{entity}".encode()).hexdigest()[:24]
        item = issues.setdefault(key, {"id": key, "rule": rule, "severity": severity,
            "description": description, "entity": entity, "match_id": mid, "count": 0,
            "source_ids": [], "investigation": advice, "detected_at": stamp})
        item["count"] += 1
        if source_id is not None and str(source_id) not in item["source_ids"] and len(item["source_ids"]) < 20:
            item["source_ids"].append(str(source_id))
    dialect = db.get_bind().dialect.name
    if dialect == "sqlite":
        for row in db.execute(text("PRAGMA integrity_check")):
            if row[0] != "ok":
                issue("database_integrity", "critical", "SQLite integrity check failed.", "database", None,
                      None, "Investigate a copy of the database with SQLite tools.")
        for row in db.execute(text("PRAGMA foreign_key_check")):
            issue("foreign_key", "critical", "Foreign key violation.", "database", None,
                  f"{row[0]}:{row[1]}", "Inspect the referenced table and source import.")
    for mid in ids:
        try:
            snapshot, source = load_snapshots(db, [mid])[mid]
        except (ValueError, KeyError, TypeError):
            issue("snapshot_invalid", "critical", "Canonical snapshot could not be assembled.",
                  "match", mid, mid, "Inspect source references and subtype records.")
            continue
        events = snapshot["events"]
        by_id = {e["event_id"]: e for e in events}
        roster = {(r["team_id"], r["player_id"]) for r in snapshot["lineups"]}
        teams = {snapshot["match"]["home_team_id"], snapshot["match"]["away_team_id"]}
        for eid, n in Counter(e["event_id"] for e in events).items():
            if n > 1:
                issue("duplicate_event", "critical", "Duplicate source event ID within match.", "event",
                      mid, eid, "Compare the source export and import keys.")
        for e in events:
            eid = e["event_id"]
            if e["event_type_name"] in ("Pass", "Shot"):
                if e["team_id"] is None:
                    issue("missing_event_team", "critical", "Pass or shot has no team reference.", "event",
                          mid, eid, "Check the source team ID.")
                if e["player_id"] is None:
                    issue("missing_event_player", "informational", "Pass or shot lacks player attribution.", "event",
                          mid, eid, "Keep player-level attribution unavailable until the source is verified.")
            if e["team_id"] is not None and e["team_id"] not in teams:
                issue("event_team", "critical", "Event team is outside the match.", "event", mid, eid,
                      "Check the match and team source IDs.")
            if e["player_id"] is not None and (e["team_id"], e["player_id"]) not in roster:
                issue("event_player", "critical", "Event player is absent from the team lineup.", "event",
                      mid, eid, "Check lineup membership and source attribution.")
            if e["location"] is not None and not valid_location(e["location"]):
                issue("event_location", "warning", "Event location is outside the 120 × 80 pitch.", "event",
                      mid, eid, "Inspect original coordinates.")
            ts = re.fullmatch(r"(\d{2}):(\d{2}):(\d{2})(?:\.(\d{1,6}))?", e["timestamp"] or "")
            ms = None if not ts else ((int(ts[1])*3600 + int(ts[2])*60 + int(ts[3]))*1000
                                      + int(((ts[4] or "") + "000")[:3]))
            if (not ts or int(ts[2]) >= 60 or int(ts[3]) >= 60 or e["period"] not in (1,2,3,4,5)
                    or ms != e["elapsed_ms"]):
                issue("timestamp", "warning", "Invalid or inconsistent period timestamp.", "event", mid, eid,
                      "Compare timestamp and elapsed milliseconds with the source.")
        for table, expected in (("passes", "Pass"), ("shots", "Shot"), ("substitutions", "Substitution")):
            subtype_ids = {r["event_id"] for r in snapshot[table]}
            for e in events:
                if e["event_type_name"] == expected and e["event_id"] not in subtype_ids:
                    issue("subtype_reference", "critical", "Event subtype is missing or mismatched.", table,
                          mid, e["event_id"], "Inspect the event and subtype source records.")
            for r in snapshot[table]:
                e = by_id.get(r["event_id"])
                if not e or e["event_type_name"] != expected:
                    issue("subtype_reference", "critical", "Subtype does not match its event type.", table,
                          mid, r["event_id"], "Inspect the event and subtype source records.")
                if r.get("end_location") is not None and not valid_location(r["end_location"]):
                    issue("end_location", "warning", "Invalid subtype end location.", table, mid, r["event_id"],
                          "Inspect original coordinates.")
        for link in snapshot["event_links"]:
            if link["event_id"] not in by_id or link["target_event_id"] not in by_id:
                issue("event_link", "critical", "Event link references a missing event.", "event_link", mid,
                      link["event_id"], "Check both source event IDs.")
        missing_xg = unknown_shot = unknown_pass = 0
        for s in snapshot["shots"]:
            if s["xg"] is None:
                missing_xg += 1
                issue("missing_xg", "informational", "Shot has no supplied xG.", "shot", mid, s["event_id"],
                      "Treat xG totals as unavailable when coverage is incomplete.")
            try:
                c = classify_shot(s)
                if c and c.category == "unclassified":
                    unknown_shot += 1
                    issue("shot_outcome", "warning", "Shot outcome is unclassified.", "shot", mid, s["event_id"],
                          "Review the source outcome and classification rules.")
            except ValueError:
                issue("invalid_xg", "critical", "Shot xG is invalid.", "shot", mid, s["event_id"],
                      "Compare xG with the source.")
        for p in snapshot["passes"]:
            if classify_pass(p) == "unknown":
                unknown_pass += 1
                issue("pass_outcome", "informational", "Pass outcome is unclassified.", "pass", mid,
                      p["event_id"], "Inspect the outcome and classification rules.")
        reconciliation = {}
        try:
            result = verify_match(snapshot, events_complete=events_usable(source))
            for group, check in result["checks"].items():
                reconciliation[group] = check["status"]
                for failure in check["failures"]:
                    issue("metric_reconciliation", "critical", "Equivalent analytics totals disagree.",
                          group, mid, failure["context"], "Inspect the metric definitions and source scope.")
        except (ValueError, KeyError, TypeError, StopIteration):
            issue("analytics_unavailable", "warning", "Analytics could not be reconciled.", "match", mid,
                  mid, "Inspect source coverage and metric validation errors.")
        missing_xg = sum(s["xg"] is None for s in snapshot["shots"])
        module_audit = module_coverage(snapshot, source, reconciliation, missing_xg, unknown_shot, unknown_pass)
        audits.append({"match_id": mid, "events": len(events), "players": len(snapshot["players"]),
            "shots": len(snapshot["shots"]), "passes": len(snapshot["passes"]),
            "missing_xg": missing_xg, "unknown_shots": unknown_shot, "unknown_passes": unknown_pass,
            "missing_location": sum(e["location"] is None for e in events),
            "missing_player": sum(e["player_id"] is None for e in events),
            "source_revision": source.get("source_revision") if source else None,
            "declared_complete": False, "source_coverage": source_status(source),
            "reconciliation": reconciliation, "modules": module_audit})
    rows = sorted(issues.values(), key=lambda x: (x["severity"], x["id"]))
    for row in rows:
        row["source_ids"].sort()
    return {"generated_at": stamp, "rules_version": VERSION, "match_id": match_id,
            "match_ids": ids, "severity_counts": {s: sum(i["severity"] == s for i in rows)
            for s in ("critical", "warning", "informational")}, "issues": rows,
            "audits": audits, "rules": RULES, "limitations": LIMITATIONS}
