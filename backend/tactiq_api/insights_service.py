"""Load one match once and filter deterministic observations."""
from backend.tactiq_ingest.coverage import events_usable
from .analytics_service import load_snapshot
from .read_service import ResourceNotFound
from backend.tactiq_insights.engine import generate


def match_insights(session, match_id, limit, offset, category=None, team_id=None, player_id=None, significance=None):
    snapshot, source = load_snapshot(session, match_id)
    teams = {t["team_id"] for t in snapshot["teams"]}
    players = {r["player_id"] for r in snapshot["lineups"]}
    if team_id is not None and team_id not in teams:
        raise ResourceNotFound("Team not found in this match.")
    if player_id is not None and player_id not in players:
        raise ResourceNotFound("Player not found in this match.")
    if team_id is not None and player_id is not None and not any(
            r["team_id"] == team_id and r["player_id"] == player_id for r in snapshot["lineups"]):
        raise ResourceNotFound("Player not found for this team in this match.")
    result = generate(snapshot, events_complete=events_usable(source))
    result["warnings"].append("Rule input coverage does not verify upstream event completeness.")
    names = {p["player_id"]: p.get("name") for p in snapshot["players"]}
    team_names = {t["team_id"]: t.get("name") for t in snapshot["teams"]}
    items = [dict(i, team_name=team_names.get(i["team_id"]), player_name=names.get(i["player_id"]))
             for i in result.pop("insights")
             if (category is None or i["category"] == category)
             and (team_id is None or i["team_id"] == team_id)
             and (player_id is None or i["player_id"] == player_id)
             and (significance is None or i["significance"] == significance)]
    return dict(result, source=source, items=items[offset:offset+limit], total=len(items), limit=limit, offset=offset)


def explanation_input(session, match_id, insight_id):
    snapshot, source = load_snapshot(session, match_id)
    result = generate(snapshot, events_complete=events_usable(source))
    insight = next((i for i in result["insights"] if i["insight_id"] == insight_id), None)
    if insight is None:
        raise ResourceNotFound("Insight not found in this match.")
    return snapshot, source, insight
