"""Project Day 4 snapshots into canonical, relational-shaped records."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from .pipeline import atomic_write, ingest_match
from .source import MATCHES, SourceError, match_scope, read_source

CANONICAL_VERSION = "2"


def without(record: dict, keys: set[str]) -> dict:
    return {key: value for key, value in record.items() if key not in keys}


def reference_id(value: Any) -> int | None:
    return value.get("id") if isinstance(value, dict) else None


def project(snapshot: dict, match: dict, competition: dict) -> dict:
    """Build canonical records without mutating the source snapshot."""
    mid = snapshot["match_id"]
    cid, sid = snapshot["competition_id"], snapshot["season_id"]
    if match.get("match_id") != mid:
        raise ValueError("Match metadata does not match snapshot")
    teams, players, lineups, positions = [], [], [], []
    team_ids, player_teams = set(), {}
    for team in snapshot["lineups"]:
        tid = team["team_id"]
        team_ids.add(tid)
        teams.append({"team_id": tid, "name": team.get("team_name")})
        for player in team["players"]:
            pid = player["player_id"]
            if pid in player_teams:
                raise ValueError(f"Duplicate lineup player {pid}")
            player_teams[pid] = tid
            players.append({"player_id": pid, "name": player.get("player_name"),
                            "nickname": player.get("player_nickname")})
            lineups.append({"match_id": mid, "team_id": tid, "player_id": pid,
                            "attributes": without(player, {"player_id", "player_name",
                                                           "player_nickname", "positions"})})
            for ordinal, interval in enumerate(player.get("positions") or []):
                positions.append({"match_id": mid, "player_id": pid, "ordinal": ordinal,
                                  "position_id": interval.get("position_id"),
                                  "position": interval.get("position"),
                                  "from": interval.get("from"), "to": interval.get("to"),
                                  "from_period": interval.get("from_period"),
                                  "to_period": interval.get("to_period"),
                                  "attributes": without(interval, {"position_id", "position",
                                      "from", "to", "from_period", "to_period"})})

    events, passes, shots, links, substitutions = [], [], [], [], []
    event_ids = {e["event_id"] for e in snapshot["events"]}
    warnings = []
    for event in snapshot["events"]:
        eid, tid, pid = event["event_id"], event["team_id"], event["player_id"]
        if tid is not None and tid not in team_ids:
            raise ValueError(f"Event {eid}: unknown team {tid}")
        if pid is not None and (pid not in player_teams or player_teams[pid] != tid):
            raise ValueError(f"Event {eid}: player {pid} not on acting team")
        possession_team = event["possession_team_id"]
        if possession_team is not None and possession_team not in team_ids:
            raise ValueError(f"Event {eid}: unknown possession team")
        raw = event["source_attributes"]
        events.append({key: event[key] for key in (
            "match_id", "event_id", "event_index", "period", "timestamp", "elapsed_ms",
            "team_id", "player_id", "event_type_id", "event_type_name",
            "possession_id", "possession_team_id", "location"
        )} | {"attributes": without(raw, {"id", "index", "period", "timestamp", "team",
               "player", "type", "possession", "possession_team", "location", "pass",
               "shot", "related_events", "substitution"})})

        def link(target: str, kind: str) -> None:
            links.append({"match_id": mid, "event_id": eid, "target_event_id": target,
                          "kind": kind})
            if target not in event_ids:
                warnings.append(f"{eid}: unresolved {kind} event {target}")

        for target in event.get("related_events") or []:
            link(target, "related")
        p = event.get("pass")
        if p is not None:
            recipient = reference_id(p.get("recipient"))
            if recipient is not None and (recipient not in player_teams or player_teams[recipient] != tid):
                raise ValueError(f"Event {eid}: recipient {recipient} not on passing team")
            passes.append({"match_id": mid, "event_id": eid, "recipient_id": recipient,
                           "outcome": p.get("outcome"), "end_location": p.get("end_location"),
                           "length": p.get("length"), "angle": p.get("angle"),
                           "attributes": without(p, {"recipient", "outcome", "end_location",
                                                     "length", "angle", "assisted_shot_id"})})
            if p.get("assisted_shot_id") is not None:
                link(p["assisted_shot_id"], "assisted_shot")
        shot = event.get("shot")
        if shot is not None:
            shots.append({"match_id": mid, "event_id": eid, "xg": shot.get("statsbomb_xg"),
                          "outcome": shot.get("outcome"), "end_location": shot.get("end_location"),
                          "attributes": without(shot, {"statsbomb_xg", "outcome",
                                                       "end_location", "key_pass_id"})})
            if shot.get("key_pass_id") is not None:
                link(shot["key_pass_id"], "key_pass")
        sub = raw.get("substitution")
        if sub is not None:
            replacement = reference_id(sub.get("replacement"))
            if replacement is not None and (replacement not in player_teams or player_teams[replacement] != tid):
                raise ValueError(f"Event {eid}: replacement {replacement} not on acting team")
            substitutions.append({"match_id": mid, "event_id": eid, "outgoing_player_id": pid,
                                  "replacement_player_id": replacement, "outcome": sub.get("outcome"),
                                  "attributes": without(sub, {"replacement", "outcome"})})
    return {
        **({"coverage": snapshot["coverage"]} if "coverage" in snapshot else {}),
        "canonical_version": CANONICAL_VERSION,
        "normalization_version": snapshot["normalization_version"],
        "input_fingerprint": snapshot["fingerprint"],
        "provenance": snapshot["provenance"],
        "competition": {"competition_id": cid, "name": competition.get("competition_name"),
                        "country": competition.get("country_name")},
        "season": {"competition_id": cid, "season_id": sid, "name": competition.get("season_name")},
        "match": {"match_id": mid, "competition_id": cid, "season_id": sid,
                  "home_team_id": match["home_team"]["home_team_id"],
                  "away_team_id": match["away_team"]["away_team_id"],
                  "date": match.get("match_date"), "home_score": match.get("home_score"),
                  "away_score": match.get("away_score")},
        "teams": teams, "players": players, "lineups": lineups, "position_intervals": positions,
        "events": events, "passes": passes, "shots": shots, "event_links": links,
        "substitutions": substitutions, "warnings": warnings,
    }


def export_match(root: Path, mid: int, manifest=None) -> dict:
    result = ingest_match(root, mid) if manifest is None else ingest_match(root, mid, manifest)
    if result["errors"]:
        raise ValueError(f"Day 4 ingestion failed: {result['errors'][:3]}")
    cid, sid = match_scope(mid, manifest)
    matches, _ = read_source(root, f"matches/{cid}/{sid}.json")
    competitions, _ = read_source(root, "competitions.json")
    match = next(m for m in matches if m["match_id"] == mid)
    competition = next(c for c in competitions if c["competition_id"] == cid and c["season_id"] == sid)
    directory = root / "processed" / str(mid)
    snapshot = json.loads((directory / "snapshot.json").read_text(encoding="utf-8"))
    canonical = project(snapshot, match, competition)
    path = directory / f"canonical-v{CANONICAL_VERSION}.json"
    if path.exists():
        previous = json.loads(path.read_text(encoding="utf-8"))
        if previous.get("input_fingerprint") != canonical["input_fingerprint"]:
            raise ValueError(f"Existing canonical output differs: {path}")
        status = "skipped"
    else:
        atomic_write(path, canonical)
        status = "created"
    return {"match_id": mid, "status": status, "events": len(canonical["events"]),
            "passes": len(canonical["passes"]), "shots": len(canonical["shots"]),
            "warnings": len(canonical["warnings"])}


def main() -> int:
    parser = argparse.ArgumentParser(description="Export canonical TACTIQ records")
    parser.add_argument("--storage", type=Path)
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--match", type=int, choices=sorted(MATCHES), action="append")
    selection.add_argument("--manifest", type=Path)
    args = parser.parse_args()
    failed = False
    try:
        from .manifest import external_storage, load_manifest, preflight
        manifest = load_manifest(args.manifest) if args.manifest else None
        args.storage = external_storage(args.storage) if manifest else (args.storage or Path("data"))
        if manifest:
            print(json.dumps({"preflight": preflight(args.storage, manifest)}), flush=True)
    except (ValueError, OSError, SourceError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    for mid in dict.fromkeys(manifest.match_ids if manifest else (args.match or MATCHES)):
        try:
            print(json.dumps(export_match(args.storage, mid, manifest)))
        except (SourceError, ValueError, OSError, KeyError, StopIteration) as exc:
            failed = True
            print(f"Match {mid}: {exc}", file=sys.stderr)
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
