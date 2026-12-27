"""Strict cross-match aggregation of existing team metrics."""
import math
from statistics import pstdev

VERSION = "cross-match-1"
COUNT_METRICS = ("goals_scored", "shots", "shots_on_target", "shot_goals", "passes_attempted",
    "completed_passes", "incomplete_passes", "unclassified_passes", "progressive_passes",
    "progressive_evaluable", "progressive_unknown", "key_passes", "through_balls", "crosses",
    "tackles", "interceptions", "recoveries", "clearances", "blocks", "fouls_committed",
    "yellow_cards", "red_cards")
VALUE_METRICS = ("xg", "non_penalty_xg")
METRICS = COUNT_METRICS + VALUE_METRICS


def aggregate(rows):
    n = len(rows)
    result = {}
    for key in METRICS:
        values = [r["metrics"].get(key) for r in rows]
        available = [v for v in values if v is not None]
        total = math.fsum(available) if key in VALUE_METRICS else sum(available)
        complete = bool(n) and len(available) == n
        result[key] = {"total": total if complete else None, "per_match": total / n if complete else None,
                       "eligible_matches": len(available), "selected_matches": n}
    def total(key):
        return result[key]["total"]
    def ratio(a, b, scale=1):
        return scale * a / b if a is not None and b is not None and b > 0 else None
    completed, incomplete = total("completed_passes"), total("incomplete_passes")
    classified = completed + incomplete if completed is not None and incomplete is not None else None
    derived = {"pass_completion_pct": ratio(completed, classified, 100),
               "average_xg_per_shot": ratio(total("xg"), total("shots")),
               "shot_goals_minus_xg": (total("shot_goals") - total("xg")
                   if total("shot_goals") is not None and total("xg") is not None else None)}
    variability = {}
    for key in ("shots", "xg", "tackles", "interceptions"):
        values = [r["metrics"].get(key) for r in rows]
        variability[key] = ({"min": min(values), "max": max(values), "population_sd": pstdev(values)}
                            if len(values) >= 2 and all(v is not None for v in values) else None)
    return {"metrics": result, "derived": derived, "variability": variability}
