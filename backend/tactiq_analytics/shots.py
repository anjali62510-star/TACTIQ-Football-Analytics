"""Detailed deterministic shot analytics over canonical v2 records."""
import math
from collections import Counter, defaultdict

from .shot_map import build_shot_map
from .team import PLAY_PERIODS

METRIC_VERSION = "shot-analytics-1"
FIELDS = ("shots", "goals", "shots_on_target", "shots_off_target", "blocked_shots",
          "unclassified_shots", "shot_accuracy_pct", "conversion_pct", "xg",
          "non_penalty_xg", "goals_minus_xg", "average_xg_per_shot")


def summarize(records: list[dict], *, complete: bool) -> dict:
    """Summarize eligible map records without imputing missing values."""
    if not complete:
        return dict.fromkeys(FIELDS)
    categories = Counter(r["category"] for r in records)
    total = len(records)
    goals = categories["goal"]
    on_target = goals + categories["saved"]
    xg = (None if any(r["xg"] is None for r in records)
          else math.fsum(r["xg"] for r in records))
    non_penalty_xg = (None if any(r["penalty"] is None or
                                 (r["penalty"] is False and r["xg"] is None) for r in records)
                      else math.fsum(r["xg"] for r in records if r["penalty"] is False))
    known_outcomes = not categories["unclassified"]
    return {"shots": total, "goals": goals, "shots_on_target": on_target,
            "shots_off_target": categories["off_target"], "blocked_shots": categories["blocked"],
            "unclassified_shots": categories["unclassified"],
            "shot_accuracy_pct": 100 * on_target / total if total and known_outcomes else None,
            "conversion_pct": 100 * goals / total if total and known_outcomes else None,
            "xg": xg, "non_penalty_xg": non_penalty_xg,
            "goals_minus_xg": goals - xg if xg is not None and known_outcomes else None,
            "average_xg_per_shot": xg / total if xg is not None and total else None}


def _breakdown(records, complete):
    return {"metrics": summarize(records, complete=complete),
            "shot_types": {name: summarize([r for r in records if r["penalty"] is value],
                                            complete=complete)
                           for name, value in (("penalty", True), ("non_penalty", False),
                                               ("unknown", None))}}


def calculate_shot_analytics(snapshot: dict, *, events_complete: bool,
                             team_id: int | None = None) -> dict:
    """Return match, team, player and period summaries from the same shot records."""
    shot_map = build_shot_map(snapshot, events_complete=events_complete, team_id=team_id)
    complete = shot_map["coverage_complete"]
    records = shot_map["records"]
    teams = {t["team_id"]: t.get("name") for t in snapshot["teams"]}
    players = {p["player_id"]: p.get("name") for p in snapshot["players"]}
    by_team, by_player, by_period = defaultdict(list), defaultdict(list), defaultdict(list)
    for r in records:
        by_team[r["team_id"]].append(r)
        by_player[(r["team_id"], r["player_id"])].append(r)
        by_period[r["period"]].append(r)
    periods = sorted({e["period"] for e in snapshot["events"] if e.get("period") in PLAY_PERIODS})
    return {"match_id": shot_map["match_id"], "metric_version": METRIC_VERSION,
            "coverage_complete": complete, "warnings": shot_map["warnings"],
            "match": _breakdown(records, complete),
            "teams": [{"team_id": tid, "team_name": name, **_breakdown(by_team[tid], complete)}
                      for tid, name in teams.items() if team_id is None or tid == team_id],
            "players": [{"team_id": tid, "player_id": pid, "player_name": players.get(pid),
                         **_breakdown(rows, complete)} for (tid, pid), rows in by_player.items()],
            "periods": [{"period": period, **_breakdown(by_period[period], complete)}
                        for period in periods]}
