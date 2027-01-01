"""Verify single-match insights against the authoritative deterministic rules."""
import hashlib
import json
from urllib.parse import urlsplit

from backend.tactiq_insights.engine import generate


def source_checks(snapshot, source):
    """Check recorded provenance. Source hashes do not establish event coverage."""
    if not isinstance(source, dict):
        return None
    bound = snapshot.get("_evidence_source")
    if bound is not None:
        if source != bound:
            return None
        provenance = snapshot.get("_evidence_provenance")
        snapshot_fp = bound.get("snapshot_fingerprint")
        version = bound.get("normalization_version")
        canonical = bound.get("canonical_version")
    else:
        provenance = snapshot.get("provenance")
        snapshot_fp = snapshot.get("input_fingerprint")
        version = snapshot.get("normalization_version")
        canonical = snapshot.get("canonical_version")
    if not isinstance(provenance, dict) or not all(
        isinstance(provenance.get(k), dict) for k in ("competitions", "matches", "events", "lineups")
    ):
        return None
    revision = source.get("source_revision")
    if not isinstance(revision, str) or len(revision) != 40 or any(c not in "0123456789abcdef" for c in revision):
        return None
    if any(v.get("revision") != revision or not isinstance(v.get("sha256"), str)
           or len(v["sha256"]) != 64 or any(c not in "0123456789abcdef" for c in v["sha256"])
           for v in provenance.values()):
        return None
    hashes = {k: v["sha256"] for k, v in provenance.items()}
    calculated = hashlib.sha256(json.dumps([version, hashes], sort_keys=True).encode()).hexdigest()
    if (not version or canonical != "2" or source.get("canonical_version") != canonical
            or source.get("snapshot_fingerprint") != snapshot_fp or snapshot_fp != calculated
            or source.get("normalization_version", version) != version):
        return None
    mid = snapshot["match"]["match_id"]
    for kind in ("events", "lineups"):
        path = urlsplit(provenance[kind].get("url", "")).path
        if not path.endswith("/" + kind + "/" + str(mid) + ".json") or ("/" + revision + "/") not in path:
            return None
    return {"provenance_present": True,
            "source_retrieval_recorded": all(bool(v.get("retrieved_at")) for v in provenance.values()),
            "snapshot_fingerprint_verified": True}


def structure_checks(snapshot, expected_event_count=None):
    """Only compare counts when an authoritative count is supplied by the caller."""
    mid = snapshot["match"]["match_id"]
    events = snapshot.get("events", [])
    ids = {e.get("event_id") for e in events}
    teams = {t["team_id"] for t in snapshot["teams"]}
    membership = {(r["team_id"], r["player_id"]) for r in snapshot["lineups"]}
    if None in ids or len(ids) != len(events):
        return None
    if any(e.get("match_id") != mid or e.get("team_id") not in teams | {None}
           or (e.get("player_id") is not None and (e.get("team_id"), e["player_id"]) not in membership)
           for e in events):
        return None
    by_id = {e["event_id"]: e for e in events}
    for key, kind in (("passes", "Pass"), ("shots", "Shot"), ("substitutions", "Substitution")):
        rows = snapshot.get(key, [])
        refs = [r.get("event_id") for r in rows]
        if len(refs) != len(set(refs)) or set(refs) != {eid for eid, e in by_id.items() if e.get("event_type_name") == kind}:
            return None
        if any(r.get("match_id") != mid for r in rows):
            return None
    if any(r.get("match_id") != mid or r.get("event_id") not in ids or r.get("target_event_id") not in ids
           for r in snapshot.get("event_links", [])):
        return None
    if expected_event_count is not None and (type(expected_event_count) is not int
            or expected_event_count < 0 or expected_event_count != len(events)):
        return None
    return {"structurally_valid": True, "observed_events": len(events),
            "expected_events": expected_event_count,
            "event_coverage": "verified" if expected_event_count is not None else "unverified"}


def verify_insight(snapshot, source, insight):
    """Regenerate rules from records, then compare the complete supplied result."""
    from backend.tactiq_ingest.coverage import events_usable
    if not events_usable(source):
        return None
    try:
        provenance = source_checks(snapshot, source)
        structure = structure_checks(snapshot)
    except (KeyError, TypeError, ValueError, AttributeError):
        return None
    if not provenance or not structure or insight.get("match_id") != snapshot["match"]["match_id"]:
        return None
    try:
        candidates = generate(snapshot, events_complete=True)["insights"]
    except (ValueError, KeyError, TypeError):
        return None
    authoritative = next((i for i in candidates if i["insight_id"] == insight.get("insight_id")), None)
    if authoritative is None:
        return None
    # Compare all rule output, including metric identity, units, formula, scope, and event IDs.
    try:
        if json.dumps(authoritative, sort_keys=True, allow_nan=False) != json.dumps(insight, sort_keys=True, allow_nan=False):
            return None
    except (TypeError, ValueError):
        return None
    return {**provenance, **structure}
