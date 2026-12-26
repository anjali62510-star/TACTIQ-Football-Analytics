"""Cross-module verification of canonical match analytics."""
import math

from .pass_rules import classify_pass
from .passing import build_pass_map, calculate_passing_analytics
from .passing_network import build_passing_network
from .player import DEFENSIVE, _card, _clock, calculate_player_metrics
from .shot_map import build_shot_map
from .shots import calculate_shot_analytics
from .team import PLAY_PERIODS, calculate_team_metrics, event_coverage, label


def _sum(rows, key):
    values = [r[key] for r in rows]
    return None if any(v is None for v in values) else math.fsum(values)


def verify_match(snapshot: dict, *, events_complete: bool) -> dict:
    """Compare published metric outputs and source references without modifying input."""
    team = calculate_team_metrics(snapshot, events_complete=events_complete)
    player = calculate_player_metrics(snapshot, events_complete=events_complete)
    shot = calculate_shot_analytics(snapshot, events_complete=events_complete)
    passing = calculate_passing_analytics(snapshot, events_complete=events_complete)
    network = build_passing_network(snapshot, events_complete=events_complete)
    smap = build_shot_map(snapshot, events_complete=events_complete)
    pmap = build_pass_map(snapshot, events_complete=events_complete)
    checks = {name: {"checked": 0, "unavailable": 0, "failures": []}
              for name in ("team", "player", "shot", "passing", "network")}

    def compare(group, actual, expected, context):
        check = checks[group]
        if actual is None or expected is None:
            check["unavailable"] += 1
            return
        check["checked"] += 1
        equal = (math.isclose(actual, expected, rel_tol=1e-9, abs_tol=1e-9)
                 if isinstance(actual, (int, float)) and isinstance(expected, (int, float))
                 else actual == expected)
        if not equal:
            check["failures"].append({"context": context, "actual": actual, "expected": expected})

    def total(group, rows, key, expected, context):
        compare(group, _sum(rows, key), expected, context)

    mid = snapshot["match"]["match_id"]
    events = {e["event_id"]: e for e in snapshot["events"]}
    source_passes = {p["event_id"]: p for p in snapshot["passes"]}
    source_shots = {s["event_id"]: s for s in snapshot["shots"]}
    if smap["coverage_complete"]:
        for row in smap["records"]:
            e = events.get(row["event_id"], {})
            compare("shot", e.get("event_type_name"), "Shot", row["event_id"] + " type")
            compare("shot", row["source_location"], e.get("location"), row["event_id"] + " location")
            compare("shot", row["xg"], source_shots[row["event_id"]].get("xg"), row["event_id"] + " xG")
    if pmap["coverage_complete"]:
        for row in pmap["records"]:
            e = events.get(row["event_id"], {})
            source = source_passes[row["event_id"]]
            compare("passing", e.get("event_type_name"), "Pass", row["event_id"] + " type")
            compare("passing", row["source_start_location"], e.get("location"), row["event_id"] + " start")
            compare("passing", row["source_end_location"], source.get("end_location"), row["event_id"] + " end")
            compare("passing", row["outcome"], classify_pass(source), row["event_id"] + " outcome")

    player_rows = {(r["team_id"], r["player_id"]): r for r in player["players"]}
    player_rows.update({(r["team_id"], None): r for r in player["unattributed"]})
    if shot["coverage_complete"]:
        for row in shot["players"]:
            key = (row["team_id"], row["player_id"])
            pm = player_rows.get(key, {}).get("metrics", {})
            for field in ("shots", "goals", "shots_on_target", "xg", "non_penalty_xg"):
                compare("player", pm.get(field), row["metrics"][field], f"{key} shooter {field}")
    if passing["coverage_complete"]:
        for row in passing["players"]:
            key = (row["team_id"], row["player_id"])
            pm = player_rows.get(key, {}).get("metrics", {})
            for field, old in (("attempts", "passes_attempted"), ("completed", "completed_passes"),
                               ("incomplete", "incomplete_passes"), ("unknown", "unclassified_passes"),
                               ("key_passes", "key_passes")):
                compare("player", pm.get(old), row["metrics"][field], f"{key} passer {field}")
    play = [e for e in snapshot["events"] if e.get("period") in PLAY_PERIODS]
    complete_events = event_coverage(snapshot["events"], events_complete)
    clock = _clock(play) if complete_events else None
    for row in player["players"]:
        seconds = row["playing_seconds"]
        compare("player", None if seconds is None or clock is None else 0 <= seconds <= clock[1] / 1000,
                True, f"{row['player_id']} playing time bounds")

    for t in team["teams"]:
        tid = t["team_id"]
        st = next(r for r in shot["teams"] if r["team_id"] == tid)["metrics"]
        pt = next(r for r in passing["teams"] if r["team_id"] == tid)["metrics"]
        pr = [r["metrics"] for r in player["players"] + player["unattributed"] if r["team_id"] == tid]
        sr = [r["metrics"] for r in shot["players"] if r["team_id"] == tid]
        own = sum(e.get("event_type_name") == "Own Goal For" and e.get("team_id") == tid
                  and e.get("period") in PLAY_PERIODS for e in snapshot["events"])
        if shot["coverage_complete"]:
            compare("team", st["goals"] + own, t["goals_scored"], f"{tid} score including own goals")
        else:
            compare("team", None, t["goals_scored"], f"{tid} score")
        compare("team", t["goal_difference"],
                None if t["goals_scored"] is None or t["goals_conceded"] is None
                else t["goals_scored"] - t["goals_conceded"], f"{tid} goal difference")
        for key in ("shots", "shots_on_target", "shots_off_target", "blocked_shots",
                    "unclassified_shots", "xg", "non_penalty_xg", "shot_accuracy_pct"):
            compare("shot", st[key], t[key], f"{tid} {key}")
        for key in ("shots", "goals", "shots_on_target", "shots_off_target", "blocked_shots",
                    "unclassified_shots", "xg", "non_penalty_xg"):
            total("player", pr, key, st[key], f"{tid} player {key}")
            total("shot", sr, key, st[key], f"{tid} shooter {key}")
        for key, old in (("attempts", "passes_attempted"), ("completed", "completed_passes"),
                         ("incomplete", "incomplete_passes"), ("unknown", "unclassified_passes"),
                         ("completion_pct", "pass_completion_pct")):
            compare("passing", pt[key], t[old], f"{tid} {key}")
        for key in ("passes_attempted", "completed_passes", "incomplete_passes", "unclassified_passes"):
            total("player", pr, key, t[key], f"{tid} player {key}")
        total("passing", pr, "key_passes", pt["key_passes"], f"{tid} key passes")
        if complete_events:
            defensive = {name: 0 for name in (*DEFENSIVE.values(), "tackles", "fouls_committed",
                                               "yellow_cards", "red_cards")}
            for e in play:
                if e.get("team_id") != tid:
                    continue
                kind = e.get("event_type_name")
                if kind in DEFENSIVE:
                    defensive[DEFENSIVE[kind]] += 1
                elif kind == "Duel" and label(((e.get("attributes") or {}).get("duel") or {}).get("type")) == "Tackle":
                    defensive["tackles"] += 1
                elif kind == "Foul Committed":
                    defensive["fouls_committed"] += 1
                card = _card(e)
                defensive["yellow_cards"] += card == "Yellow Card"
                defensive["red_cards"] += card in ("Red Card", "Second Yellow")
            missing_team = any(e.get("team_id") is None and e.get("event_type_name") in
                               (*DEFENSIVE, "Duel", "Foul Committed", "Bad Behaviour") for e in play)
            for key, count in defensive.items():
                total("player", pr, key, None if missing_team else count, f"{tid} source {key}")
        nt = next(r for r in network["teams"] if r["team_id"] == tid)
        edges = [r for r in network["edges"] if r["team_id"] == tid]
        nodes = [r for r in network["nodes"] if r["team_id"] == tid]
        edge_total = sum(e["completed_passes"] for e in edges) if network["coverage_complete"] else None
        compare("network", edge_total, nt["network_passes"], f"{tid} edge weights")
        compare("network", None if edge_total is None else edge_total + sum(nt["excluded"].values()),
                pt["completed"], f"{tid} eligible completed passes")
        total("network", nodes, "network_involvement",
              None if edge_total is None else 2 * edge_total, f"{tid} node involvement")
        compare("network", all(e["source_player_id"] != e["recipient_player_id"] for e in edges)
                if network["coverage_complete"] else None, True, f"{tid} no self edges")
    for key in ("shots", "goals", "xg", "non_penalty_xg"):
        if shot["coverage_complete"]:
            total("shot", [p["metrics"] for p in shot["periods"]], key, shot["match"]["metrics"][key],
                  f"period {key}")
        else:
            compare("shot", None, None, key)
    for key in ("attempts", "completed", "incomplete", "unknown", "key_passes", "crosses", "through_balls"):
        if passing["coverage_complete"]:
            total("passing", [p["metrics"] for p in passing["periods"]], key, passing["match"][key],
                  f"period {key}")
        else:
            compare("passing", None, None, key)

    if shot["coverage_complete"]:
        for group in [shot["match"], *shot["teams"], *shot["players"], *shot["periods"]]:
            m = group["metrics"]
            total_shots = m["shots"]
            known = not m["unclassified_shots"]
            compare("shot", total_shots, m["shots_on_target"] + m["shots_off_target"]
                    + m["blocked_shots"] + m["unclassified_shots"], "shot categories")
            for key, numerator in (("shot_accuracy_pct", m["shots_on_target"]),
                                   ("conversion_pct", m["goals"])):
                if total_shots and known:
                    compare("shot", m[key], 100 * numerator / total_shots, key)
                else:
                    compare("shot", m[key] is None, True, key + " unavailable")
            if m["xg"] is not None and known:
                compare("shot", m["goals_minus_xg"], m["goals"] - m["xg"], "goals minus xG")
            else:
                compare("shot", m["goals_minus_xg"] is None, True, "goals minus xG unavailable")
            if m["xg"] is not None and total_shots:
                compare("shot", m["average_xg_per_shot"], m["xg"] / total_shots, "average xG")
            else:
                compare("shot", m["average_xg_per_shot"] is None, True, "average xG unavailable")
            types = list(group["shot_types"].values())
            total("shot", types, "shots", total_shots, "penalty breakdown")
    if passing["coverage_complete"]:
        for m in [passing["match"], *(r["metrics"] for r in passing["teams"]),
                  *(r["metrics"] for r in passing["players"]), *(r["metrics"] for r in passing["periods"])]:
            classified = m["completed"] + m["incomplete"]
            compare("passing", m["attempts"], classified + m["unknown"], "pass categories")
            if classified:
                compare("passing", m["completion_pct"], 100 * m["completed"] / classified, "completion")
            else:
                compare("passing", m["completion_pct"] is None, True, "completion unavailable")
            compare("passing", m["progressive_evaluable"] + m["progressive_unknown"], m["attempts"],
                    "progressive coverage")
            if m["progressive_unknown"]:
                compare("passing", m["progressive_passes"] is None, True, "progressive total unavailable")
            else:
                compare("passing", m["progressive_passes"], m["progressive_identified"], "progressive total")

    for check in checks.values():
        check["status"] = ("fail" if check["failures"] else "unavailable" if not check["checked"]
                           else "partial" if check["unavailable"] else "pass")
    warnings = list(dict.fromkeys(w for result in (team, player, shot, passing, network)
                                  for w in result["warnings"]))
    unavailable = []
    pm = passing["match"]
    sm = shot["match"]["metrics"]
    if pm["unknown"]:
        warnings.append(f"Unclassified pass outcomes: {pm['unknown']}.")
    if pm["progressive_unknown"]:
        unavailable.append(f"Progressive total: {pm['progressive_unknown']} unevaluable passes.")
    if sm["unclassified_shots"]:
        warnings.append(f"Unclassified shot outcomes: {sm['unclassified_shots']}.")
    if sm["xg"] is None:
        unavailable.append("Total xG unavailable due to incomplete shot coverage or missing xG.")
    if sm["non_penalty_xg"] is None:
        unavailable.append("Non-penalty xG unavailable due to coverage, type or xG.")
    untimed = sum(p["playing_seconds"] is None for p in player["players"])
    if untimed:
        unavailable.append(f"Playing time unavailable for {untimed} lineup players.")
    return {"match_id": mid, "source_events": len(snapshot["events"]), "checks": checks,
            "warnings": list(dict.fromkeys(warnings)), "unavailable_metrics": unavailable}
