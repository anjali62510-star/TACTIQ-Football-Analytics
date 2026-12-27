"""Conservative recurring-pattern rules over match-level evidence."""
from dataclasses import dataclass
from math import ceil


@dataclass(frozen=True)
class TrendThresholds:
    min_matches: int = 2
    recurrence: float = .6
    high_shots: int = 10
    low_shots: int = 8
    min_mapped_passes: int = 10
    min_coordinate_share: float = .85
    min_progressive: int = 5
    xg_range: float = .75
    defensive_actions: int = 12

    def __post_init__(self):
        if (self.min_matches < 2 or not .5 < self.recurrence <= 1 or not 0 < self.min_coordinate_share <= 1
                or min(self.high_shots,self.low_shots,self.min_mapped_passes,self.min_progressive,
                       self.defensive_actions) < 1 or self.xg_range <= 0 or self.low_shots >= self.high_shots):
            raise ValueError("Invalid trend thresholds")


def detect(team_id, rows, thresholds=None):
    t = thresholds or TrendThresholds()
    findings = []
    def add(rule, title, eligible, matching, metric, values, note):
        if len(eligible) < t.min_matches or len(matching) < max(t.min_matches, ceil(len(eligible)*t.recurrence)):
            return
        findings.append({"kind":"recurrence", "rule_id":rule, "title":title, "team_id":team_id, "sample_size":len(eligible),
            "matching_matches":len(matching), "coverage":{"eligible":len(eligible),"selected":len(rows)},
            "evidence":[{"match_id":r["match_id"], "source_revision":r["source_revision"],
                "snapshot_fingerprint":r["snapshot_fingerprint"], "metric":metric, "value":v,
                "matches_rule":r["match_id"] in {m["match_id"] for m in matching},
                "event_ids": (r["spatial"][metric.split(":", 1)[0]]["bins"].get(
                    metric.split(":", 1)[1], {}).get("event_ids", []) if ":" in metric else [])}
                for r,v in zip(eligible,values)], "methodology":note})
    shots = [r for r in rows if r["metrics"].get("shots") is not None]
    for rule,title,predicate in (("high_shots","Repeated higher shot volume",lambda v:v >= t.high_shots),
                                  ("low_shots","Repeated lower shot volume",lambda v:v <= t.low_shots)):
        add(rule,title,shots,[r for r in shots if predicate(r["metrics"]["shots"])],"shots",
            [r["metrics"]["shots"] for r in shots], "Thresholds are screening choices, with no league adjustment.")
    periods = [r for r in rows if r["spatial"]["period_shots"] is not None]
    for first, second, key in (("1","2","first_half_shots"),("2","1","second_half_shots")):
        matching = [r for r in periods if r["spatial"]["period_shots"][first] > r["spatial"]["period_shots"][second]]
        add(key, "More shots in the " + ("first" if first == "1" else "second") + " half",
            periods,matching,"half_shot_difference",[r["spatial"]["period_shots"][first] -
            r["spatial"]["period_shots"][second] for r in periods], "Periods 1 and 2 only, including stoppage time.")
    for field, minimum in (("channels",t.min_mapped_passes),("progression",t.min_progressive)):
        eligible, winners = [], {}
        for r in rows:
            s = r["spatial"][field]
            if not s["complete"] or not s["total"] or s["mapped"] < minimum or s["mapped"]/s["total"] < t.min_coordinate_share:
                continue
            counts = {k:len_ids["count"] for k,len_ids in s["bins"].items()}
            top = max(counts.values(), default=0)
            winner = [k for k,v in counts.items() if v == top]
            eligible.append(r)
            if len(winner) == 1:
                winners[r["match_id"]] = (winner[0],top)
        for zone in sorted({v[0] for v in winners.values()}):
            matching = [r for r in eligible if winners.get(r["match_id"], (None,))[0] == zone]
            add(field + ":" + zone, "Repeated leading " + ("passing channel" if field == "channels" else "progression zone") + " · " + zone,
                eligible,matching,field + ":" + zone,[r["spatial"][field]["bins"][zone]["count"] for r in eligible],
                "Unique leading mapped bin per match. Coordinate coverage and minimum counts are required.")
    xg = [r for r in rows if r["metrics"].get("xg") is not None]
    if len(xg) >= t.min_matches:
        values = [r["metrics"]["xg"] for r in xg]
        if max(values)-min(values) >= t.xg_range:
            findings.append({"kind":"variation", "rule_id":"xg_range", "title":"xG varied across selected matches", "team_id":team_id,
                "sample_size":len(xg), "matching_matches":len(xg), "coverage":{"eligible":len(xg),"selected":len(rows)},
                "evidence":[{"match_id":r["match_id"],"source_revision":r["source_revision"],
                    "snapshot_fingerprint":r["snapshot_fingerprint"],"metric":"xg","value":r["metrics"]["xg"],
                    "matches_rule":True, "event_ids":[]} for r in xg],
                "methodology":"Maximum minus minimum supplied match xG. This describes variation, not a recurring style."})
    defense = [r for r in rows if all(r["metrics"].get(k) is not None for k in ("tackles","interceptions"))]
    values = [r["metrics"]["tackles"] + r["metrics"]["interceptions"] for r in defense]
    add("defensive_volume","Repeated higher defensive action count",defense,
        [r for r,v in zip(defense,values) if v >= t.defensive_actions],"tackles_plus_interceptions",values,
        "Sum of recorded tackles and interceptions. Counts reflect opportunities as well as actions.")
    return findings
