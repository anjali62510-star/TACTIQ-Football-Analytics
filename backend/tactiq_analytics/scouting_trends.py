"""Conservative recurring-pattern rules over match-level evidence."""
from dataclasses import dataclass
from math import ceil, isfinite
from backend.tactiq_ingest.coverage import recurrence_usable


@dataclass(frozen=True)
class TrendThresholds:
    min_matches: int = 2
    recurrence: float = .6
    min_coverage: float = .8
    high_shots: int = 10
    low_shots: int = 8
    min_mapped_passes: int = 10
    min_coordinate_share: float = .85
    min_progressive: int = 5
    xg_range: float = .75
    defensive_actions: int = 12

    def __post_init__(self):
        if (self.min_matches < 2 or not 0 < self.min_coverage <= 1 or not isfinite(self.xg_range) or not .5 < self.recurrence <= 1 or not 0 < self.min_coordinate_share <= 1
                or min(self.high_shots,self.low_shots,self.min_mapped_passes,self.min_progressive,
                       self.defensive_actions) < 1 or self.xg_range <= 0 or self.low_shots >= self.high_shots):
            raise ValueError("Invalid trend thresholds")


def detect(team_id, rows, thresholds=None):
    t = thresholds or TrendThresholds()
    if len({r["match_id"] for r in rows}) != len(rows):
        raise ValueError("Duplicate match evidence")
    findings = []
    usable = [r for r in rows if recurrence_usable(r)]
    def add(rule, title, eligible, matching, metric, values, note):
        if (not rows or len(eligible) / len(rows) < t.min_coverage
                or len(eligible) < t.min_matches
                or len(matching) < max(t.min_matches, ceil(len(eligible)*t.recurrence))):
            return
        findings.append({"kind":"recurrence", "rule_id":rule, "title":title, "team_id":team_id, "sample_size":len(eligible),
            "matching_matches":len(matching), "coverage":{"eligible":len(eligible),"selected":len(rows)},
            "qualification":"repeated_observation", "confidence":"descriptive",
            "thresholds":dict(vars(t)),
            "evidence":[{"match_id":r["match_id"], "source_revision":r["source_revision"],
                "snapshot_fingerprint":r["snapshot_fingerprint"], "metric":metric, "value":v,
                "matches_rule":r["match_id"] in {m["match_id"] for m in matching},
                "event_ids": (r["spatial"][metric.split(":", 1)[0]]["bins"].get(
                    metric.split(":", 1)[1], {}).get("event_ids", []) if ":" in metric else [])}
                for r,v in zip(eligible,values)], "methodology":note})
    shots = [r for r in usable if r["metrics"].get("shots") is not None]
    for rule,title,predicate in (("high_shots","Repeated higher shot volume",lambda v:v >= t.high_shots),
                                  ("low_shots","Repeated lower shot volume",lambda v:v <= t.low_shots)):
        add(rule,title,shots,[r for r in shots if predicate(r["metrics"]["shots"])],"shots",
            [r["metrics"]["shots"] for r in shots], "Thresholds are screening choices, with no league adjustment.")
    periods = [r for r in usable if r["spatial"]["period_shots"] is not None]
    for first, second, key in (("1","2","first_half_shots"),("2","1","second_half_shots")):
        matching = [r for r in periods if r["spatial"]["period_shots"][first] > r["spatial"]["period_shots"][second]]
        add(key, "More shots in the " + ("first" if first == "1" else "second") + " half",
            periods,matching,"half_shot_difference",[r["spatial"]["period_shots"][first] -
            r["spatial"]["period_shots"][second] for r in periods], "Periods 1 and 2 only, including stoppage time.")
    for field, minimum in (("channels",t.min_mapped_passes),("progression",t.min_progressive)):
        eligible, winners = [], {}
        for r in usable:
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
    xg = [r for r in usable if r["metrics"].get("xg") is not None]
    if rows and len(xg) / len(rows) >= t.min_coverage and len(xg) >= t.min_matches:
        values = [r["metrics"]["xg"] for r in xg]
        if max(values)-min(values) >= t.xg_range:
            findings.append({"kind":"variation", "rule_id":"xg_range", "title":"xG varied across selected matches", "team_id":team_id,
                "qualification":"descriptive_variation", "confidence":"descriptive",
                "sample_size":len(xg), "matching_matches":len(xg), "coverage":{"eligible":len(xg),"selected":len(rows)},
                "evidence":[{"match_id":r["match_id"],"source_revision":r["source_revision"],
                    "snapshot_fingerprint":r["snapshot_fingerprint"],"metric":"xg","value":r["metrics"]["xg"],
                    "matches_rule":True, "event_ids":[]} for r in xg],
                "methodology":"Maximum minus minimum supplied match xG. This describes variation, not a recurring style."})
    defense = [r for r in usable if all(r["metrics"].get(k) is not None for k in ("tackles","interceptions"))]
    values = [r["metrics"]["tackles"] + r["metrics"]["interceptions"] for r in defense]
    add("defensive_volume","Repeated higher defensive action count",defense,
        [r for r,v in zip(defense,values) if v >= t.defensive_actions],"tackles_plus_interceptions",values,
        "Sum of recorded tackles and interceptions. Counts reflect opportunities as well as actions.")
    validate_evidence(findings, rows)
    return findings


def validate_evidence(findings, rows):
    """Reject mismatched match, provenance, metric and event references."""
    by_id = {r["match_id"]: r for r in rows}
    for finding in findings:
        evidence = finding["evidence"]
        if len({e["match_id"] for e in evidence}) != len(evidence):
            raise ValueError("Duplicate evidence reference")
        for e in evidence:
            row = by_id.get(e["match_id"])
            if (row is None or not recurrence_usable(row) or
                    any(e.get(k) != row.get(k) for k in ("source_revision", "snapshot_fingerprint"))):
                raise ValueError("Evidence source mismatch")
            metric = e["metric"]
            allowed_ids = []
            if ":" in metric:
                field, zone = metric.split(":", 1)
                group = row["spatial"][field]["bins"].get(zone, {})
                value, allowed_ids = group.get("count"), group.get("event_ids", [])
            elif metric == "half_shot_difference":
                p = row["spatial"]["period_shots"]
                value = (p["1"] - p["2"]) if finding["rule_id"] == "first_half_shots" else (p["2"] - p["1"])
            elif metric == "tackles_plus_interceptions":
                value = row["metrics"]["tackles"] + row["metrics"]["interceptions"]
            else:
                value = row["metrics"].get(metric)
            if value is None or value != e["value"] or not set(e["event_ids"]) <= set(allowed_ids):
                raise ValueError("Evidence metric or event mismatch")
            rule = finding["rule_id"]
            thresholds = finding.get("thresholds", {})
            if rule == "high_shots":
                matches = value >= thresholds["high_shots"]
            elif rule == "low_shots":
                matches = value <= thresholds["low_shots"]
            elif rule in ("first_half_shots", "second_half_shots"):
                matches = value > 0
            elif rule == "defensive_volume":
                matches = value >= thresholds["defensive_actions"]
            elif ":" in metric:
                field, zone = metric.split(":", 1)
                counts = {k: v["count"] for k, v in row["spatial"][field]["bins"].items()}
                matches = value == max(counts.values()) and list(counts.values()).count(value) == 1
            else:
                matches = True
            if e["matches_rule"] != matches:
                raise ValueError("Evidence rule flag mismatch")
        if (finding["sample_size"] != len(evidence) or finding["matching_matches"] !=
                sum(e["matches_rule"] for e in evidence)):
            raise ValueError("Evidence sample count mismatch")
