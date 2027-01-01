"""Read-only selection and orchestration for cross-match scouting."""
from backend.tactiq_ingest.coverage import events_usable, source_status
from .snapshot_scope import snapshot_request
from backend.tactiq_analytics.selection import validate_selection, configured_limit
from backend.tactiq_analytics.cross_match import aggregate, VERSION
from backend.tactiq_analytics.scouting_spatial import summarize as spatial_summary, combine as spatial_combine
from backend.tactiq_analytics.scouting_trends import detect, TrendThresholds
from backend.tactiq_analytics.shot_map import build_shot_map
from backend.tactiq_analytics.passing import build_pass_map, summarize as pass_summary

from . import team_service
from backend.tactiq_analytics.sample_context import sample_context
from .analytics_service import load_snapshots
from .catalog import with_names


class ScoutingInputError(ValueError):
    """The requested scope or selection is invalid."""


def catalog(session, team_id):
    team_service.identity(session, team_id)
    matches = with_names(session, team_service.matches(session, team_id))
    return [{"match_id":m["match_id"], "date":m["date"], "competition_id":m["competition_id"],
        "season_id":m["season_id"], "competition_name":m["competition_name"], "season_name":m["season_name"],
        "side":"home" if m["home_team_id"] == team_id else "away",
        "opponent_id":m["away_team_id"] if m["home_team_id"] == team_id else m["home_team_id"],
        "opponent_name":m["away_team_name"] if m["home_team_id"] == team_id else m["home_team_name"]}
        for m in matches]


def reason(row, competition_id, season_id, side):
    if competition_id is not None and row["competition_id"] != competition_id:
        return "Outside competition filter"
    if season_id is not None and row["season_id"] != season_id:
        return "Outside season filter"
    if side is not None and row["side"] != side:
        return "Outside venue filter"
    return None


def match_page(session, team_id, limit, offset, competition_id=None, season_id=None, side=None):
    rows = [r for r in catalog(session, team_id) if not reason(r, competition_id, season_id, side)]
    return {"items":rows[offset:offset+limit], "total":len(rows), "limit":limit, "offset":offset, "selection_limit":configured_limit()}


@snapshot_request
def analyze(session, team_id, *, competition_id=None, season_id=None, side=None, match_ids=None,
            thresholds=None):
    identity = team_service.identity(session, team_id)
    all_rows = catalog(session, team_id)
    eligible = [r for r in all_rows if not reason(r, competition_id, season_id, side)]
    try:
        selected_ids = validate_selection((r["match_id"] for r in eligible), match_ids)
    except ValueError as exc:
        raise ScoutingInputError(str(exc)) from exc
    selected = [r for r in eligible if r["match_id"] in selected_ids]
    exclusions = []
    for row in all_rows:
        why = reason(row, competition_id, season_id, side)
        if why is None and row["match_id"] not in selected_ids:
            why = "Not selected"
        if why:
            exclusions.append({"match_id":row["match_id"], "reason":why})
    rows = []
    for start in range(0, len(selected), 10):
        batch = selected[start:start+10]
        snapshots = load_snapshots(session, [r["match_id"] for r in batch])
        for row in batch:
            doc, source = snapshots[row["match_id"]]
            if team_id not in (doc["match"]["home_team_id"], doc["match"]["away_team_id"]):
                raise ScoutingInputError("Match team does not match the requested scope.")
            performance = team_service.performance(session, team_id, doc["match"], snapshot_source=(doc, source))
            shots = build_shot_map(doc, events_complete=events_usable(source), team_id=team_id)
            passes = build_pass_map(doc, events_complete=events_usable(source), team_id=team_id)
            passing = pass_summary(passes["records"], passes["coverage_complete"])
            metrics = dict(performance["metrics"], through_balls=passing["through_balls"], crosses=passing["crosses"])
            rows.append(dict(row, metrics=metrics, spatial=spatial_summary(team_id, shots, passes),
                source_coverage=source_status(source), observed_events=len(doc["events"]) if events_usable(source) else None,
                source_revision=source.get("source_revision") if source else None,
                snapshot_fingerprint=source.get("snapshot_fingerprint") if source else None,
                warnings=list(dict.fromkeys(performance["warnings"] + shots["warnings"] + passes["warnings"]))))
    totals = aggregate(rows)
    scopes = {}
    for row in rows:
        key = (row["competition_id"], row["season_id"])
        scopes[key] = scopes.get(key, 0) + 1
    warnings = ["Selected matches describe a limited event sample, without continuous tracking or inferred intent."]
    if len(rows) < (thresholds or TrendThresholds()).min_matches:
        warnings.append("Insufficient matches for recurring findings.")
    if len(scopes) > 1:
        warnings.append("Multiple competition or season scopes are pooled. Interpret comparisons with care.")
    if any(r["source_coverage"] != "source_reconciled" for r in rows):
        warnings.append("Unreconciled matches are excluded from recurrence; upstream completeness is unknown.")
    if any(r["source_revision"] is None for r in rows):
        warnings.append("Some matches lack source provenance.")
    return dict(team_id=team_id, team_name=identity["name"], version=VERSION,
        sample_context=sample_context(rows, "team"),
        scope={"match_limit":configured_limit(), "competition_id":competition_id,"season_id":season_id,"side":side,
               "min_matches":(thresholds or TrendThresholds()).min_matches,
               "recurrence":(thresholds or TrendThresholds()).recurrence,
               "high_shots":(thresholds or TrendThresholds()).high_shots,
               "low_shots":(thresholds or TrendThresholds()).low_shots},
        selected_matches=len(rows), excluded_count=len(exclusions), exclusions=exclusions[:200],
        competitions=[{"competition_id":c,"season_id":s,"matches":n} for (c,s),n in sorted(scopes.items())],
        **totals, fingerprint=spatial_combine(rows), matches=rows,
        findings=detect(team_id, rows, thresholds), warnings=warnings)
