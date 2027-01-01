"""SQLite snapshot result handling keeps canonical UUID strings intact."""
from datetime import date
import unittest

from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from backend.tactiq_api.analytics_service import _load_snapshots, _sqlite_uuid_text
from backend.tactiq_db.models import (
    Base,
    Competition,
    CompetitionSeason,
    Event,
    EventLink,
    Match,
    Season,
    Team,
)


class SnapshotOptimizationTests(unittest.TestCase):
    def test_compact_sqlite_uuid_is_formatted_like_the_typed_uuid_result(self):
        compact = "0009ec9d4ed44157b62c12d8cf0315f9"
        canonical = "0009ec9d-4ed4-4157-b62c-12d8cf0315f9"
        self.assertEqual(_sqlite_uuid_text(compact), canonical)
        self.assertEqual(_sqlite_uuid_text(compact.upper()), canonical)
        self.assertEqual(_sqlite_uuid_text(canonical), canonical)
        self.assertEqual(_sqlite_uuid_text(canonical.upper()), canonical)
        self.assertIsNone(_sqlite_uuid_text(None))

    def test_snapshot_event_links_match_typed_uuid_contract(self):
        engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(engine)
        match_id = 7001
        event_id = "0009ec9d-4ed4-4157-b62c-12d8cf0315f9"
        target_id = "69fd3340-9937-40f4-a147-a02bf369de4f"
        try:
            with Session(engine) as session:
                session.add_all([
                    Competition(competition_id=7, name="Test competition"),
                    Season(season_id=1, name="Test season"),
                    CompetitionSeason(competition_id=7, season_id=1),
                    Team(team_id=11, name="Home"),
                    Team(team_id=12, name="Away"),
                    Match(
                        match_id=match_id,
                        competition_id=7,
                        season_id=1,
                        home_team_id=11,
                        away_team_id=12,
                        date=date(2024, 1, 1),
                        home_score=0,
                        away_score=0,
                    ),
                ])
                session.flush()
                session.add_all([
                    Event(
                        match_id=match_id,
                        event_id=event_id,
                        event_index=0,
                        period=1,
                        timestamp="00:00:01.000",
                        elapsed_ms=1000,
                        team_id=11,
                        player_id=None,
                        event_type_id=1,
                        event_type_name="Pass",
                        possession_id=None,
                        possession_team_id=11,
                        location=[10.0, 20.0],
                        attributes={},
                    ),
                    Event(
                        match_id=match_id,
                        event_id=target_id,
                        event_index=1,
                        period=1,
                        timestamp="00:00:02.000",
                        elapsed_ms=2000,
                        team_id=11,
                        player_id=None,
                        event_type_id=1,
                        event_type_name="Pass",
                        possession_id=None,
                        possession_team_id=11,
                        location=[20.0, 30.0],
                        attributes={},
                    ),
                    EventLink(
                        match_id=match_id,
                        event_id=event_id,
                        target_event_id=target_id,
                        kind="related",
                    ),
                ])
                session.commit()
                snapshot = _load_snapshots(session, [match_id])[match_id][0]
                self.assertEqual(snapshot["event_links"], [{
                    "match_id": match_id,
                    "event_id": event_id,
                    "target_event_id": target_id,
                    "kind": "related",
                }])
        finally:
            engine.dispose()


if __name__ == "__main__":
    unittest.main()
