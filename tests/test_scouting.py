"""Cross-match scouting checks using isolated SQLite and real StatsBomb snapshots."""
import copy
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
from backend.tactiq_api.scouting_service import analyze, ScoutingInputError
from backend.tactiq_api.team_service import performance
from backend.tactiq_api.analytics_service import load_snapshot
from backend.tactiq_analytics.cross_match import aggregate
from backend.tactiq_analytics.scouting_trends import detect, TrendThresholds

ROOT = Path(__file__).resolve().parents[1] / "data" / "processed"
IDS = (3869685, 3869519, 8658)


class ScoutingTests(unittest.TestCase):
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

    @classmethod
    def tearDownClass(cls):
        cls.client.__exit__(None, None, None)
        cls.engine.dispose()

    def test_real_team_totals_and_evidence(self):
        with self.factory() as session:
            for tid, mids in ((779, (3869685,3869519)), (771, (3869685,8658))):
                report = analyze(session, tid)
                self.assertEqual({r["match_id"] for r in report["matches"]}, set(mids))
                self.assertEqual(report["selected_matches"], 2)
                self.assertTrue(all(r["snapshot_fingerprint"] for r in report["matches"]))
                for key in ("goals_scored", "shots", "xg", "tackles", "interceptions"):
                    expected = []
                    for mid in mids:
                        doc, source = load_snapshot(session, mid)
                        expected.append(performance(session, tid, doc["match"], snapshot_source=(doc,source))["metrics"][key])
                    self.assertAlmostEqual(report["metrics"][key]["total"], sum(expected))
                    self.assertAlmostEqual(report["metrics"][key]["per_match"], sum(expected)/2)
                for finding in report["findings"]:
                    self.assertEqual(finding["team_id"], tid)
                    self.assertGreaterEqual(finding["sample_size"], 2)
                    self.assertTrue({e["match_id"] for e in finding["evidence"]} <= set(mids))
                    self.assertTrue(all(e["snapshot_fingerprint"] for e in finding["evidence"]))
            croatia = analyze(session, next(r["opponent_id"] for r in analyze(session,779)["matches"] if r["match_id"] == 3869519))
            self.assertEqual(croatia["selected_matches"], 2)
            self.assertTrue(any("Multiple competition" in w for w in croatia["warnings"]))

    def test_selection_and_api_validation(self):
        url = "/api/v1/teams/779/scouting"
        response = self.client.get(url, params={"match_id":3869685})
        self.assertEqual(response.status_code, 200, response.text)
        data = response.json()
        self.assertEqual(data["selected_matches"], 1)
        self.assertEqual(data["findings"], [])
        self.assertIn({"match_id":3869519,"reason":"Not selected"}, data["exclusions"])
        for query in ("?match_id=8658", "?match_id=3869685&match_id=3869685", "?side=invalid",
                      "?min_matches=1", "?recurrence=0.5", "?low_shots=15&high_shots=10"):
            self.assertEqual(self.client.get(url + query).status_code, 422)
        self.assertEqual(self.client.get("/api/v1/teams/999999999/scouting").status_code, 404)
        page = self.client.get("/api/v1/teams/779/scouting-matches?limit=1&offset=1").json()
        self.assertEqual((page["total"],len(page["items"])), (2,1))
        filtered = self.client.get(url + "?competition_id=43&season_id=106&side=away").json()
        self.assertTrue(all(r["side"] == "away" for r in filtered["matches"]))

    def test_missing_and_partial_metrics_remain_unavailable(self):
        rows = [{"metrics":{"shots":4,"xg":1.2,"completed_passes":3,"incomplete_passes":1}},
                {"metrics":{"shots":6,"xg":None,"completed_passes":None,"incomplete_passes":0}}]
        result = aggregate(rows)
        self.assertEqual(result["metrics"]["shots"]["per_match"], 5)
        self.assertIsNone(result["metrics"]["xg"]["total"])
        self.assertEqual(result["metrics"]["xg"]["eligible_matches"], 1)
        self.assertIsNone(result["derived"]["pass_completion_pct"])
        self.assertIsNone(result["variability"]["xg"])
        with self.factory() as session:
            report = analyze(session,779)
        self.assertIsNone(report["metrics"]["progressive_passes"]["total"])
        self.assertIsNotNone(report["fingerprint"]["progression_identified"]["total"])
        self.assertIsNone(report["fingerprint"]["progression"]["total"])

    def test_thresholds_and_no_single_match_patterns(self):
        with self.assertRaises(ValueError):
            TrendThresholds(min_matches=1)
        with self.factory() as session:
            report = analyze(session,779)
        self.assertEqual(detect(779, report["matches"][:1]), [])
        strict = detect(779, report["matches"], TrendThresholds(min_matches=3))
        self.assertEqual(strict, [])
        for finding in report["findings"]:
            self.assertEqual(len(finding["evidence"]), finding["sample_size"])
