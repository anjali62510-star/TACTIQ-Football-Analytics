"""Player scouting contracts and real StatsBomb reconciliation."""
import json
from pathlib import Path
import unittest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from backend.tactiq_db.models import Base
from backend.tactiq_db.loader import load_match
from backend.tactiq_api.app import create_app
from backend.tactiq_api.player_scouting_service import report, directory, ScoutingFilterError
from backend.tactiq_analytics.player_scouting import summarize
from backend.tactiq_api.player_service import aggregate

ROOT = Path(__file__).resolve().parents[1] / "data" / "processed"
IDS = (3869685, 3869519, 8658)


class ScoutingAnalyticsTests(unittest.TestCase):
    def test_strict_coverage_and_variability(self):
        def row(mid, goals, progressive, started=True):
            return dict(match_id=mid, started=started, substituted_on=False, substituted_off=False,
                        playing_seconds=60, metrics=dict(goals=goals, progressive_passes=progressive))
        result = summarize([row(1, 1, None), row(2, 3, 2)])
        self.assertEqual(result["metrics"]["goals"]["per_appearance"], 2)
        self.assertEqual(result["consistency"]["goals"]["population_sd"], 1)
        self.assertIsNone(result["metrics"]["progressive_passes"]["total"])
        self.assertEqual(result["metrics"]["progressive_passes"]["eligible_matches"], 1)
        self.assertIsNone(result["consistency"]["progressive_passes"])
        with self.assertRaises(ValueError):
            summarize([row(1, 0, 0), row(1, 0, 0)])
        unknown = summarize([row(1, 1, 0), row(2, 0, 0, None)])
        self.assertIsNone(unknown["metrics"]["goals"]["total"])


class PlayerScoutingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        paths = [ROOT / str(mid) / "canonical-v2.json" for mid in IDS]
        if not all(p.exists() for p in paths):
            raise unittest.SkipTest("Local canonical snapshots required")
        cls.engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        Base.metadata.create_all(cls.engine)
        cls.factory = sessionmaker(bind=cls.engine)
        for path in paths:
            load_match(cls.factory, json.loads(path.read_text(encoding="utf-8-sig")))
        cls.client = TestClient(create_app(cls.factory))
        cls.client.__enter__()
        cls.directory = directory
        from backend.tactiq_api.player_scouting_service import match_rows
        with cls.factory() as session:
            cls.rows = match_rows(session, IDS)
        cls.pid = next(pid for pid, rows in cls.rows.items() if len(rows) == 2 and
                       all(r["started"] for r in rows))

    @classmethod
    def tearDownClass(cls):
        cls.client.__exit__(None, None, None)
        cls.engine.dispose()

    def test_reconcile_real_matches(self):
        with self.factory() as session:
            result = report(session, self.pid)
            previous = aggregate(session, self.pid)
        self.assertEqual(result["participation"]["appearances"], previous["participation"]["appearances"])
        for field in ("goals", "assists", "shots", "xg", "passes_attempted", "tackles", "progressive_passes"):
            self.assertEqual(result["metrics"][field]["total"], previous["metrics"][field], field)
        self.assertTrue(all(r["snapshot_fingerprint"] for r in result["matches"]))
        self.assertEqual({r["match_id"] for rows in self.rows.values() for r in rows}, set(IDS))
        for pid, rows in self.rows.items():
            self.assertEqual(len(rows), len({r["match_id"] for r in rows}))

    def test_default_directory_excludes_unconfirmed_players(self):
        with self.factory() as session:
            page = directory(session, limit=100, offset=0, team_id=779)
            self.assertTrue(page["items"])
            self.assertTrue(all(p["participation"]["confirmed_appearances"] >= 1 for p in page["items"]))

    def test_filters_sort_and_pagination(self):
        with self.factory() as session:
            page = directory(session, limit=3, offset=0, team_id=779, min_appearances=2, sort="goals", order="desc")
            self.assertGreater(page["total"], 0)
            self.assertEqual(len(page["items"]), 3)
            self.assertTrue(all([t["team_id"] for t in p["teams"]] == [779] for p in page["items"]))
            self.assertTrue(all(p["participation"]["confirmed_appearances"] >= 2 for p in page["items"]))
            # Legacy snapshots have no parsed-source reconciliation metadata.
            self.assertTrue(all(not p["ranking_eligible"] for p in page["items"]))
            self.assertTrue(all(p["source_coverage"]["unknown_matches"] for p in page["items"]))
            with self.assertRaises(ScoutingFilterError):
                directory(session, limit=1, offset=0, sort="quality")
            with self.assertRaises(ScoutingFilterError):
                report(session, self.pid, match_ids=[IDS[0], IDS[0]])

    def test_api_and_evidence(self):
        base = "/api/v1/player-scouting/" + str(self.pid)
        response = self.client.get(base)
        self.assertEqual(response.status_code, 200, response.text)
        data = response.json()
        self.assertEqual(data["player_id"], self.pid)
        for finding in data["findings"]:
            self.assertGreaterEqual(finding["eligible_matches"], 2)
            self.assertTrue({e["match_id"] for e in finding["evidence"]} <=
                            {r["match_id"] for r in data["matches"]})
        history = self.client.get(base + "/matches?limit=1").json()
        self.assertEqual(len(history["items"]), 1)
        self.assertEqual(history["total"], len(data["matches"]))
        self.assertEqual(self.client.get(base + "/evidence").status_code, 200)
        for query in ("?sort=quality", "?team_id=999999999", "?limit=0", "?position=unknown",
                      "?min_appearances=-1", "?order=bad"):
            self.assertEqual(self.client.get("/api/v1/player-scouting" + query).status_code, 422, query)
        self.assertEqual(self.client.get("/api/v1/player-scouting/999999999").status_code, 404)
        self.assertEqual(self.client.get(base + "?match_id=999999999").status_code, 422)
