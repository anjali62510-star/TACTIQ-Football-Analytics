"""Opposition analysis over isolated copies of the three source snapshots."""
import json
from pathlib import Path
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from backend.tactiq_db.models import Base
from backend.tactiq_db.loader import load_match
from backend.tactiq_api.app import create_app
from backend.tactiq_api.opposition_service import analyze
from backend.tactiq_analytics.opposition import preparation_metrics
from backend.tactiq_explanations.contracts import ExplanationError

ROOT = Path(__file__).resolve().parents[1] / "data" / "processed"
IDS = (3869685, 3869519, 8658)


class OppositionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        paths = [ROOT / str(mid) / "canonical-v2.json" for mid in IDS]
        if not all(p.exists() for p in paths):
            raise unittest.SkipTest("Local canonical snapshots required")
        cls.engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        Base.metadata.create_all(cls.engine)
        cls.factory = sessionmaker(bind=cls.engine)
        for p in paths:
            load_match(cls.factory, json.loads(p.read_text(encoding="utf-8-sig")))
        cls.client = TestClient(create_app(cls.factory))
        cls.client.__enter__()
        with cls.factory() as session:
            cls.report = analyze(session, 779)
        cls.obs = cls.report["match_observations"]

    @classmethod
    def tearDownClass(cls):
        cls.client.__exit__(None, None, None)
        cls.engine.dispose()

    def test_metrics_and_evidence(self):
        r = self.report
        self.assertEqual(r["available_matches"], 2)
        self.assertEqual({m["match_id"] for m in r["scouting"]["matches"]}, set(IDS[:2]))
        self.assertEqual(r["scouting"]["metrics"]["shots"]["total"], 29)
        self.assertAlmostEqual(r["scouting"]["metrics"]["xg"]["total"], 4.622669198)
        self.assertEqual(sum(v for v in r["preparation"]["defensive_distribution"].values() if v is not None),
                         sum(r["scouting"]["metrics"][k]["total"] for k in r["preparation"]["defensive_distribution"]))
        # Legacy snapshots lack parsed-source reconciliation.
        self.assertEqual(r["contributors"], [])
        for p in r["contributors"]:
            self.assertTrue(set(p["match_ids"]) <= set(IDS[:2]))
            self.assertTrue(p["reasons"])
        for i in self.obs:
            self.assertEqual(i["team_id"], 779)
            self.assertIn(i["match_id"], IDS[:2])
            self.assertTrue(i["evidence"])
            self.assertTrue(i["snapshot_fingerprint"])

    def test_selection_validation(self):
        for query in ("?match_id=8658", "?match_id=3869685&match_id=3869685", "?side=bad",
                      "?competition_id=999999", "?match_id=0"):
            response = self.client.get("/api/v1/opposition/779" + query)
            self.assertEqual(response.status_code, 422, response.text)
        self.assertEqual(self.client.get("/api/v1/opposition/779?side=away&match_id=3869519").status_code, 422)
        with self.factory() as session:
            for team, expected in ((771, {3869685, 8658}), (785, {3869519, 8658})):
                r = analyze(session, team)
                self.assertEqual({m["match_id"] for m in r["scouting"]["matches"]}, expected)
                self.assertTrue(any("Multiple competition" in w for w in r["scouting"]["warnings"]))

    def test_missing_and_single_sample(self):
        import copy
        r = copy.deepcopy(self.report["scouting"])
        r["metrics"]["shots"]["total"] = None
        self.assertIsNone(preparation_metrics(r)["shot_conversion_pct"])
        with self.factory() as session:
            one = analyze(session, 779, match_ids=[3869685])
        self.assertEqual(one["scouting"]["findings"], [])
        self.assertIsNone(one["preparation"]["venues"]["away"])

    def test_preparation_brief(self):
        response = self.client.get("/api/v1/opposition/779/brief?match_id=3869685")
        self.assertEqual(response.status_code, 200, response.text)
        brief = response.json()
        self.assertIn("Match Preparation Brief", brief["title"])
        self.assertEqual({s["id"] for s in brief["sections"]},
                         {"summary", "attacking", "passing", "defensive", "players", "findings", "methodology"})
        self.assertEqual(self.client.get("/api/v1/opposition/779/brief?match_id=8658").status_code, 422)

    def test_api_and_ai_unavailable(self):
        response = self.client.get("/api/v1/opposition/779?match_id=3869685")
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["scouting"]["selected_matches"], 1)
        if self.obs:
            i = self.obs[0]
            with patch("backend.tactiq_explanations.service.configured_provider",
                       side_effect=ExplanationError(503, "ai_unavailable", "AI unavailable.")):
                result = self.client.post(f"/api/v1/matches/{i['match_id']}/insights/{i['insight_id']}/explanation")
            self.assertEqual(result.status_code, 503)
            self.assertTrue(self.report["scouting"]["metrics"]["shots"]["total"])
