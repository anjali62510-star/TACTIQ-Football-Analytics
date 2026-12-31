"""Reconcile parsed source counts without asserting upstream completeness."""


def validate_coverage(coverage, match_id, events, provenance):
    if (not isinstance(coverage, dict) or coverage.get("version") != "source-counts-1"
            or coverage.get("match_id") != match_id
            or coverage.get("source_sha256") != provenance.get("events", {}).get("sha256")):
        raise ValueError("Coverage provenance mismatch")
    checksum = coverage.get("source_sha256")
    if not isinstance(checksum, str) or len(checksum) != 64 or any(c not in "0123456789abcdef" for c in checksum):
        raise ValueError("Invalid event source checksum")
    counts = [coverage.get(k) for k in ("parsed_events", "normalized_events", "unique_event_ids")]
    if any(type(n) is not int or n < 0 for n in counts):
        raise ValueError("Invalid coverage counts")
    ids = [e["event_id"] for e in events]
    if counts != [len(ids), len(ids), len(set(ids))]:
        raise ValueError("Source and canonical event counts differ")
    if coverage.get("authoritative_expected_events") is not None:
        raise ValueError("Independent expected count has no verified authority contract")
    if (coverage.get("retrieval"), coverage.get("parsing"), coverage.get("normalization")) != (
            "recorded", "passed", "passed"):
        raise ValueError("Incomplete ingestion stages")
    return "source_reconciled"


def coverage_status(source, events):
    """A parsed-file reconciliation cannot prove the provider recorded every event."""
    coverage = (source or {}).get("coverage")
    if coverage is None:
        return "unverified"
    if (not isinstance(coverage, dict) or coverage.get("version") != "source-counts-1"
            or any(type(coverage.get(k)) is not int or coverage[k] < 0 for k in
                   ("parsed_events", "normalized_events", "unique_event_ids"))
            or (coverage.get("retrieval"), coverage.get("parsing"), coverage.get("normalization"))
               != ("recorded", "passed", "passed")):
        return "inconsistent"
    ids = [e["event_id"] for e in events]
    if (coverage.get("parsed_events") != len(ids) or coverage.get("normalized_events") != len(ids)
            or coverage.get("unique_event_ids") != len(set(ids)) or len(ids) != len(set(ids))):
        return "inconsistent"
    return "source_reconciled"


def events_usable(source):
    """Legacy coverage remains unverified; known inconsistent inputs are unusable."""
    return source is not None and source.get("event_coverage_status") != "inconsistent"
