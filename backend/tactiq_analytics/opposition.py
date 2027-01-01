"""Opposition preparation views over existing scouting metrics."""
from backend.tactiq_analytics.cross_match import aggregate
from backend.tactiq_analytics.player_scouting import summarize

VERSION = "opposition-1"
DEFENSE = ("tackles", "interceptions", "recoveries", "clearances", "blocks",
           "fouls_committed", "yellow_cards", "red_cards")


def preparation_metrics(scouting):
    rows = scouting["matches"]
    venues = {side: aggregate([r for r in rows if r["side"] == side])
              if any(r["side"] == side for r in rows) else None for side in ("home", "away")}
    metrics = scouting["metrics"]
    goals, shots = metrics["shot_goals"]["total"], metrics["shots"]["total"]
    classified = all(r["metrics"].get("unclassified_shots") == 0 for r in rows)
    return {"version": VERSION, "venues": venues,
            "shot_conversion_pct": 100 * goals / shots if goals is not None and shots and classified else None,
            "defensive_distribution": {k: metrics[k]["total"] for k in DEFENSE}}


def contributors(player_rows):
    """Select transparent contribution thresholds without assigning a quality score."""
    result = []
    for pid, rows in player_rows.items():
        summary = summarize(rows)
        coverage = summary["source_coverage"]
        if (summary["participation"]["unknown_appearances"] or not coverage["selected_matches"]
                or coverage["reconciled_matches"] != coverage["selected_matches"]):
            continue
        m = summary["metrics"]
        def at_least(key, threshold):
            value = m[key]["total"]
            return value is not None and value >= threshold
        defensive = [m[k]["total"] for k in ("tackles", "interceptions")]
        reasons = []
        if at_least("goal_contribution", 1):
            reasons.append("At least one goal contribution")
        if at_least("key_passes", 5):
            reasons.append("At least five key passes")
        if all(v is not None for v in defensive) and sum(defensive) >= 5:
            reasons.append("At least five tackles and interceptions combined")
        if reasons:
            result.append({"player_id": pid, "name": rows[0]["player_name"], "reasons": reasons,
                "participation": summary["participation"], "metrics": m,
                "match_ids": [r["match_id"] for r in rows]})
    return sorted(result, key=lambda r: ((r["name"] or "").casefold(), r["player_id"]))
