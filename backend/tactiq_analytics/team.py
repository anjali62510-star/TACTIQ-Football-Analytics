"""Team match metrics from canonical v2 records."""
from __future__ import annotations

import math
from collections import Counter
from typing import Any

METRIC_VERSION = "team-match-1"
PLAY_PERIODS = {1, 2, 3, 4}
ON_TARGET = {"Goal", "Saved", "Saved to Post"}
OFF_TARGET = {"Off T", "Post", "Wayward", "Saved Off Target"}
BLOCKED = {"Blocked"}
INCOMPLETE_PASSES = {"Incomplete", "Out", "Pass Offside", "Injury Clearance"}


def label(value: Any) -> str | None:
    return value.get("name") if isinstance(value, dict) else None


def index_records(records: list[dict], key: str, match_id: int) -> dict:
    indexed = {}
    for row in records:
        if row.get("match_id") != match_id or row.get(key) is None or row[key] in indexed:
            raise ValueError(f"Invalid or duplicate {key} in match {match_id}")
        indexed[row[key]] = row
    return indexed


def calculate_team_metrics(snapshot: dict, *, events_complete: bool) -> dict:
    """Calculate both teams. Caller declares whether source event coverage is complete."""
    match = snapshot["match"]
    mid = match["match_id"]
    home, away = match["home_team_id"], match["away_team_id"]
    if home == away:
        raise ValueError("Match requires two distinct teams")
    names = {t["team_id"]: t.get("name") for t in snapshot["teams"]}
    if set(names) != {home, away}:
        raise ValueError("Team IDs do not match the match")
    events = index_records(snapshot["events"], "event_id", mid)
    passes = index_records(snapshot["passes"], "event_id", mid)
    shots = index_records(snapshot["shots"], "event_id", mid)
    warnings = []
    complete = events_complete and bool(events)
    if not complete:
        warnings.append("Event coverage is incomplete; event-derived metrics are unavailable.")
    for event in events.values():
        if event.get("team_id") is not None and event["team_id"] not in names:
            raise ValueError("Event team is outside the match")
        if event.get("period") is None:
            complete = False
            warnings.append("Event period missing; event-derived metrics are unavailable.")
            break
    for records, kind in ((passes, "Pass"), (shots, "Shot")):
        if any(eid not in events or events[eid].get("event_type_name") != kind
               for eid in records):
            raise ValueError(f"Invalid {kind} event reference")
    play = {eid: e for eid, e in events.items() if e.get("period") in PLAY_PERIODS}
    pass_complete = complete and all(eid in passes for eid, e in play.items()
                                     if e.get("event_type_name") == "Pass")
    shot_complete = complete and all(eid in shots for eid, e in play.items()
                                     if e.get("event_type_name") == "Shot")
    for kind, records in (("Pass", passes), ("Shot", shots)):
        if any(e.get("event_type_name") == kind and e.get("team_id") is None for e in play.values()):
            if kind == "Pass":
                pass_complete = False
            else:
                shot_complete = False
    if complete and not pass_complete:
        warnings.append("Pass coverage or team references incomplete.")
    if complete and not shot_complete:
        warnings.append("Shot coverage or team references incomplete.")

    goals = Counter()
    own_for, own_against = Counter(), Counter()
    for eid, e in play.items():
        tid = e.get("team_id")
        kind = e.get("event_type_name")
        if tid not in names:
            continue
        if kind == "Own Goal For":
            own_for[tid] += 1
        elif kind == "Own Goal Against":
            own_against[away if tid == home else home] += 1
        elif kind == "Shot" and eid in shots and label(shots[eid].get("outcome")) == "Goal":
            goals[tid] += 1
    if own_for != own_against:
        warnings.append("Own-goal For/Against records do not reconcile; only For records count.")
    event_goals = {tid: goals[tid] + own_for[tid] for tid in (home, away)}
    scores = (match.get("home_score"), match.get("away_score"))
    recorded = all(type(v) is int and v >= 0 for v in scores)
    if recorded:
        score = {home: scores[0], away: scores[1]}
        if shot_complete and score != event_goals:
            warnings.append("Event goals differ from recorded match score.")
    elif (shot_complete and own_for == own_against
          and all(label(shots[eid].get("outcome")) in ON_TARGET | OFF_TARGET | BLOCKED
                  for eid, e in play.items() if e.get("event_type_name") == "Shot")):
        score = event_goals
        warnings.append("Match score unavailable; goals derived from events.")
    else:
        score = None
        warnings.append("Match score unavailable.")

    results = []
    for tid, opponent in ((home, away), (away, home)):
        scored = score[tid] if score is not None else None
        conceded = score[opponent] if score is not None else None
        difference = scored - conceded if scored is not None else None
        outcome = None if difference is None else ("win" if difference > 0 else "loss" if difference < 0 else "draw")
        result = {"team_id": tid, "team_name": names[tid], "goals_scored": scored,
                  "goals_conceded": conceded, "goal_difference": difference, "outcome": outcome,
                  "shots": None, "shots_on_target": None, "shots_off_target": None,
                  "blocked_shots": None, "unclassified_shots": None, "xg": None,
                  "non_penalty_xg": None, "shot_accuracy_pct": None, "shots_with_xg": None,
                  "passes_attempted": None, "completed_passes": None, "incomplete_passes": None,
                  "unclassified_passes": None, "classified_passes": None,
                  "pass_completion_pct": None}
        if shot_complete:
            categories = Counter()
            xgs, non_penalty = [], []
            missing_xg = missing_npxg = 0
            for eid, shot in shots.items():
                if eid not in play or play[eid].get("team_id") != tid:
                    continue
                outcome_name = label(shot.get("outcome"))
                shot_type = label(shot.get("attributes", {}).get("type"))
                if outcome_name == "Own Goal" or shot_type == "Own Goal":
                    continue
                category = ("on" if outcome_name in ON_TARGET else "off" if outcome_name in OFF_TARGET
                            else "blocked" if outcome_name in BLOCKED else "unknown")
                categories[category] += 1
                xg = shot.get("xg")
                if xg is not None and (type(xg) not in (float, int) or not math.isfinite(xg) or not 0 <= xg <= 1):
                    raise ValueError("Invalid shot xG")
                if xg is None:
                    missing_xg += 1
                else:
                    xgs.append(xg)
                if shot_type != "Penalty":
                    if xg is None or shot_type is None:
                        missing_npxg += 1
                    else:
                        non_penalty.append(xg)
            total = sum(categories.values())
            result.update(shots=total, shots_on_target=categories["on"], shots_off_target=categories["off"],
                          blocked_shots=categories["blocked"], unclassified_shots=categories["unknown"],
                          xg=None if missing_xg else math.fsum(xgs),
                          non_penalty_xg=None if missing_npxg else math.fsum(non_penalty),
                          shots_with_xg=len(xgs),
                          shot_accuracy_pct=(100 * categories["on"] / total
                                             if total and not categories["unknown"] else None))
        if pass_complete:
            counts = Counter()
            for eid, record in passes.items():
                if eid not in play or play[eid].get("team_id") != tid:
                    continue
                value = record.get("outcome")
                name = label(value)
                if value is None:
                    counts["complete"] += 1
                elif name in INCOMPLETE_PASSES:
                    counts["incomplete"] += 1
                else:
                    counts["unknown"] += 1
            classified = counts["complete"] + counts["incomplete"]
            result.update(passes_attempted=classified + counts["unknown"],
                          completed_passes=counts["complete"], incomplete_passes=counts["incomplete"],
                          unclassified_passes=counts["unknown"], classified_passes=classified,
                          pass_completion_pct=100 * counts["complete"] / classified if classified else None)
        check_metrics(result)
        results.append(result)
    return {"match_id": mid, "metric_version": METRIC_VERSION, "teams": results,
            "warnings": list(dict.fromkeys(warnings))}


def check_metrics(result: dict) -> None:
    """Enforce arithmetic invariants without filling missing values."""
    for key, value in result.items():
        if key not in ("goal_difference",) and isinstance(value, (int, float)) and value < 0:
            raise ValueError(f"Negative metric: {key}")
    if result["shots"] is not None:
        if result["shots"] != sum(result[k] for k in (
            "shots_on_target", "shots_off_target", "blocked_shots", "unclassified_shots"
        )):
            raise ValueError("Shot categories do not reconcile")
    if result["passes_attempted"] is not None:
        if (result["completed_passes"] + result["incomplete_passes"] != result["classified_passes"]
                or result["classified_passes"] + result["unclassified_passes"] != result["passes_attempted"]):
            raise ValueError("Pass categories do not reconcile")
