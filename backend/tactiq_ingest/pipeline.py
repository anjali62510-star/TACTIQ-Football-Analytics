"""Coordinate validation and atomic local normalized snapshots."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from .normalize import VERSION, normalize_event, normalize_lineups
from .source import assert_match_enabled, match_scope, match_sources
from .validation import Diagnostics, integer, validate_events, validate_lineups


def validate_match(documents: dict, match_id: int, competition: int, season: int) -> tuple[set[int], Diagnostics]:
    diagnostics = Diagnostics()
    catalogs = documents.get("competitions")
    if not isinstance(catalogs, list) or not any(
        isinstance(c, dict) and c.get("competition_id") == competition
        and c.get("season_id") == season for c in catalogs
    ):
        diagnostics.error("competitions", "competition/season pair unavailable")
    matches = documents.get("matches")
    found = [m for m in matches if isinstance(m, dict) and m.get("match_id") == match_id] if isinstance(matches, list) else []
    if len(found) != 1:
        diagnostics.error("matches", "expected exactly one matching match ID")
        return set(), diagnostics
    match = found[0]
    comp = match.get("competition")
    season_info = match.get("season")
    if (not isinstance(comp, dict) or comp.get("competition_id") != competition
            or not isinstance(season_info, dict) or season_info.get("season_id") != season):
        diagnostics.error("matches", "competition/season mismatch")
    teams = set()
    for side in ("home_team", "away_team"):
        team = match.get(side)
        tid = team.get(side + "_id") if isinstance(team, dict) else None
        if not integer(tid):
            diagnostics.error("matches", f"invalid {side} reference")
        else:
            teams.add(tid)
    if len(teams) != 2:
        diagnostics.error("matches", "expected two distinct teams")
    return teams, diagnostics


def atomic_write(path: Path, payload: Any) -> None:
    from .source import publish_bytes
    raw = (json.dumps(payload, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")
    publish_bytes(path, raw)


def process_documents(root: Path, match_id: int, competition: int, season: int,
                      documents: dict, provenance: dict) -> dict:
    assert_match_enabled(match_id, competition, season)
    teams, diagnostics = validate_match(documents, match_id, competition, season)
    events = documents.get("events")
    event_checks = validate_events(events, teams)
    lineup_checks = validate_lineups(documents.get("lineups"), teams)
    for check in (event_checks, lineup_checks):
        diagnostics.errors.extend(check.errors)
        diagnostics.warnings.extend(check.warnings)
    result = {"match_id": match_id, "inserted": 0, "updated": 0, "skipped": 0,
              "rejected": 0, "errors": diagnostics.errors, "warnings": diagnostics.warnings}
    if diagnostics.errors:
        result["rejected"] = len(events) if isinstance(events, list) else 0
        return result
    try:
        normalized = [normalize_event(e, match_id, competition, season) for e in events]
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        diagnostics.error("normalization", str(exc))
        result["rejected"] = len(events)
        return result
    fingerprints = {key: item["sha256"] for key, item in provenance.items()}
    fingerprint = hashlib.sha256(json.dumps([VERSION, fingerprints], sort_keys=True).encode()).hexdigest()
    path = root / "processed" / str(match_id) / "snapshot.json"
    if path.exists():
        previous = json.loads(path.read_text(encoding="utf-8"))
        if previous.get("fingerprint") != fingerprint:
            diagnostics.error("snapshot", "different input or version; preserve existing snapshot and use a new storage directory")
            result["rejected"] = len(events)
            return result
        result["skipped"] = len(events)
        return result
    coverage = {"version": "source-counts-1", "match_id": match_id,
                "retrieval": "recorded", "parsing": "passed", "normalization": "passed",
                "parsed_events": len(events), "normalized_events": len(normalized),
                "unique_event_ids": len({e["event_id"] for e in normalized}),
                "source_sha256": provenance.get("events", {}).get("sha256"),
                "authoritative_expected_events": None}
    snapshot = {"coverage": coverage, "match_id": match_id, "competition_id": competition, "season_id": season,
                "normalization_version": VERSION, "fingerprint": fingerprint,
                "provenance": provenance, "events": normalized,
                "lineups": normalize_lineups(documents["lineups"], match_id),
                "warnings": diagnostics.warnings}
    atomic_write(path, snapshot)
    result["inserted"] = len(normalized)
    return result


def ingest_match(root: Path, match_id: int, manifest=None) -> dict:
    competition, season = match_scope(match_id, manifest)
    documents, provenance = match_sources(root, match_id, manifest)
    return process_documents(root, match_id, competition, season, documents, provenance)
