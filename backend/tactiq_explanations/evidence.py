"""Build and validate bounded evidence packets and render grounded explanations."""
import hashlib
import json
import math
from datetime import datetime, timezone

from .contracts import Explanation, ExplanationError, Selection
from .verification import verify_insight

PACKET_VERSION = "explanation-evidence-1"
MAX_PACKET_BYTES = 24000
ZONES = {"defensive", "middle", "attacking"} | {
    a + " to " + b for a in ("left", "central", "right") for b in ("left", "central", "right")}
HYPOTHESES = {
    "chance_quality": "This pattern may reflect differences in the locations or situations of recorded attempts.",
    "period_variation": "The distribution may reflect changing match conditions across periods.",
    "finishing_variance": "The gap may reflect ordinary match-level variation in shot outcomes.",
    "circulation": "The distribution may indicate where recorded passing connections were most frequent.",
    "progression": "The pattern may suggest differences in how recorded passes advanced the ball.",
    "defensive_workload": "The counts may reflect differences in opportunities to record defensive actions.",
    "individual_contribution": "The recorded actions may indicate a larger share of the observed contribution.",
    "limited_evidence": "The available evidence supports only a limited description of recorded events.",
}


def allowed_interpretations(insight):
    rule, category = insight["rule_id"], insight["category"]
    if not insight["coverage_complete"]:
        return ["limited_evidence"]
    if "xg_gap" in rule or rule == "player_scoring":
        choices = ["finishing_variance"]
    elif "half" in rule or "period" in rule:
        choices = ["period_variation"]
    elif "progressive" in rule:
        choices = ["progression"]
    elif category == "attacking":
        choices = ["chance_quality"]
    elif category == "passing":
        choices = ["circulation"]
    elif category == "defensive":
        choices = ["defensive_workload"]
    elif category == "player":
        choices = ["individual_contribution"]
    else:
        choices = ["limited_evidence"]
    return choices + ["limited_evidence"]


def build_packet(snapshot, source, insight):
    verification = verify_insight(snapshot, source, insight)
    if verification is None:
        return None
    match = snapshot["match"]
    teams = {t["team_id"] for t in snapshot["teams"]}
    players = {p["player_id"] for p in snapshot["players"]}
    events = {e["event_id"] for e in snapshot["events"]}
    entities = teams | players
    evidence = insight.get("evidence") or []
    if (not source or not source.get("snapshot_fingerprint") or insight["match_id"] != match["match_id"] or insight["sample_size"] < 3
            or not evidence or len(evidence) > 24
            or insight.get("team_id") not in teams | {None}
            or insight.get("player_id") not in players | {None}):
        return None
    if insight.get("player_id") is not None and insight.get("team_id") is not None:
        if not any(r["player_id"] == insight["player_id"] and r["team_id"] == insight["team_id"]
                   for r in snapshot["lineups"]):
            return None
    rows = []
    for index, row in enumerate(evidence):
        value = row.get("value")
        if (type(value) not in (int, float) or not math.isfinite(value)
                or row.get("entity_id") not in entities | {None}
                or row.get("period") not in {None, 1, 2, 3, 4}
                or row.get("zone") not in ZONES | {None}
                or not set(row.get("event_ids", ())) <= events):
            return None
        rows.append({"index": index, **{k: row.get(k) for k in
                     ("metric", "value", "unit", "dataset", "entity_id", "period", "zone", "formula")},
                     "event_ids": list(row.get("event_ids", ()))[:12]})
    from backend.tactiq_ingest.coverage import source_status
    packet = {"packet_version": PACKET_VERSION, "match_id": match["match_id"],
              "match_context": {k: match.get(k) for k in
                                ("competition_id", "season_id", "home_team_id", "away_team_id", "date")},
              "insight_id": insight["insight_id"], "category": insight["category"],
              "rule_id": insight["rule_id"], "rule_version": insight["rule_version"],
              "team_id": insight.get("team_id"), "player_id": insight.get("player_id"),
              "observation": insight["title"], "evidence": rows, "sample_size": insight["sample_size"],
              "sample_unit": insight["sample_unit"], "coverage_complete": insight["coverage_complete"],
              "coverage": insight.get("coverage"), "methodology": insight.get("methodology"),
              "limitations": insight["limitations"],
              "verification": verification, "claim_scope": "single_match",
              "source": {k: source.get(k) for k in ("source_revision", "snapshot_fingerprint", "canonical_version")},
              "source_coverage": source_status(source), "observed_events": len(snapshot["events"]),
              "upstream_completeness": "unknown"}
    encoded = json.dumps(packet, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    if len(encoded) > MAX_PACKET_BYTES:
        return None
    return packet


def fingerprint(packet):
    return hashlib.sha256(json.dumps(packet, sort_keys=True, separators=(",", ":"),
                                     allow_nan=False).encode()).hexdigest()


def confidence(packet):
    # Current explanation contracts describe one match. Event volume cannot
    # establish confidence in a persistent tactical pattern.
    return "Limited"


def validate_selection(packet, allowed, selection):
    try:
        s = Selection.model_validate(selection)
    except Exception:
        raise ExplanationError(502, "ai_invalid_output", "AI output failed validation.") from None
    rows = packet["evidence"]
    entities = {r["entity_id"] for r in rows if r["entity_id"] is not None}
    entities.update(v for v in (packet["team_id"], packet["player_id"]) if v is not None)
    periods = {r["period"] for r in rows if r["period"] is not None}
    zones = {r["zone"] for r in rows if r["zone"] is not None}
    if (s.insight_id != packet["insight_id"] or s.interpretation not in allowed
            or sorted(s.evidence_indices) != list(range(len(rows)))
            or len(set(s.entity_ids)) != len(s.entity_ids) or not set(s.entity_ids) <= entities
            or len(set(s.periods)) != len(s.periods) or not set(s.periods) <= periods
            or len(set(s.zones)) != len(s.zones) or not set(s.zones) <= zones):
        raise ExplanationError(502, "ai_invalid_output", "AI output failed evidence validation.")
    return s


def render(packet, selection, provider, model):
    parts = []
    for index in selection.evidence_indices:
        row = packet["evidence"][index]
        context = [str(row[k]) for k in ("entity_id", "period", "zone") if row[k] is not None]
        label = row["metric"].replace("_", " ")
        parts.append(label + (" (" + ", ".join(context) + ")" if context else "") +
                     " = " + str(row["value"]) + " " + row["unit"])
    limitations = list(packet["limitations"])
    if not packet["coverage_complete"]:
        limitations.append("Some required classifications or coordinates are incomplete.")
    limitations.append("Upstream event completeness is unknown; source reconciliation does not establish it.")
    limitations.append("Single-match event data cannot establish intent or causation.")
    return Explanation(insight_id=packet["insight_id"], summary=packet["observation"],
        evidence_explanation=". ".join(parts) + ".",
        tactical_interpretation=HYPOTHESES[selection.interpretation],
        limitations=list(dict.fromkeys(limitations)), confidence_label=confidence(packet),
        provider=provider, model=model, generated_at=datetime.now(timezone.utc).isoformat())
