"""Read-only multi-match benchmark. Supply an existing SQLite database."""
import argparse
import json
import platform
import sqlite3
import statistics
import time
from pathlib import Path
from unittest.mock import patch

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from backend.tactiq_db.models import Match, Lineup
from backend.tactiq_api import (analytics_service, team_service, player_service, comparison_service,
                                scouting_service, player_scouting_service, opposition_service)
from backend.tactiq_api.snapshot_scope import snapshot_request
from backend.tactiq_insights import generate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("--repeats", type=int, default=3)
    args = parser.parse_args()
    if not args.database.is_file() or not 1 <= args.repeats <= 20:
        parser.error("Provide an existing database and 1–20 repeats")
    uri = args.database.resolve().as_uri() + "?mode=ro&immutable=1"
    engine = create_engine("sqlite://", creator=lambda: sqlite3.connect(uri, uri=True))
    with Session(engine) as session:
        ids = list(session.scalars(select(Match.match_id).order_by(Match.match_id)))
        if not ids:
            parser.error("No matches in database")
        first = session.get(Match, ids[0])
        team, other = first.home_team_id, first.away_team_id
        player = session.scalar(select(Lineup.player_id).where(Lineup.team_id == team)
                                .order_by(Lineup.player_id))
        if player is None:
            parser.error("No lineup player for first home team")
        doc, source = analytics_service.load_snapshot(session, ids[0])
        scope = dict(competition_id=first.competition_id, season_id=first.season_id,
                     date_from=None, date_to=None, sample_limit=None)
        @snapshot_request
        def repeated():
            return [analytics_service.load_snapshot(session, ids[0]) for _ in range(3)]
        cases = {
            "snapshots": lambda: analytics_service.load_snapshots(session, ids),
            "team_profile": lambda: team_service.aggregate(session, team),
            "player_profile": lambda: player_service.aggregate(session, player),
            "comparison": lambda: comparison_service.compare(session, "team", team, other, **scope),
            "team_scouting": lambda: scouting_service.analyze(session, team),
            "player_scouting": lambda: player_scouting_service.report(session, player),
            "opposition": lambda: opposition_service.analyze(session, team),
            "insight_one": lambda: generate(doc, events_complete=source is not None),
            "repeated_snapshot": repeated,
        }
        def measure(fn):
            times = []
            for _ in range(args.repeats):
                start = time.perf_counter()
                result = fn()
                times.append(round((time.perf_counter() - start) * 1000, 2))
            return result, {"milliseconds": times, "median_ms": statistics.median(times)}
        print(json.dumps({"platform": platform.platform(), "python": platform.python_version(),
                          "matches": len(ids), "team": team, "player": player,
                          "method": "wall time; same read-only session; no server/network time"}))
        for name, fn in cases.items():
            with patch("backend.tactiq_api.snapshot_scope.current", return_value=None), \
                 patch("backend.tactiq_api.analytics_service.current", return_value=None):
                baseline, before = measure(fn)
            optimized, after = measure(fn)
            if baseline != optimized:
                raise AssertionError("Output mismatch: " + name)
            print(json.dumps(dict(case=name, uncached=before, request_scoped=after, equivalent=True)), flush=True)
    engine.dispose()


if __name__ == "__main__":
    main()
