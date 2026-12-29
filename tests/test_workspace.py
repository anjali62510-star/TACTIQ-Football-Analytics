"""Isolated product discovery API tests."""
from pathlib import Path
import tempfile
import unittest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from backend.tactiq_api.app import create_app
from backend.tactiq_db.models import Base
from backend.tactiq_db.loader import load_match
from test_loader import fixture


class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        @event.listens_for(self.engine, "connect")
        def fk(conn, _):
            conn.execute("PRAGMA foreign_keys=ON")
        Base.metadata.create_all(self.engine)
        self.factory = sessionmaker(bind=self.engine)
        self.app = create_app(self.factory)
        self.app.state.quality_database = Path(self.temp.name) / "quality.sqlite3"
        self.client = TestClient(self.app)
        self.base = "/api/v1/workspace"

    def tearDown(self):
        self.client.close()
        self.engine.dispose()
        self.temp.cleanup()

    def test_empty_dashboard_and_search(self):
        data = self.client.get(self.base + "/dashboard").json()
        self.assertEqual(data["counts"]["matches"], 0)
        self.assertEqual(data["recent_matches"], [])
        self.assertIsNone(data["quality"])
        self.assertTrue(all(not g["items"] for g in self.client.get(self.base + "/search?q=xx").json()["groups"]))

    def test_scoped_dashboard(self):
        load_match(self.factory, fixture())
        data = self.client.get(self.base + "/dashboard?competition_id=43&season_id=106").json()
        self.assertEqual(data["counts"], {"matches":1,"teams":2,"players":2,
            "matches_with_events":1,"matches_with_provenance":1})
        self.assertEqual(data["recent_matches"][0]["match_id"], 7)
        self.assertEqual(data["catalog"][0]["season_id"], 106)
        self.assertEqual(self.client.get(self.base + "/dashboard?competition_id=999").status_code, 404)
        self.assertEqual(self.client.get(self.base + "/dashboard?season_id=0").status_code, 422)

    def test_search_entity_types_and_literal_wildcards(self):
        doc = fixture()
        doc["teams"][0]["name"] = "Alpha"
        load_match(self.factory, doc)
        for kind, q, href in (("competition","Comp","#competition-intelligence?competition=43"),
                              ("team","Alpha","#team/1"), ("player","One","#player/10"),
                              ("match","Alpha","#match/7")):
            data = self.client.get(self.base + "/search", params={"q":q,"kind":kind}).json()
            self.assertEqual(data["groups"][0]["items"][0]["href"], href)
        for q in ("%%", "__", "no such entity"):
            self.assertTrue(all(not g["items"] for g in self.client.get(self.base + "/search", params={"q":q}).json()["groups"]))

    def test_search_pagination_and_match_context(self):
        load_match(self.factory, fixture())
        result = self.client.get(self.base + "/search?q=Competition&limit=1").json()
        self.assertEqual([g["type"] for g in result["groups"]], ["competition","team","player","match"])
        self.assertIn("Competition", result["groups"][-1]["items"][0]["detail"])
        self.assertEqual(self.client.get(self.base + "/search?q=xx&limit=21").status_code, 422)
        self.assertEqual(self.client.get(self.base + "/search?q=%20%20").status_code, 422)


if __name__ == "__main__":
    unittest.main()
