"""Database model and migration tests using isolated SQLite only."""
import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HAS_DB = all(importlib.util.find_spec(name) for name in ("sqlalchemy", "alembic"))

if HAS_DB:
    from sqlalchemy import create_engine, event, inspect, text
    from sqlalchemy.exc import IntegrityError
    from sqlalchemy.orm import Session
    from alembic.autogenerate import compare_metadata
    from alembic.migration import MigrationContext
    from backend.tactiq_db.models import (
        Base, Competition, Season, CompetitionSeason, Team, Player, Match, Lineup,
        Event, Pass, Shot, PositionInterval, Substitution, EventLink, IngestionRun,
    )


@unittest.skipUnless(HAS_DB, "Install requirements-db.txt for database tests")
class DatabaseTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://")
        @event.listens_for(self.engine, "connect")
        def enable_foreign_keys(connection, _):
            connection.execute("PRAGMA foreign_keys=ON")
        Base.metadata.create_all(self.engine)

    def tearDown(self):
        self.engine.dispose()

    def test_metadata_constraints_and_indexes(self):
        tables = Base.metadata.tables
        self.assertEqual(len(tables), 14)
        self.assertEqual(list(tables["events"].primary_key.columns.keys()), ["match_id", "event_id"])
        self.assertEqual(list(tables["passes"].primary_key.columns.keys()), ["match_id", "event_id"])
        self.assertIn("uq_lineup_match_player", {c.name for c in tables["lineups"].constraints})
        self.assertIn("uq_event_match_index", {c.name for c in tables["events"].constraints})
        self.assertIn("ix_events_match_type", {i.name for i in tables["events"].indexes})
        self.assertIn("ix_event_links_target", {i.name for i in tables["event_links"].indexes})
        self.assertTrue(tables["events"].foreign_key_constraints)

    def test_relationships_and_missing_json(self):
        eid = "00000000-0000-0000-0000-000000000001"
        with Session(self.engine) as session:
            session.add_all([Competition(competition_id=43), Season(season_id=106),
                             Team(team_id=1), Team(team_id=2), Player(player_id=10)])
            session.flush()
            session.add(CompetitionSeason(competition_id=43, season_id=106))
            session.flush()
            session.add(Match(match_id=7, competition_id=43, season_id=106,
                              home_team_id=1, away_team_id=2))
            session.flush()
            session.add(Lineup(match_id=7, team_id=1, player_id=10, attributes={"jersey_number": 9}))
            session.flush()
            session.add(Event(match_id=7, event_id=eid, event_index=1, period=1,
                              timestamp="00:00:00", elapsed_ms=0, team_id=1, player_id=10,
                              event_type_id=30, location=None, attributes={"under_pressure": True}))
            session.flush()
            session.add(Pass(match_id=7, event_id=eid, recipient_id=10, attributes={}))
            session.flush()
            session.expire_all()
            record = session.get(Event, (7, eid))
            self.assertEqual(record.lineup.player_id, 10)
            self.assertEqual(record.pass_record.recipient_id, 10)
            self.assertIsNone(record.shot)
            self.assertEqual(record.attributes, {"under_pressure": True})
            self.assertEqual(session.execute(text("SELECT location IS NULL FROM events")).scalar(), 1)
            with self.assertRaises(IntegrityError), session.begin_nested():
                session.add(Shot(match_id=7, event_id="00000000-0000-0000-0000-000000000002",
                                 xg=0.2, attributes={}))
                session.flush()
            shot_id = "00000000-0000-0000-0000-000000000003"
            session.add(Event(match_id=7, event_id=shot_id, event_index=2, period=1,
                              timestamp="00:00:01", elapsed_ms=1000, team_id=1, player_id=10,
                              event_type_id=16, attributes={}))
            session.flush()
            session.add(Shot(match_id=7, event_id=shot_id, xg=0.2, attributes={}))
            session.flush()
            self.assertEqual(session.get(Event, (7, shot_id)).shot.xg, 0.2)
            with self.assertRaises(IntegrityError), session.begin_nested():
                session.add(Lineup(match_id=7, team_id=2, player_id=10, attributes={}))
                session.flush()

    def test_migration_roundtrip_and_metadata(self):
        with tempfile.TemporaryDirectory() as d:
            url = "sqlite:///" + (Path(d) / "test.sqlite").as_posix()
            env = os.environ | {"DATABASE_URL": url}
            for args in (["upgrade", "head"], ["downgrade", "base"], ["upgrade", "head"]):
                subprocess.run([sys.executable, "-m", "alembic", *args], env=env, check=True,
                               capture_output=True, text=True)
                engine = create_engine(url)
                try:
                    with engine.connect() as connection:
                        if args[0] == "upgrade":
                            self.assertEqual(compare_metadata(MigrationContext.configure(connection), Base.metadata), [])
                        else:
                            self.assertEqual(inspect(connection).get_table_names(), ["alembic_version"])
                finally:
                    engine.dispose()

    def test_postgresql_offline_sql(self):
        env = os.environ | {"DATABASE_URL": "postgresql+psycopg://localhost/taqtic_offline"}
        result = subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head", "--sql"],
                                env=env, check=True, capture_output=True, text=True)
        self.assertIn("JSONB", result.stdout)
        self.assertIn("UUID", result.stdout)
        self.assertIn("DEFERRABLE INITIALLY DEFERRED", result.stdout)


if __name__ == "__main__":
    unittest.main()
