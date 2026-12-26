"""Team match metrics from canonical v2 records."""
from __future__ import annotations

import math
from collections import Counter
from typing import Any

from .pass_rules import INCOMPLETE_PASSES, classify_pass
from .shot_rules import BLOCKED, OFF_TARGET, ON_TARGET, classify_shot, label

METRIC_VERSION = "team-match-1"
PLAY_PERIODS = {1, 2, 3, 4}


def event_coverage(events, declared_complete: bool) -> bool:
    """Reject invalid periods and mark missing required event fields incomplete."""
    rows = list(events)
    for event in rows:
        period = event.get("period")
        if period is not None and (type(period) is not int or period not in {1, 2, 3, 4, 5}):
            raise ValueError(f"Unexpected event period: {period!r}")
    return bool(declared_complete and rows and all(
        e.get("period") is not None and e.get("event_type_name") is not None for e in rows))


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
    complete = event_coverage(events.values(), events_complete)
    if not complete:
        warnings.append("Event coverage is incomplete; event-derived metrics are unavailable.")
    for event in events.values():
        if event.get("team_id") is not None and event["team_id"] not in names:
            raise ValueError("Event team is outside the match")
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
        elif kind == "Shot" and eid in shots and shot_complete:
            classification = classify_shot(shots[eid])
            if classification is not None and classification.category == "goal":
                goals[tid] += 1
    own_team_missing = any(e.get("event_type_name") in ("Own Goal For", "Own Goal Against")
                           and e.get("team_id") is None for e in play.values())
    if own_team_missing:
        warnings.append("Own-goal team reference missing.")
    if own_for != own_against:
        warnings.append("Own-goal For/Against records do not reconcile; only For records count.")
    event_goals = {tid: goals[tid] + own_for[tid] for tid in (home, away)}
    scores = (match.get("home_score"), match.get("away_score"))
    recorded = all(type(v) is int and v >= 0 for v in scores)
    if recorded:
        score = {home: scores[0], away: scores[1]}
        if shot_complete and score != event_goals:
            warnings.append("Event goals differ from recorded match score.")
    elif (shot_complete and not own_team_missing and own_for == own_against
          and all(c is None or c.category != "unclassified"
                  for eid, e in play.items() if e.get("event_type_name") == "Shot"
                  for c in [classify_shot(shots[eid])])):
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
                classification = classify_shot(shot)
                if classification is None:
                    continue
                category = ("on" if classification.category in ("goal", "saved") else
                            "off" if classification.category == "off_target" else
                            "blocked" if classification.category == "blocked" else "unknown")
                categories[category] += 1
                xg = classification.xg
                if xg is None:
                    missing_xg += 1
                else:
                    xgs.append(xg)
                if classification.penalty is not True:
                    if xg is None or classification.penalty is None:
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
                counts[classify_pass(record)] += 1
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
