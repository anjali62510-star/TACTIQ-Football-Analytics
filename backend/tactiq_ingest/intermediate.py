"""Offline source verification and canonical projection for the approved 36 matches."""
import hashlib
import json
from pathlib import Path

from .canonical import project
from .intermediate_scope import CATALOG_SHA256, load_selection, select_fixtures
from .normalize import VERSION, normalize_event, normalize_lineups
from .source import BASE_URL, REVISION
from .source_validation import parse_array, validate_pair
from .wsl_scope import FULL_SEASON_IDS

PILOT_ROOT = Path(r"C:\Users\Anjali\Projects\TACTIQ-pilots\wsl-2023-24-4b73468")
SOURCE_ROOT = PILOT_ROOT / "source"
VALIDATION_ROOT = SOURCE_ROOT / "full-season-validation"


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def checked_bytes(path, expected):
    raw = path.read_bytes()
    if digest(raw) != expected:
        raise ValueError("Source fingerprint mismatch: " + str(path))
    return raw


def catalog_file(relative, expected=None):
    path = SOURCE_ROOT / "raw" / REVISION / relative
    meta = json.loads(path.with_suffix(".meta.json").read_text(encoding="utf-8"))
    if meta.get("revision") != REVISION or meta.get("url") != BASE_URL + relative:
        raise ValueError("Catalog provenance mismatch: " + relative)
    if expected and meta.get("sha256") != expected:
        raise ValueError("Catalog fingerprint differs from frozen manifest")
    raw = checked_bytes(path, meta["sha256"])
    return parse_array(raw), meta


def preflight():
    selection = load_selection()
    report = json.loads((VALIDATION_ROOT / "reports/source-validation.json").read_text(encoding="utf-8"))
    if (report.get("revision") != REVISION or set(map(int, report["matches"])) != set(FULL_SEASON_IDS)
            or len(report["matches"]) != 132):
        raise ValueError("Validated source catalog scope differs")
    competitions, cp = catalog_file("competitions.json")
    matches, mp = catalog_file("matches/37/281.json", CATALOG_SHA256)
    if {m["match_id"] for m in matches} != set(FULL_SEASON_IDS):
        raise ValueError("Frozen match catalog differs")
    if select_fixtures(matches) != tuple(r["match_id"] for r in selection["matches"]):
        raise ValueError("Selection does not reproduce")
    for mid, row in report["matches"].items():
        if row["state"] != "validated" or row["revision"] != REVISION:
            raise ValueError("Unvalidated source match " + mid)
        for kind in ("events", "lineups"):
            item = row["files"][kind]
            if (item["status"] != "validated" or item["revision"] != REVISION
                    or item["url"] != BASE_URL + kind + "/" + mid + ".json"):
                raise ValueError("Source provenance mismatch: " + mid)
            path = VALIDATION_ROOT / "validated" / mid / (kind + ".json")
            with path.open("rb") as f:
                actual = hashlib.file_digest(f, "sha256").hexdigest()
            if actual != item["sha256"]:
                raise ValueError("Validated source changed: " + str(path))
    for row in selection["matches"]:
        for kind in ("events", "lineups"):
            if row[kind + "_sha256"] != report["matches"][str(row["match_id"])]["files"][kind]["sha256"]:
                raise ValueError("Frozen source fingerprint differs")
    return selection, report, competitions, matches, cp, mp


def build_document(mid, context):
    selection, report, competitions, matches, cp, mp = context
    entry = next((r for r in selection["matches"] if r["match_id"] == mid), None)
    if entry is None:
        raise ValueError("Match outside intermediate selection")
    files = report["matches"][str(mid)]["files"]
    data, provenance = {}, {"competitions": cp, "matches": mp}
    for kind in ("events", "lineups"):
        raw = checked_bytes(VALIDATION_ROOT / "validated" / str(mid) / (kind + ".json"),
                            entry[kind + "_sha256"])
        data[kind] = parse_array(raw)
        provenance[kind] = {k: files[kind][k] for k in ("url", "revision", "sha256", "retrieved_at")}
    summary, _ = validate_pair(mid, competitions, matches, data["events"], data["lineups"])
    events = [normalize_event(e, mid, 37, 281) for e in data["events"]]
    fingerprints = {k: v["sha256"] for k, v in provenance.items()}
    fingerprint = digest(json.dumps([VERSION, fingerprints], sort_keys=True).encode())
    coverage = {"version": "source-counts-1", "match_id": mid, "retrieval": "recorded",
        "parsing": "passed", "normalization": "passed", "parsed_events": len(events),
        "normalized_events": len(events), "unique_event_ids": len({e["event_id"] for e in events}),
        "source_sha256": provenance["events"]["sha256"], "authoritative_expected_events": None}
    snapshot = {"coverage": coverage, "match_id": mid, "competition_id": 37, "season_id": 281,
        "normalization_version": VERSION, "fingerprint": fingerprint, "provenance": provenance,
        "events": events, "lineups": normalize_lineups(data["lineups"], mid)}
    match = next(m for m in matches if m["match_id"] == mid)
    competition = next(c for c in competitions if (c["competition_id"], c["season_id"]) == (37, 281))
    doc = project(snapshot, match, competition)
    raw_events = data["events"]
    expected = {"events": len(raw_events), "lineups": sum(len(t["lineup"]) for t in data["lineups"]),
        "position_intervals": sum(len(p.get("positions") or []) for t in data["lineups"] for p in t["lineup"]),
        "passes": sum(e["type"]["name"] == "Pass" for e in raw_events),
        "shots": sum(e["type"]["name"] == "Shot" for e in raw_events),
        "substitutions": sum(e["type"]["name"] == "Substitution" for e in raw_events),
        "event_links": sum(len(e.get("related_events") or []) +
            int((e.get("pass") or {}).get("assisted_shot_id") is not None) +
            int((e.get("shot") or {}).get("key_pass_id") is not None) for e in raw_events)}
    if any(len(doc[k]) != n for k, n in expected.items()):
        raise ValueError("Source/canonical count mismatch for " + str(mid))
    return doc, expected, summary["warnings"]
