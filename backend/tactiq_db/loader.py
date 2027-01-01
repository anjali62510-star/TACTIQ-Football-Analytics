"""Load canonical v2 records atomically without changing existing source data."""
from __future__ import annotations

import hashlib
import json
from datetime import date, datetime, timezone
from typing import Any
from uuid import UUID

from sqlalchemy import insert, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .models import Base


class LoadError(ValueError):
    """Canonical data conflicts with the schema or existing records."""


ORDER = ("competitions", "seasons", "competition_seasons", "teams", "players",
         "matches", "lineups", "position_intervals", "events", "passes", "shots",
         "substitutions", "event_links")
SHARED = {"competitions", "seasons", "competition_seasons", "teams", "players"}


def canonical_rows(doc: dict) -> tuple[dict[str, list[dict]], str, str]:
    """Map canonical fields to columns. No source normalization occurs here."""
    try:
        if doc["canonical_version"] != "2":
            raise LoadError("Unsupported canonical version")
        match = dict(doc["match"])
        mid = match["match_id"]
        match["date"] = date.fromisoformat(match["date"]) if match.get("date") else None
        comp, season = doc["competition"], doc["season"]
        if (match["competition_id"] != comp["competition_id"]
                or match["season_id"] != season["season_id"]
                or season["competition_id"] != comp["competition_id"]):
            raise LoadError("Competition or season mismatch")
        coverage = doc.get("coverage")
        if coverage is not None:
            from backend.tactiq_ingest.coverage import validate_coverage
            validate_coverage(coverage, mid, doc["events"], doc["provenance"])
        provenance = doc["provenance"]
        revisions = {entry["revision"] for entry in provenance.values()}
        if len(revisions) != 1 or not next(iter(revisions), None):
            raise LoadError("Expected one source revision")
        revision = next(iter(revisions))
        if len(revision) != 40 or any(c not in "0123456789abcdef" for c in revision):
            raise LoadError("Invalid source revision")
        for entry in provenance.values():
            checksum = entry.get("sha256", "")
            if len(checksum) != 64 or any(c not in "0123456789abcdef" for c in checksum):
                raise LoadError("Invalid source checksum")
        if not provenance:
            raise LoadError("Missing provenance")
        rows = {
            "competitions": [comp], "seasons": [{"season_id": season["season_id"], "name": season.get("name")}],
            "competition_seasons": [{k: season[k] for k in ("competition_id", "season_id")}],
            "teams": doc["teams"], "players": doc["players"], "matches": [match],
            "lineups": doc["lineups"],
            "position_intervals": [
                {**{k: v for k, v in p.items() if k not in ("from", "to")},
                 "from_time": p.get("from"), "to_time": p.get("to")}
                for p in doc["position_intervals"]],
            "events": doc["events"], "passes": doc["passes"], "shots": doc["shots"],
            "substitutions": doc["substitutions"], "event_links": doc["event_links"],
        }
        team_ids = {r["team_id"] for r in rows["teams"]}
        if team_ids != {match["home_team_id"], match["away_team_id"]}:
            raise LoadError("Match teams differ from canonical teams")
        membership = {(r["team_id"], r["player_id"]) for r in rows["lineups"]}
        player_ids = {r["player_id"] for r in rows["players"]}
        if {pid for _, pid in membership} != player_ids:
            raise LoadError("Player and lineup IDs differ")
        events = {e["event_id"]: e for e in rows["events"]}
        for e in rows["events"]:
            UUID(e["event_id"])
            tid, pid = e.get("team_id"), e.get("player_id")
            if tid is not None and tid not in team_ids:
                raise LoadError("Event team outside match")
            if pid is not None and (tid, pid) not in membership:
                raise LoadError("Event player outside acting team")
            if e.get("possession_team_id") is not None and e["possession_team_id"] not in team_ids:
                raise LoadError("Possession team outside match")
        for name, kind in (("passes", "Pass"), ("shots", "Shot"), ("substitutions", "Substitution")):
            for row in rows[name]:
                parent = events.get(row["event_id"])
                if not parent or parent.get("event_type_name") != kind:
                    raise LoadError(f"{name}: invalid event reference")
                pid = row.get("recipient_id") if name == "passes" else row.get("replacement_player_id")
                if name != "shots" and pid is not None and (parent.get("team_id"), pid) not in membership:
                    raise LoadError(f"{name}: player outside acting team")
                if name == "substitutions" and row.get("outgoing_player_id") != parent.get("player_id"):
                    raise LoadError("Substitution outgoing player differs from event")
        for name, kind in (("passes", "Pass"), ("shots", "Shot"), ("substitutions", "Substitution")):
            expected = {eid for eid, e in events.items() if e.get("event_type_name") == kind}
            if {r["event_id"] for r in rows[name]} != expected:
                raise LoadError(f"{name}: missing or extra specialized records")
        for link in rows["event_links"]:
            if link["event_id"] not in events or link["target_event_id"] not in events:
                raise LoadError("Unresolved event link")
        for name in ORDER:
            table = Base.metadata.tables[name]
            keys = list(table.primary_key.columns.keys())
            seen = set()
            for row in rows[name]:
                if "match_id" in row and row["match_id"] != mid:
                    raise LoadError(f"{name}: mismatched match ID")
                if set(row) - set(table.columns.keys()):
                    raise LoadError(f"{name}: unknown fields")
                key = tuple(row.get(k) for k in keys)
                if None in key or key in seen:
                    raise LoadError(f"{name}: duplicate or missing primary key")
                seen.add(key)
        payload = {k: v for k, v in doc.items() if k not in ("provenance", "warnings")}
        digest = hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":"),
                                           ensure_ascii=False, allow_nan=False).encode()).hexdigest()
        return rows, revision, digest
    except (KeyError, TypeError, ValueError) as exc:
        if isinstance(exc, LoadError):
            raise
        raise LoadError(f"Malformed canonical record: {exc}") from exc


def primary_key(table, row: dict) -> tuple:
    return tuple(row[c.name] for c in table.primary_key.columns)


def comparable(table, row: dict) -> dict:
    return {c.name: row.get(c.name, {} if c.name == "attributes" else None) for c in table.columns}


def ensure_shared(session: Session, table, row: dict) -> bool:
    expected = comparable(table, row)
    conditions = [c == expected[c.name] for c in table.primary_key.columns]
    existing = session.execute(select(table).where(*conditions)).mappings().first()
    if existing is None:
        session.execute(insert(table), [expected])
        return True
    if dict(existing) != expected:
        raise LoadError(f"Conflicting existing {table.name} source ID")
    return False


def verify_shared(session: Session, rows: dict) -> None:
    for name in SHARED:
        table = Base.metadata.tables[name]
        for row in rows[name]:
            expected = comparable(table, row)
            conditions = [c == expected[c.name] for c in table.primary_key.columns]
            found = session.execute(select(table).where(*conditions)).mappings().first()
            if found is None or dict(found) != expected:
                raise LoadError(f"Conflicting or missing existing {name} source ID")


def verify_match(session: Session, rows: dict, mid: int) -> None:
    """Compare every match-scoped row, including nullable and JSON fields."""
    for name in ORDER:
        if name in SHARED:
            continue
        table = Base.metadata.tables[name]
        expected = {primary_key(table, r): comparable(table, r) for r in rows[name]}
        found = session.execute(select(table).where(table.c.match_id == mid)).mappings()
        actual = {primary_key(table, r): dict(r) for r in found}
        if expected != actual:
            raise LoadError(f"Database verification failed for {name}")


def verify_run(run, doc: dict, revision: str, digest: str) -> None:
    provenance = run["provenance"]
    sources = provenance.get("sources", {})
    stored_hashes = {k: v.get("sha256") for k, v in sources.items()}
    incoming_hashes = {k: v.get("sha256") for k, v in doc["provenance"].items()}
    if (run["source_revision"] != revision or run["input_fingerprint"] != digest
            or stored_hashes != incoming_hashes
            or provenance.get("snapshot_fingerprint") != doc["input_fingerprint"]
            or run["normalization_version"] != doc["normalization_version"]
            or run["canonical_version"] != doc["canonical_version"]
            or provenance.get("coverage") != doc.get("coverage")):
        raise LoadError("Conflicting source provenance or version")


def load_match(factory, doc: dict, dry_run: bool = False, *, permit=None) -> dict:
    from .isolation import verify_import_target
    try:
        verify_import_target(factory.kw.get("bind"), doc, permit)
    except (ValueError, AttributeError) as exc:
        raise LoadError(str(exc)) from exc
    rows, revision, digest = canonical_rows(doc)
    mid = doc["match"]["match_id"]
    counts = {name: {"source": len(rows[name]), "inserted": 0, "existing": 0} for name in ORDER}
    with factory() as session:
        try:
            runs = Base.metadata.tables["ingestion_runs"]
            existing_runs = session.execute(select(runs).where(runs.c.match_id == mid)).mappings().all()
            if existing_runs:
                if any(r["source_revision"] != revision or r["input_fingerprint"] != digest
                       for r in existing_runs):
                    raise LoadError("Conflicting source revision or canonical fingerprint")
                for run in existing_runs:
                    verify_run(run, doc, revision, digest)
                verify_shared(session, rows)
                verify_match(session, rows, mid)
                for count in counts.values():
                    count["existing"] = count["source"]
                status = "existing"
            else:
                matches = Base.metadata.tables["matches"]
                if session.execute(select(matches.c.match_id).where(matches.c.match_id == mid)).first():
                    raise LoadError("Match exists without a completed ingestion run")
                for name in ORDER:
                    table = Base.metadata.tables[name]
                    if name in SHARED:
                        for row in rows[name]:
                            created = ensure_shared(session, table, row)
                            counts[name]["inserted" if created else "existing"] += 1
                    elif rows[name]:
                        session.execute(insert(table), [comparable(table, row) for row in rows[name]])
                        counts[name]["inserted"] = len(rows[name])
                session.execute(insert(runs), {
                    "match_id": mid, "source_revision": revision, "input_fingerprint": digest,
                    "normalization_version": doc["normalization_version"],
                    "canonical_version": doc["canonical_version"],
                    "provenance": {"sources": doc["provenance"], "snapshot_fingerprint": doc["input_fingerprint"],
                                   **({"coverage": doc["coverage"]} if "coverage" in doc else {})},
                    "created_at": datetime.now(timezone.utc),
                })
                verify_match(session, rows, mid)
                stored_run = session.execute(select(runs).where(runs.c.match_id == mid)).mappings().one()
                verify_run(stored_run, doc, revision, digest)
                status = "imported"
            if dry_run:
                session.rollback()
            else:
                session.commit()
            return {"match_id": mid, "status": status, "dry_run": dry_run,
                    "fingerprint": digest, "counts": counts, "verified": True}
        except IntegrityError as exc:
            session.rollback()
            raise LoadError("Database integrity error; match rolled back") from exc
        except Exception:
            session.rollback()
            raise
