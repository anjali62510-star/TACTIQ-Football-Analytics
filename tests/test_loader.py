"""Isolated tests for canonical database loading."""
import importlib.util
import unittest
from copy import deepcopy

HAS_DB = all(importlib.util.find_spec(name) for name in ("sqlalchemy", "alembic"))

if HAS_DB:
    from unittest.mock import patch
    from sqlalchemy import func, select
    from sqlalchemy.orm import sessionmaker
    from backend.tactiq_db.load import dry_run_engine
    from backend.tactiq_db.loader import LoadError, load_match
    from backend.tactiq_db.models import Base


def fixture(mid=7):
    ids = [f"00000000-0000-0000-0000-{i:012d}" for i in range(1, 4)]
    events = []
    for i, (eid, kind) in enumerate(zip(ids, ("Pass", "Shot", "Substitution")), 1):
        events.append({"match_id": mid, "event_id": eid, "event_index": i, "period": 1,
                       "timestamp": "00:00:01", "elapsed_ms": 1000, "team_id": 1,
                       "player_id": 10, "event_type_id": i, "event_type_name": kind,
                       "possession_id": None, "possession_team_id": None,
                       "location": None, "attributes": {"flag": False}})
    return {
        "canonical_version": "2", "normalization_version": "1", "input_fingerprint": "d" * 64,
        "provenance": {"events": {"revision": "a" * 40, "sha256": "b" * 64,
                                  "url": "fixture", "retrieved_at": "fixture"}},
        "competition": {"competition_id": 43, "name": "Competition", "country": None},
        "season": {"competition_id": 43, "season_id": 106, "name": "Season"},
        "match": {"match_id": mid, "competition_id": 43, "season_id": 106,
                  "home_team_id": 1, "away_team_id": 2, "date": None,
                  "home_score": None, "away_score": None},
        "teams": [{"team_id": 1, "name": "A"}, {"team_id": 2, "name": "B"}],
        "players": [{"player_id": 10, "name": "One", "nickname": None},
                    {"player_id": 11, "name": "Two", "nickname": None}],
        "lineups": [{"match_id": mid, "team_id": 1, "player_id": pid, "attributes": {}}
                    for pid in (10, 11)],
        "position_intervals": [{"match_id": mid, "player_id": 10, "ordinal": 0,
                                "position_id": 3, "position": "Back", "from": "00:00",
                                "to": None, "from_period": 1, "to_period": None, "attributes": {}}],
        "events": events,
        "passes": [{"match_id": mid, "event_id": ids[0], "recipient_id": 11,
                    "outcome": None, "end_location": None, "length": None,
                    "angle": None, "attributes": {}}],
        "shots": [{"match_id": mid, "event_id": ids[1], "xg": 0.2,
                   "outcome": None, "end_location": None, "attributes": {}}],
        "substitutions": [{"match_id": mid, "event_id": ids[2], "outgoing_player_id": 10,
                           "replacement_player_id": 11, "outcome": None, "attributes": {}}],
        "event_links": [{"match_id": mid, "event_id": ids[0], "target_event_id": ids[1],
                         "kind": "related"}], "warnings": [],
    }


@unittest.skipUnless(HAS_DB, "Install requirements-db.txt for loader tests")
class LoaderTests(unittest.TestCase):
    def setUp(self):
        self.engine = dry_run_engine()
        self.factory = sessionmaker(bind=self.engine)

    def tearDown(self):
        self.engine.dispose()

    def count(self, name):
        table = Base.metadata.tables[name]
        with self.engine.connect() as conn:
            return conn.execute(select(func.count()).select_from(table)).scalar_one()

    def test_import_and_repeat(self):
        doc = fixture()
        first = load_match(self.factory, doc)
        self.assertEqual(first["status"], "imported")
        self.assertTrue(first["verified"])
        self.assertEqual(self.count("events"), 3)
        self.assertEqual(self.count("ingestion_runs"), 1)
        repeat = load_match(self.factory, doc)
        self.assertEqual(repeat["status"], "existing")
        self.assertEqual(repeat["counts"]["events"]["existing"], 3)
        self.assertEqual(self.count("events"), 3)
        self.assertEqual(self.count("ingestion_runs"), 1)
        self.assertEqual(self.count("position_intervals"), 1)

    def test_rollback_after_writes(self):
        with patch("backend.tactiq_db.loader.verify_match", side_effect=LoadError("verification failed")):
            with self.assertRaises(LoadError):
                load_match(self.factory, fixture())
        for name in ("competitions", "matches", "events", "ingestion_runs"):
            self.assertEqual(self.count(name), 0)

    def test_dry_run_and_nulls(self):
        result = load_match(self.factory, fixture(), dry_run=True)
        self.assertTrue(result["verified"])
        self.assertEqual(self.count("events"), 0)
        load_match(self.factory, fixture())
        events = Base.metadata.tables["events"]
        with self.engine.connect() as conn:
            self.assertIsNone(conn.execute(select(events.c.location)).first()[0])

    def test_bad_references_and_duplicate_ids(self):
        for mutate in (
            lambda d: d["events"][0].update(player_id=999),
            lambda d: d["events"].append(deepcopy(d["events"][0])),
            lambda d: d["passes"][0].update(recipient_id=999),
            lambda d: d["event_links"][0].update(target_event_id="missing"),
            lambda d: d["shots"].clear(),
        ):
            doc = fixture()
            mutate(doc)
            with self.assertRaises(LoadError):
                load_match(self.factory, doc)
        self.assertEqual(self.count("matches"), 0)

    def test_conflicting_revision_and_shared_records(self):
        load_match(self.factory, fixture())
        changed = fixture()
        changed["provenance"]["events"]["revision"] = "c" * 40
        with self.assertRaises(LoadError):
            load_match(self.factory, changed)
        other = fixture(8)
        other["teams"][0]["name"] = "Conflicting name"
        with self.assertRaises(LoadError):
            load_match(self.factory, other)
        self.assertEqual(self.count("matches"), 1)

    def test_integrity_error_rolls_back(self):
        doc = fixture()
        doc["shots"][0]["xg"] = 2
        with self.assertRaises(LoadError):
            load_match(self.factory, doc)
        self.assertEqual(self.count("events"), 0)
        self.assertEqual(self.count("ingestion_runs"), 0)
        self.assertEqual(self.count("teams"), 0)

    def test_shared_records_reused_across_matches(self):
        load_match(self.factory, fixture())
        result = load_match(self.factory, fixture(8))
        self.assertEqual(result["counts"]["teams"]["existing"], 2)
        self.assertEqual(result["counts"]["players"]["existing"], 2)
        self.assertEqual(self.count("matches"), 2)
        self.assertEqual(self.count("events"), 6)

    def test_provenance_drift_detected(self):
        load_match(self.factory, fixture())
        runs = Base.metadata.tables["ingestion_runs"]
        with self.engine.begin() as conn:
            conn.execute(runs.update().values(provenance={"sources": {}, "snapshot_fingerprint": "wrong"}))
        with self.assertRaises(LoadError):
            load_match(self.factory, fixture())

    def test_existing_data_drift_detected(self):
        load_match(self.factory, fixture())
        events = Base.metadata.tables["events"]
        with self.engine.begin() as conn:
            conn.execute(events.update().where(events.c.event_index == 1).values(elapsed_ms=2000))
        with self.assertRaises(LoadError):
            load_match(self.factory, fixture())

    def test_partial_match_refused(self):
        load_match(self.factory, fixture())
        runs = Base.metadata.tables["ingestion_runs"]
        # Remove only the synthetic test marker from this disposable database.
        with self.engine.begin() as conn:
            conn.execute(runs.delete())
        with self.assertRaises(LoadError):
            load_match(self.factory, fixture())
        self.assertEqual(self.count("events"), 3)


if __name__ == "__main__":
    unittest.main()
