"""Read-only opposition preparation over existing scouting and insight services."""
from backend.tactiq_ingest.coverage import events_usable, source_status
from .snapshot_scope import snapshot_request
from sqlalchemy import select
from backend.tactiq_analytics.opposition import preparation_metrics, contributors
from backend.tactiq_api import scouting_service, player_scouting_service
from backend.tactiq_api.analytics_service import load_snapshots
from backend.tactiq_db.models import Player
from backend.tactiq_insights import generate


@snapshot_request
def analyze(session, team_id, *, competition_id=None, season_id=None, side=None, match_ids=None):
    player_scouting_service.validate_scope(session, team_id, competition_id, season_id)
    catalog = scouting_service.catalog(session, team_id)
    available = [r for r in catalog if not scouting_service.reason(r, competition_id, season_id, side)]
    if not available:
        if match_ids:
            raise scouting_service.ScoutingInputError("No matches belong to the selected scope.")
    scouting = scouting_service.analyze(session, team_id, competition_id=competition_id,
        season_id=season_id, side=side, match_ids=match_ids)
    ids = [r["match_id"] for r in scouting["matches"]]
    players = player_scouting_service.match_rows(session, ids, team_id=team_id)
    names = dict(session.execute(select(Player.player_id, Player.name).where(Player.player_id.in_(players))).all())
    for pid, rows in players.items():
        for row in rows:
            row["player_name"] = names.get(pid)
    key_players = contributors(players)
    observations = []
    for start in range(0, len(ids), 5):
        snapshots = load_snapshots(session, ids[start:start+5])
        for mid, (doc, source) in snapshots.items():
            result = generate(doc, events_complete=events_usable(source))
            candidates = [i for i in result["insights"] if i["team_id"] == team_id and
                          i["category"] in ("attacking", "passing", "defensive") and i["player_id"] is None]
            candidates.sort(key=lambda i: (i["significance"] != "strong", i["rule_id"], i["insight_id"]))
            seen = set()
            for insight in candidates:
                if insight["category"] in seen:
                    continue
                seen.add(insight["category"])
                observations.append(dict(insight, team_name=scouting["team_name"], player_name=None,
                    source_coverage=source_status(source),
                    source_revision=source.get("source_revision") if source else None,
                    snapshot_fingerprint=source.get("snapshot_fingerprint") if source else None))
    return {"team_id":team_id, "team_name":scouting["team_name"], "available_matches":len(available),
            "scouting":scouting, "preparation":preparation_metrics(scouting),
            "contributors":key_players, "match_observations":observations,
            "limitations":["Historical selected events do not predict future fixtures or establish coaching intent.",
                "Contributor selection uses recorded thresholds, not player ratings.",
                "AI explanations, when requested, apply to individual source-match findings only."]}
