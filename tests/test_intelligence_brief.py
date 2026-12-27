"""Read-only brief assembly and API checks against the three imported matches."""
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool
from sqlalchemy.orm import sessionmaker

from backend.tactiq_api.app import create_app
from backend.tactiq_api import brief_service
from backend.tactiq_api.analytics_service import load_snapshot
from backend.tactiq_analytics.team import calculate_team_metrics
from backend.tactiq_analytics.passing import calculate_passing_analytics
from backend.tactiq_db.models import Base
from backend.tactiq_db.loader import load_match
from pathlib import Path
import json

ROOT = Path(__file__).resolve().parents[1] / "data" / "processed"
IDS = (3869685, 3869519, 8658)


class BriefTests(unittest.TestCase):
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

    def test_real_matches_reconcile_and_provenance(self):
        for mid in IDS:
            with self.subTest(match=mid), self.factory() as session:
                doc, source = load_snapshot(session, mid)
                team = calculate_team_metrics(doc, events_complete=True)["teams"]
                passing = calculate_passing_analytics(doc, events_complete=True)["teams"]
                report = brief_service.assemble(session, mid)
                sections = {s["id"]:s for s in report["sections"]}
                self.assertEqual(report["match"]["match_id"], mid)
                self.assertEqual(report["source"]["snapshot_fingerprint"], source["snapshot_fingerprint"])
                self.assertEqual(set(sections), set(brief_service.SECTION_IDS))
                by_team = {r["team_id"]:r for r in team}
                order = (doc["match"]["home_team_id"], doc["match"]["away_team_id"])
                rows = dict((r[0],r[1:]) for r in sections["statistics"]["tables"][0]["rows"])
                for label, key, digits, suffix in (("Goals","goals_scored",0,""),("Shots","shots",0,""),
                        ("xG","xg",2,""),("Non-penalty xG","non_penalty_xg",2,""),
                        ("Pass completion","pass_completion_pct",1,"%")):
                    self.assertEqual(rows[label], [brief_service.display(by_team[t][key],digits,suffix) for t in order])
                p = {r["team_id"]:r["metrics"] for r in passing}
                pr = dict((r[0],r[1:]) for r in sections["passing"]["tables"][0]["rows"])
                self.assertEqual(pr["Progressive passes"], [brief_service.display(p[t]["progressive_passes"]) for t in order])
                ids = [i["insight_id"] for i in sections["findings"]["insights"]]
                self.assertEqual(len(ids), len(set(ids)))
                self.assertTrue(all(i["match_id"] == mid and i["evidence"] for i in sections["findings"]["insights"]))
                self.assertTrue(all(i["insight_id"] in ids for i in sections["ai"]["insights"]))

    def test_section_filter_and_validation(self):
        url = "/api/v1/matches/3869685/intelligence-brief"
        with patch("backend.tactiq_explanations.service.configured_provider", side_effect=AssertionError("No AI on GET")):
            response = self.client.get(url, params=[("section","statistics"),("section","methodology")])
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual([s["id"] for s in response.json()["sections"]], ["statistics","methodology"])
        self.assertEqual(self.client.get(url + "?section=invalid").status_code, 422)
        self.assertEqual(self.client.get("/api/v1/matches/999999999/intelligence-brief").status_code, 404)
        self.assertEqual(self.client.get("/api/v1/matches/0/intelligence-brief").status_code, 422)

    def test_missing_source_does_not_fabricate_metrics(self):
        with self.factory() as session:
            doc, _ = load_snapshot(session, IDS[0])
            with patch("backend.tactiq_api.brief_service.load_snapshot", return_value=(doc, None)):
                report = brief_service.assemble(session, IDS[0])
        sections = {s["id"]:s for s in report["sections"]}
        self.assertIsNone(report["source"])
        self.assertEqual(sections["findings"]["insights"], [])
        self.assertEqual(sections["ai"]["insights"], [])
        stats = dict((r[0],r[1:]) for r in sections["statistics"]["tables"][0]["rows"])
        self.assertEqual(stats["xG"], ["Unavailable","Unavailable"])
        self.assertEqual(stats["Pass completion"], ["Unavailable","Unavailable"])
