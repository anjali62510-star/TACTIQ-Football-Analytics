"""Detailed passing analytics and reusable pass-map records."""
from collections import Counter, defaultdict

from .pass_rules import (classify_pass, is_key_pass, key_pass_ids, normalize_location,
                         progressive_pass)
from .team import PLAY_PERIODS, index_records, label

METRIC_VERSION = "passing-1"
DIRECTION = "left_to_right"
FIELDS = ("attempts", "completed", "incomplete", "unknown", "completion_pct", "key_passes",
          "crosses", "through_balls", "progressive_passes", "progressive_identified", "progressive_evaluable",
          "progressive_unknown")


def build_pass_map(snapshot: dict, *, events_complete: bool, team_id: int | None = None,
                   period: int | None = None) -> dict:
    """Project pass events without inferring recipients or missing coordinates."""
    match = snapshot["match"]
    mid, home, away = match["match_id"], match["home_team_id"], match["away_team_id"]
    if home == away or {t["team_id"] for t in snapshot["teams"]} != {home, away}:
        raise ValueError("Invalid match teams")
    if team_id is not None and team_id not in (home, away):
        raise ValueError("Requested team is outside the match")
    if period is not None and period not in PLAY_PERIODS:
        raise ValueError("Period must be 1–4")
    events = index_records(snapshot["events"], "event_id", mid)
    passes = index_records(snapshot["passes"], "event_id", mid)
    roster = {}
    for row in snapshot["lineups"]:
        pid, tid = row["player_id"], row["team_id"]
        if row.get("match_id") != mid or pid is None or pid in roster or tid not in (home, away):
            raise ValueError("Invalid or duplicate lineup player")
        roster[pid] = tid
    if any(eid not in events or events[eid].get("event_type_name") != "Pass" for eid in passes):
        raise ValueError("Invalid pass event reference")
    complete = events_complete and bool(events) and all(e.get("period") is not None for e in events.values())
    warnings = []
    for e in events.values():
        if e.get("team_id") is not None and e["team_id"] not in (home, away):
            raise ValueError("Event team is outside the match")
        if e.get("event_type_name") == "Pass" and e.get("period") in PLAY_PERIODS:
            if e["event_id"] not in passes or e.get("team_id") is None:
                complete = False
    if not complete:
        warnings.append("Pass coverage or team references incomplete; pass data unavailable.")
    linked = key_pass_ids(snapshot["event_links"])
    records = []
    for eid, p in passes.items():
        e = events[eid]
        if e.get("period") not in PLAY_PERIODS:
            continue
        tid, pid, recipient = e.get("team_id"), e.get("player_id"), p.get("recipient_id")
        if pid is not None and (tid is None or roster.get(pid) != tid):
            raise ValueError("Passer does not belong to acting team")
        if recipient is not None and (tid is None or roster.get(recipient) != tid):
            raise ValueError("Recipient does not belong to passing team")
        if not complete or (team_id is not None and tid != team_id) or (period and e["period"] != period):
            continue
        attrs = p.get("attributes") or {}
        outcome = classify_pass(p)
        start, end = e.get("location"), p.get("end_location")
        a, b = normalize_location(start, DIRECTION), normalize_location(end, DIRECTION)
        if a is None or b is None:
            warnings.append("Some passes lack valid coordinates.")
        if pid is None:
            warnings.append("Some passes lack passer attribution.")
        if recipient is not None and recipient == pid:
            warnings.append("Self-referential passes are excluded from network edges.")
        records.append({"match_id": mid, "event_id": eid, "team_id": tid, "player_id": pid,
                        "recipient_id": recipient, "side": "home" if tid == home else "away",
                        "period": e["period"], "timestamp": e.get("timestamp"),
                        "outcome": outcome, "source_outcome": p.get("outcome"),
                        "pass_type": label(attrs.get("type")), "technique": label(attrs.get("technique")),
                        "key_pass": is_key_pass(eid, p, linked), "cross": attrs.get("cross") is True,
                        "through_ball": (attrs.get("through_ball") is True or
                                         label(attrs.get("technique")) == "Through Ball"),
                        "source_start_location": start, "source_end_location": end,
                        "start_location": a, "end_location": b, "direction": DIRECTION,
                        "progressive": progressive_pass(start, end, outcome, DIRECTION)})
    records.sort(key=lambda r: (r["period"], events[r["event_id"]].get("event_index") or 0, r["event_id"]))
    return {"match_id": mid, "coverage_complete": complete, "coordinate_system": "statsbomb-120x80-attacking",
            "records": records, "warnings": list(dict.fromkeys(warnings))}


def summarize(records, complete=True):
    if not complete:
        return dict.fromkeys(FIELDS)
    counts = Counter(r["outcome"] for r in records)
    classified = counts["complete"] + counts["incomplete"]
    evaluable = sum(r["progressive"] is not None for r in records)
    return {"attempts": len(records), "completed": counts["complete"], "incomplete": counts["incomplete"],
            "unknown": counts["unknown"], "completion_pct": 100 * counts["complete"] / classified if classified else None,
            "key_passes": sum(r["key_pass"] for r in records), "crosses": sum(r["cross"] for r in records),
            "through_balls": sum(r["through_ball"] for r in records),
            "progressive_passes": (sum(r["progressive"] is True for r in records)
                                   if evaluable == len(records) else None),
            "progressive_identified": sum(r["progressive"] is True for r in records),
            "progressive_evaluable": evaluable, "progressive_unknown": len(records) - evaluable}


def calculate_passing_analytics(snapshot: dict, *, events_complete: bool, team_id: int | None = None,
                                period: int | None = None) -> dict:
    data = build_pass_map(snapshot, events_complete=events_complete, team_id=team_id, period=period)
    complete, rows = data["coverage_complete"], data["records"]
    teams, players, periods = defaultdict(list), defaultdict(list), defaultdict(list)
    for r in rows:
        teams[r["team_id"]].append(r)
        players[(r["team_id"], r["player_id"])].append(r)
        periods[r["period"]].append(r)
    names = {p["player_id"]: p.get("name") for p in snapshot["players"]}
    available_periods = sorted({e["period"] for e in snapshot["events"] if e.get("period") in PLAY_PERIODS
                                and (period is None or e["period"] == period)})
    return {"match_id": data["match_id"], "metric_version": METRIC_VERSION,
            "coverage_complete": complete, "warnings": data["warnings"], "match": summarize(rows, complete),
            "teams": [{"team_id": t["team_id"], "team_name": t.get("name"),
                       "metrics": summarize(teams[t["team_id"]], complete)} for t in snapshot["teams"]
                      if team_id is None or t["team_id"] == team_id],
            "players": [{"team_id": tid, "player_id": pid, "player_name": names.get(pid),
                         "metrics": summarize(group, complete)} for (tid, pid), group in players.items()],
            "periods": [{"period": p, "metrics": summarize(periods[p], complete)} for p in available_periods]}
