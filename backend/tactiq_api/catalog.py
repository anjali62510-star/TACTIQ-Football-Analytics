"""Attach source names to a page of match records in batches."""
from sqlalchemy import select

from backend.tactiq_db.models import Competition, Season, Team


def with_names(session, matches):
    if not matches:
        return []
    team_ids = {r[key] for r in matches for key in ("home_team_id", "away_team_id")}
    competition_ids = {r["competition_id"] for r in matches}
    season_ids = {r["season_id"] for r in matches}
    teams = dict(session.execute(select(Team.team_id, Team.name).where(Team.team_id.in_(team_ids))).all())
    competitions = dict(session.execute(select(Competition.competition_id, Competition.name)
                                        .where(Competition.competition_id.in_(competition_ids))).all())
    seasons = dict(session.execute(select(Season.season_id, Season.name).where(Season.season_id.in_(season_ids))).all())
    return [dict(r, home_team_name=teams.get(r["home_team_id"]), away_team_name=teams.get(r["away_team_id"]),
                 competition_name=competitions.get(r["competition_id"]), season_name=seasons.get(r["season_id"]))
            for r in matches]
