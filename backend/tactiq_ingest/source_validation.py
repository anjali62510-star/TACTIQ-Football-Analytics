"""Source-only checks for the pinned WSL event and lineup files."""
from __future__ import annotations

import json
from uuid import UUID

from .normalize import elapsed_ms
from .pipeline import validate_match
from .validation import validate_events, validate_lineups

VALIDATOR_VERSION = "wsl-source-1"


class SourceValidationError(ValueError):
    """Source content or provenance failed validation."""


class StructuralValidationError(SourceValidationError):
    """JSON or source structure failed validation."""


class DuplicateSourceError(StructuralValidationError):
    """A source identifier occurs more than once."""


def parse_array(raw: bytes):
    def unique_object(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise StructuralValidationError("Duplicate JSON object key")
            result[key] = value
        return result

    def reject_constant(_):
        raise StructuralValidationError("Non-finite JSON value")

    try:
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object,
                          parse_constant=reject_constant)
    except (UnicodeError, ValueError) as exc:
        raise StructuralValidationError(f"Invalid JSON: {exc}") from exc
    if not isinstance(data, list) or not data:
        raise StructuralValidationError("Expected a nonempty JSON array")
    return data


def validate_pair(mid, catalogs, matches, events, lineups):
    teams, match_check = validate_match({"competitions": catalogs, "matches": matches}, mid, 37, 281)
    checks = [match_check, validate_events(events, teams), validate_lineups(lineups, teams)]
    errors = [error for check in checks for error in check.errors]
    if errors:
        error_type = DuplicateSourceError if any("duplicate" in e.lower() for e in errors) else StructuralValidationError
        raise error_type("; ".join(errors[:12]))
    if not events or not lineups:
        raise StructuralValidationError("Empty event or lineup file")
    warnings = [warning for check in checks for warning in check.warnings]
    players = {(team["team_id"], p["player_id"]) for team in lineups for p in team["lineup"]}
    by_id, indices = {}, set()
    for event in events:
        eid, index = event["id"], event["index"]
        try:
            if str(UUID(eid)) != eid.lower():
                raise ValueError("noncanonical UUID")
            elapsed_ms(event["timestamp"])
        except (ValueError, TypeError, AttributeError) as exc:
            raise StructuralValidationError("Invalid event UUID or timestamp") from exc
        if index <= 0 or index in indices or event["period"] not in (1, 2, 3, 4, 5):
            raise StructuralValidationError("Invalid or duplicate event index/period")
        if event.get("match_id", mid) != mid:
            raise StructuralValidationError("Event match ID mismatch")
        if not isinstance(event["type"].get("name"), str):
            raise StructuralValidationError("Invalid event type name")
        tid = event["team"]["id"]
        pid = (event.get("player") or {}).get("id")
        if pid is not None and (tid, pid) not in players:
            raise StructuralValidationError("Event player outside acting team lineup")
        possession = event.get("possession_team")
        if possession is not None and (not isinstance(possession, dict) or possession.get("id") not in teams):
            raise StructuralValidationError("Invalid possession team")
        for kind, key in (("pass", "recipient"), ("substitution", "replacement")):
            attrs = event.get(kind)
            if attrs is None:
                continue
            if not isinstance(attrs, dict):
                raise StructuralValidationError("Invalid event attributes")
            ref = attrs.get(key)
            if ref is not None and (not isinstance(ref, dict) or (tid, ref.get("id")) not in players):
                raise StructuralValidationError("Event player reference outside acting team lineup")
        by_id[eid] = event
        indices.add(index)
    for event in events:
        related = event.get("related_events")
        if related is not None and (not isinstance(related, list) or
                                    any(not isinstance(x, str) or x not in by_id for x in related)):
            raise StructuralValidationError("Broken related-event reference")
        for kind, key, expected in (("pass", "assisted_shot_id", "Shot"),
                                    ("shot", "key_pass_id", "Pass")):
            ref = (event.get(kind) or {}).get(key)
            if ref is not None and (not isinstance(ref, str) or ref not in by_id or
                                    by_id[ref]["type"].get("name") != expected):
                raise StructuralValidationError("Broken specialized event reference")
    if indices != set(range(1, len(events) + 1)):
        warnings.append("Event indices are not a contiguous sequence starting at 1")
    return {"events": len(events), "lineup_teams": len(lineups), "players": len(players),
            "warnings": warnings}, set(by_id)
