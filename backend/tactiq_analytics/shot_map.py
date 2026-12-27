"""Reusable event-based shot-map records from canonical v2 snapshots."""
import math

from .shot_rules import classify_shot, label
from .team import PLAY_PERIODS, calculate_team_metrics, index_records

MAP_VERSION = "shot-map-1"


def _location(value):
    if not isinstance(value, (list, tuple)) or len(value) < 2:
        return None
    x, y = value[:2]
    if (any(type(v) not in (int, float) or not math.isfinite(v) for v in (x, y))
            or not 0 <= x <= 120 or not 0 <= y <= 80):
        return None
    return [x, y]


def build_shot_map(snapshot: dict, *, events_complete: bool, team_id: int | None = None) -> dict:
    """Return source-oriented shot records. Incomplete coverage yields no map."""
    team_result = calculate_team_metrics(snapshot, events_complete=events_complete)
    match = snapshot["match"]
    mid = match["match_id"]
    home, away = match["home_team_id"], match["away_team_id"]
    if team_id is not None and team_id not in (home, away):
        raise ValueError("Requested team is outside the match")
    events = index_records(snapshot["events"], "event_id", mid)
    shots = index_records(snapshot["shots"], "event_id", mid)
    roster = {}
    for row in snapshot["lineups"]:
        pid, tid = row["player_id"], row["team_id"]
        if row.get("match_id") != mid or pid is None or pid in roster or tid not in (home, away):
            raise ValueError("Invalid or duplicate lineup player")
        roster[pid] = tid
    complete = all(t["shots"] is not None for t in team_result["teams"])
    warnings = list(team_result["warnings"])
    team_names = {t["team_id"]: t.get("name") for t in snapshot["teams"]}
    player_names = {p["player_id"]: p.get("name") for p in snapshot["players"]}
    records = []
    if complete:
        for eid, shot in shots.items():
            event = events[eid]
            if event.get("period") not in PLAY_PERIODS:
                continue
            tid, pid = event.get("team_id"), event.get("player_id")
            if pid is not None and roster.get(pid) != tid:
                raise ValueError("Shot player does not belong to acting team")
            classification = classify_shot(shot)
            if classification is None or (team_id is not None and tid != team_id):
                continue
            source_location = event.get("location")
            location = _location(source_location)
            if location is None:
                warnings.append("Some shots have missing or invalid locations.")
            if pid is None:
                warnings.append("Some shots lack player attribution.")
            records.append({"match_id": mid, "event_id": eid, "team_id": tid, "player_id": pid,
                            "side": "home" if tid == home else "away", "period": event["period"],
                            "timestamp": event.get("timestamp"), "outcome": shot.get("outcome"),
                            "category": classification.category, "penalty": classification.penalty,
                            "team_name": team_names.get(tid), "player_name": player_names.get(pid),
                            "body_part": label((shot.get("attributes") or {}).get("body_part")),
                            "shot_type": label((shot.get("attributes") or {}).get("type")),
                            "xg": classification.xg, "source_location": source_location,
                            "location": location, "source_end_location": shot.get("end_location")})
    return {"match_id": mid, "map_version": MAP_VERSION, "coverage_complete": complete,
            "coordinate_system": "statsbomb-120x80-attacking", "records": records,
            "warnings": list(dict.fromkeys(warnings))}
