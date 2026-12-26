"""Deterministic player-match metrics from canonical v2 exports."""
from __future__ import annotations

import math
from collections import Counter, defaultdict

from .team import (BLOCKED, INCOMPLETE_PASSES, OFF_TARGET, ON_TARGET,
                   PLAY_PERIODS, calculate_team_metrics, index_records, label)

METRIC_VERSION = "player-match-1"
COUNTS = ("goals", "assists", "shots", "shots_on_target", "shots_off_target",
          "blocked_shots", "unclassified_shots", "passes_attempted",
          "completed_passes", "incomplete_passes", "unclassified_passes",
          "key_passes", "tackles", "interceptions", "recoveries", "clearances",
          "blocks", "fouls_committed", "yellow_cards", "red_cards")
DEFENSIVE = {"Interception": "interceptions", "Ball Recovery": "recoveries",
             "Clearance": "clearances", "Block": "blocks"}


def _clock(events):
    """Map period-local timestamps to elapsed playing-clock milliseconds."""
    bounds = defaultdict(lambda: {"Half Start": set(), "Half End": set()})
    periods = {e.get("period") for e in events if e.get("period") in PLAY_PERIODS}
    for e in events:
        kind, period, ms = e.get("event_type_name"), e.get("period"), e.get("elapsed_ms")
        if period in PLAY_PERIODS and kind in ("Half Start", "Half End"):
            if type(ms) is not int or ms < 0:
                return None
            bounds[period][kind].add(ms)
    if not periods or periods != set(range(1, max(periods) + 1)) or len(periods) not in (2, 4):
        return None
    clock, offset = {}, 0
    for period in sorted(periods):
        b = bounds[period]
        if len(b["Half Start"]) != 1 or len(b["Half End"]) != 1:
            return None
        start, end = next(iter(b["Half Start"])), next(iter(b["Half End"]))
        if end < start:
            return None
        clock[period] = (start, end, offset)
        offset += end - start
    return clock, offset


def _time(event, clock):
    if not clock or event is None:
        return None
    period, ms = event.get("period"), event.get("elapsed_ms")
    if period not in clock[0] or type(ms) is not int:
        return None
    start, end, offset = clock[0][period]
    return offset + ms - start if start <= ms <= end else None


def _card(event):
    attrs = event.get("attributes") or {}
    key = {"Foul Committed": "foul_committed", "Bad Behaviour": "bad_behaviour"}.get(
        event.get("event_type_name"))
    return label((attrs.get(key) or {}).get("card")) if key else None


def _empty():
    return Counter({key: 0 for key in COUNTS})


def _finish(counts, xgs, npxgs, missing_xg, missing_npxg, complete, pass_complete, shot_complete):
    result = dict(counts)
    if not complete:
        result = dict.fromkeys(COUNTS)
    if not pass_complete:
        result.update(dict.fromkeys(("passes_attempted", "completed_passes", "incomplete_passes",
                                     "unclassified_passes", "key_passes")))
    if not shot_complete:
        result.update(dict.fromkeys(("goals", "shots", "shots_on_target", "shots_off_target",
                                     "blocked_shots", "unclassified_shots")))
    result["xg"] = None if not shot_complete or missing_xg else math.fsum(xgs)
    result["non_penalty_xg"] = None if not shot_complete or missing_npxg else math.fsum(npxgs)
    result["shot_accuracy_pct"] = (100 * counts["shots_on_target"] / counts["shots"]
                                   if shot_complete and counts["shots"]
                                   and not counts["unclassified_shots"] else None)
    classified = counts["completed_passes"] + counts["incomplete_passes"]
    result["pass_completion_pct"] = (100 * counts["completed_passes"] / classified
                                     if pass_complete and classified else None)
    return result


def calculate_player_metrics(snapshot: dict, *, events_complete: bool) -> dict:
    """Calculate roster-player metrics and explicit unattributed buckets."""
    team_result = calculate_team_metrics(snapshot, events_complete=events_complete)
    mid = snapshot["match"]["match_id"]
    teams = {t["team_id"] for t in snapshot["teams"]}
    events = index_records(snapshot["events"], "event_id", mid)
    passes = index_records(snapshot["passes"], "event_id", mid)
    shots = index_records(snapshot["shots"], "event_id", mid)
    subs = index_records(snapshot["substitutions"], "event_id", mid)
    play = {eid: e for eid, e in events.items() if e.get("period") in PLAY_PERIODS}
    complete = events_complete and bool(events) and all(e.get("period") is not None for e in events.values())
    pass_complete = complete and all(t["passes_attempted"] is not None for t in team_result["teams"])
    shot_complete = complete and all(t["shots"] is not None for t in team_result["teams"])
    roster = {}
    for row in snapshot["lineups"]:
        tid, pid = row["team_id"], row["player_id"]
        if row.get("match_id") != mid or tid not in teams or pid is None or pid in roster:
            raise ValueError("Invalid or duplicate lineup player")
        roster[pid] = tid
    names = {p["player_id"]: p.get("name") for p in snapshot["players"]}
    for e in play.values():
        pid, tid = e.get("player_id"), e.get("team_id")
        if pid is not None and (pid not in roster or roster[pid] != tid):
            raise ValueError("Event player does not belong to acting team")
    for eid, sub in subs.items():
        if eid not in events or events[eid].get("event_type_name") != "Substitution":
            raise ValueError("Invalid substitution reference")
        tid = events[eid].get("team_id")
        if sub.get("outgoing_player_id") != events[eid].get("player_id"):
            raise ValueError("Substitution outgoing player mismatch")
        for pid in (sub.get("outgoing_player_id"), sub.get("replacement_player_id")):
            if pid is not None and (pid not in roster or roster[pid] != tid):
                raise ValueError("Substitution player does not belong to team")
    starts, on, off, dismissals = {}, defaultdict(list), defaultdict(list), defaultdict(list)
    clock = _clock(play.values()) if complete else None
    for e in play.values():
        if e.get("event_type_name") == "Starting XI":
            tid = e.get("team_id")
            lineup = ((e.get("attributes") or {}).get("tactics") or {}).get("lineup")
            if tid in starts:
                raise ValueError("Duplicate starting lineup")
            if lineup is not None:
                ids = [p.get("player", {}).get("id") for p in lineup]
                if len(ids) != len(set(ids)) or any(roster.get(pid) != tid for pid in ids):
                    raise ValueError("Invalid starting lineup")
                starts[tid] = set(ids)
        if _card(e) in ("Red Card", "Second Yellow"):
            dismissals[e.get("player_id")].append(_time(e, clock))
    for eid, sub in subs.items():
        if eid not in play:
            continue
        t = _time(play[eid], clock)
        on[sub.get("replacement_player_id")].append(t)
        off[sub.get("outgoing_player_id")].append(t)
    sub_complete = complete and all(
        eid in subs and subs[eid].get("outgoing_player_id") is not None
        and subs[eid].get("replacement_player_id") is not None
        for eid, e in play.items() if e.get("event_type_name") == "Substitution")
    intervals = {p["player_id"] for p in snapshot["position_intervals"]}
    buckets = defaultdict(list)
    for eid, e in play.items():
        buckets[(e.get("team_id"), e.get("player_id"))].append((eid, e))
    key_passes = set()
    for link in snapshot["event_links"]:
        if link.get("kind") == "key_pass":
            key_passes.add(link.get("target_event_id"))
        elif link.get("kind") == "assisted_shot":
            key_passes.add(link.get("event_id"))

    def metrics(rows):
        c = _empty()
        xgs, npxgs = [], []
        missing_xg = missing_npxg = False
        for eid, e in rows:
            kind = e.get("event_type_name")
            attrs = e.get("attributes") or {}
            if kind == "Shot" and eid in shots:
                s = shots[eid]
                outcome = label(s.get("outcome"))
                typ = label((s.get("attributes") or {}).get("type"))
                if outcome == "Own Goal" or typ == "Own Goal":
                    continue
                c["shots"] += 1
                c["goals"] += outcome == "Goal"
                category = ("shots_on_target" if outcome in ON_TARGET else
                            "shots_off_target" if outcome in OFF_TARGET else
                            "blocked_shots" if outcome in BLOCKED else "unclassified_shots")
                c[category] += 1
                xg = s.get("xg")
                if xg is None:
                    missing_xg = True
                else:
                    xgs.append(xg)
                if typ != "Penalty":
                    if typ is None or xg is None:
                        missing_npxg = True
                    else:
                        npxgs.append(xg)
            elif kind == "Pass" and eid in passes:
                p = passes[eid]
                pa = p.get("attributes") or {}
                outcome = p.get("outcome")
                c["passes_attempted"] += 1
                category = ("completed_passes" if outcome is None else "incomplete_passes"
                            if label(outcome) in INCOMPLETE_PASSES else "unclassified_passes")
                c[category] += 1
                c["assists"] += pa.get("goal_assist") is True
                c["key_passes"] += (pa.get("shot_assist") is True or eid in key_passes)
            elif kind == "Duel" and label((attrs.get("duel") or {}).get("type")) == "Tackle":
                c["tackles"] += 1
            elif kind in DEFENSIVE:
                c[DEFENSIVE[kind]] += 1
            elif kind == "Foul Committed":
                c["fouls_committed"] += 1
            card = _card(e)
            c["yellow_cards"] += card == "Yellow Card"
            c["red_cards"] += card in ("Red Card", "Second Yellow")
        result = _finish(c, xgs, npxgs, missing_xg, missing_npxg,
                         complete, pass_complete, shot_complete)
        if not pass_complete:
            result["assists"] = None
        return result

    players = []
    for pid, tid in sorted(roster.items(), key=lambda item: (item[1], item[0])):
        started = pid in starts[tid] if tid in starts else None
        on_times, off_times = on[pid], off[pid]
        reliable = sub_complete and started is not None
        sub_on = bool(on_times) if reliable else None
        sub_off = bool(off_times) if reliable else None
        duration = None
        if reliable and clock and len(on_times) <= 1 and len(off_times) <= 1:
            if started and not on_times:
                begin = 0
            elif not started and len(on_times) == 1:
                begin = on_times[0]
            else:
                begin = None
            end = off_times[0] if off_times else clock[1]
            red_times = dismissals[pid]
            if red_times:
                if any(t is None for t in red_times):
                    end = None
                elif end is not None:
                    end = min(end, *red_times)
            if begin is not None and end is not None and end >= begin:
                duration = (end - begin) / 1000
            elif (not started and not on_times and not off_times and pid not in intervals
                  and not any(e.get("event_type_name") not in ("Bad Behaviour", "Foul Committed")
                              for _, e in buckets[(tid, pid)])):
                duration = 0.0
        players.append({"team_id": tid, "player_id": pid, "player_name": names.get(pid),
                        "started": started, "substituted_on": sub_on, "substituted_off": sub_off,
                        "playing_seconds": duration, "metrics": metrics(buckets[(tid, pid)])})
    unattributed = [{"team_id": tid, "metrics": metrics(buckets[(tid, None)])}
                    for tid in sorted(teams)]
    warnings = list(team_result["warnings"])
    if any(tid is None for tid, _ in buckets):
        warnings.append("Events without a team cannot be assigned to a team or player.")
    if any(any(e.get("event_type_name") in ("Pass", "Shot", "Duel", "Interception",
                   "Ball Recovery", "Clearance", "Block", "Foul Committed", "Bad Behaviour")
               for _, e in buckets[(tid, None)]) for tid in teams):
        warnings.append("Some metric events lack player attribution; see unattributed metrics.")
    if clock is None:
        warnings.append("Complete period boundaries unavailable; playing time unavailable.")
    return {"match_id": mid, "metric_version": METRIC_VERSION, "players": players,
            "unattributed": unattributed, "warnings": list(dict.fromkeys(warnings))}
