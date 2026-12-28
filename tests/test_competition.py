"""Competition analytics and API checks using isolated StatsBomb snapshots."""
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
from backend.tactiq_api import competition_service as service
from backend.tactiq_analytics import competition

ROOT = Path(__file__).resolve().parents[1] / "data" / "processed"
IDS = (3869685, 3869519, 8658)


class CompetitionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        paths = [ROOT / str(mid) / "canonical-v2.json" for mid in IDS]
        if not all(p.exists() for p in paths):
            raise unittest.SkipTest("Local canonical snapshots required")
        cls.engine = create_engine("sqlite://",connect_args={"check_same_thread":False},poolclass=StaticPool)
        Base.metadata.create_all(cls.engine)
        cls.factory = sessionmaker(bind=cls.engine)
        for path in paths:
            load_match(cls.factory,json.loads(path.read_text(encoding="utf-8-sig")))
        cls.client = TestClient(create_app(cls.factory))
        cls.client.__enter__()
        with cls.factory() as session:
            cls.facts = service.facts(session,43)

    @classmethod
    def tearDownClass(cls):
        cls.client.__exit__(None,None,None)
        cls.engine.dispose()

    def test_real_aggregate_and_trends(self):
        overview = competition.overview(self.facts)
        self.assertEqual((overview["matches"],overview["teams"]),(3,3))
        self.assertEqual(overview["metrics"]["goals_scored"]["total"],15)
        self.assertEqual(overview["metrics"]["shots"]["total"],74)
        self.assertAlmostEqual(overview["metrics"]["xg"]["total"],9.883592086)
        trend = competition.trends(self.facts)
        self.assertEqual({r["match_id"] for r in trend["matches"]},set(IDS))
        for measure in trend["measures"]:
            self.assertEqual(measure["selected_matches"],3)
            self.assertEqual({r["match_id"] for r in measure["evidence"]},set(IDS))
        self.assertEqual(sum(overview["outcomes"].values()),3)

    def test_missing_values_and_empty(self):
        import copy
        facts = copy.deepcopy(self.facts)
        facts[0]["metrics"]["xg"] = None
        result = competition.overview(facts)
        self.assertIsNone(result["metrics"]["xg"]["total"])
        self.assertEqual(result["metrics"]["xg"]["eligible_matches"],2)
        self.assertIsNone(next(m for m in competition.trends(facts)["measures"] if m["metric"]=="xg")["value"])
        self.assertIsNone(competition.overview([])["metrics"]["goals_scored"]["total"])

    def test_discovery_and_pagination(self):
        base = "/api/v1/competition-intelligence"
        page = self.client.get(base+"?q=World&limit=1").json()
        self.assertEqual(page["total"],1)
        self.assertEqual({s["season_id"]:s["matches"] for s in page["items"][0]["seasons"]},{3:1,106:2})
        matches = self.client.get(base+"/43/matches?season_id=106&limit=1&offset=1").json()
        self.assertEqual((matches["total"],len(matches["items"])),(2,1))
        self.assertTrue(matches["items"][0]["has_events"])
        self.assertEqual(self.client.get(base+"/43/matches?season_id=999999").status_code,422)
        self.assertEqual(self.client.get(base+"/999999").status_code,404)
        self.assertEqual(self.client.get(base+"?limit=0").status_code,422)

    def test_api_overview_and_leaderboards(self):
        base = "/api/v1/competition-intelligence/43"
        response = self.client.get(base+"?season_id=106")
        self.assertEqual(response.status_code,200,response.text)
        data = response.json()
        self.assertEqual(data["matches"],2)
        self.assertTrue(any("completeness" in w for w in data["warnings"]))
        teams = self.client.get(base+"/leaderboards?kind=team&sort=goals_scored&order=desc").json()
        values = [r["metrics"]["goals_scored"] for r in teams["items"]]
        self.assertEqual(values,sorted(values,reverse=True))
        with self.factory() as session:
            rows = service.leaderboards_for_scope(session,43,106,"player")
            filtered = service.leaderboard_page(rows,"player",sort="goals",min_appearances=2,limit=3)
            self.assertTrue(all(r["appearances"] >= 2 for r in filtered["items"]))
        self.assertEqual(self.client.get(base+"/leaderboards?sort=quality").status_code,422)
        self.assertEqual(self.client.get(base+"/leaderboards?kind=bad").status_code,422)
        self.assertEqual(self.client.get(base+"/trends?season_id=3").status_code,200)
