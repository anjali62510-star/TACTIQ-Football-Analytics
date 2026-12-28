"""Cross-match player scouting over existing player-match metrics."""
import math
from statistics import fmean, pstdev

VERSION = "player-scouting-1"
FIELDS = ("goals", "assists", "shots", "shots_on_target", "xg", "non_penalty_xg",
          "goal_contribution", "passes_attempted", "completed_passes", "incomplete_passes",
          "key_passes", "progressive_passes", "crosses", "through_balls", "tackles",
          "interceptions", "recoveries", "clearances", "blocks", "fouls_committed",
          "yellow_cards", "red_cards")


def appearance(row):
    if row["started"] is True or row["substituted_on"] is True:
        return True
    if row["started"] is False and row["substituted_on"] is False:
        return False
    return None


def summarize(rows):
    """One row per match, with strict metric coverage over confirmed appearances."""
    ids = [r["match_id"] for r in rows]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate player match")
    played = [r for r in rows if appearance(r) is True]
    unknown = sum(appearance(r) is None for r in rows)
    metrics, consistency = {}, {}
    for field in FIELDS:
        values = [r["metrics"].get(field) for r in played]
        valid = [v for v in values if v is not None]
        complete = bool(played) and len(valid) == len(played) and not unknown
        total = math.fsum(valid) if complete else None
        metrics[field] = {"total": total, "per_appearance": total / len(played) if complete else None,
                          "eligible_matches": len(valid), "appearances": len(played)}
        consistency[field] = ({"minimum": min(valid), "maximum": max(valid),
                               "population_sd": pstdev(valid)} if complete and len(valid) >= 2 else None)
    def count(key):
        values = [r[key] for r in rows]
        return None if any(v is None for v in values) else sum(values)
    seconds = count("playing_seconds")
    participation = {"listed_matches": len(rows), "appearances": None if unknown else len(played),
                     "confirmed_appearances": len(played), "unknown_appearances": unknown,
                     "starts": count("started"), "substituted_on": count("substituted_on"),
                     "substituted_off": count("substituted_off"), "playing_seconds": seconds}
    def total(k):
        return metrics[k]["total"]
    completed, incomplete = total("completed_passes"), total("incomplete_passes")
    denominator = None if completed is None or incomplete is None else completed + incomplete
    derived = {"pass_completion_pct": 100 * completed / denominator if denominator else None}
    findings = []
    for field, label in (("goal_contribution", "Recorded goal contributions"),
                         ("passes_attempted", "Recorded passing involvement"),
                         ("tackles", "Recorded tackles")):
        eligible = [(r["match_id"], r["metrics"].get(field)) for r in played
                    if r["metrics"].get(field) is not None]
        if len(eligible) >= 2 and all(v > 0 for _, v in eligible):
            findings.append({"metric": field, "title": label + " in each eligible appearance",
                             "eligible_matches": len(eligible), "selected_appearances": len(played),
                             "rule": "At least two eligible appearances, each with a value above zero.",
                             "evidence": [{"match_id": mid, "value": v} for mid, v in eligible]})
    return {"version": VERSION, "participation": participation, "metrics": metrics, "derived": derived,
            "consistency": consistency, "findings": findings}
