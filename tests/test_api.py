"""Core API tests using an isolated SQLite database."""
import importlib.util
import json
from pathlib import Path
import unittest
from unittest.mock import patch

HAS_API = all(importlib.util.find_spec(name) for name in ("fastapi", "httpx", "sqlalchemy"))

if HAS_API:
    from fastapi.testclient import TestClient
    from sqlalchemy import create_engine, event
    from sqlalchemy.exc import OperationalError
    from sqlalchemy.orm import Session, sessionmaker
    from sqlalchemy.pool import StaticPool

    from backend.tactiq_api.app import create_app
    from backend.tactiq_api.dependencies import DatabaseUnavailable
    from backend.tactiq_db.loader import load_match
    from backend.tactiq_db.models import Base
    from test_loader import fixture


@unittest.skipUnless(HAS_API, "Install requirements-api.txt for API tests")
class ApiTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)

        @event.listens_for(self.engine, "connect")
        def foreign_keys(connection, _):
            connection.execute("PRAGMA foreign_keys=ON")

        Base.metadata.create_all(self.engine)
        self.closed = []
        closed = self.closed

        class TrackedSession(Session):
            def close(self):
                closed.append(True)
                super().close()

        self.factory = sessionmaker(bind=self.engine, class_=TrackedSession)
        self.client = TestClient(create_app(self.factory), raise_server_exceptions=False)

    def tearDown(self):
        self.client.close()
        self.engine.dispose()

    def seed(self):
        load_match(self.factory, fixture())
        self.closed.clear()

    def test_health_openapi_and_methodology(self):
        self.assertEqual(self.client.get("/api/v1/health").json()["status"], "ok")
        self.assertEqual(self.client.get("/api/v1/methodology").status_code, 200)
        self.assertTrue(self.client.get("/api/v1/methodology").json()["metrics"])
        self.assertIn("/api/v1/matches", self.client.get("/openapi.json").json()["paths"])
        self.assertEqual(self.closed, [])

    def test_empty_and_missing_resources(self):
        self.assertEqual(self.client.get("/api/v1/competitions").json()["total"], 0)
        self.assertEqual(self.client.get("/api/v1/matches").json()["items"], [])
        for path in ("/competitions/43/seasons", "/matches/7", "/matches/7/events",
                     "/matches/7/metrics", "/matches/7/shots", "/matches/7/passing-network",
                     "/matches/7/timeline"):
            with self.subTest(path=path):
                r = self.client.get("/api/v1" + path)
                self.assertEqual(r.status_code, 404)
                self.assertEqual(r.json()["error"]["code"], "not_found")

    def test_catalog_pagination_and_filters(self):
        self.seed()
        load_match(self.factory, fixture(8))
        r = self.client.get("/api/v1/competitions?limit=1").json()
        self.assertEqual((r["total"], len(r["items"])), (1, 1))
        self.assertEqual(self.client.get("/api/v1/competitions/43/seasons").json()["total"], 1)
        r = self.client.get("/api/v1/matches?competition_id=43&season_id=106&team_id=1&limit=1&offset=1").json()
        self.assertEqual((r["total"], r["items"][0]["match_id"]), (2, 7))
        self.assertEqual(self.client.get("/api/v1/matches?team_id=999").json()["total"], 0)
        self.assertEqual(self.client.get("/api/v1/matches?date=2020-01-01").json()["total"], 0)
        self.assertEqual(self.client.get("/api/v1/matches/7").json()["match_id"], 7)

    def test_events_analytics_and_timeline(self):
        self.seed()
        r = self.client.get("/api/v1/matches/7/events?event_type=Pass&team_id=1&player_id=10&period=1").json()
        self.assertEqual(r["total"], 1)
        self.assertEqual(r["items"][0]["event_type_name"], "Pass")
        self.assertEqual(self.client.get("/api/v1/matches/7/events?limit=1&offset=1").json()["total"], 3)
        metrics = self.client.get("/api/v1/matches/7/metrics")
        self.assertEqual(metrics.status_code, 200, metrics.text)
        self.assertEqual(metrics.json()["source"]["canonical_version"], "2")
        self.assertEqual(metrics.json()["team"]["teams"][0]["passes_attempted"], 1)
        shots = self.client.get("/api/v1/matches/7/shots")
        self.assertEqual(shots.status_code, 200, shots.text)
        self.assertEqual(len(shots.json()["map"]["records"]), 1)
        network = self.client.get("/api/v1/matches/7/passing-network?limit=1")
        self.assertEqual(network.status_code, 200, network.text)
        self.assertEqual(network.json()["edges"]["total"], 1)
        self.assertEqual(network.json()["edges"]["items"][0]["source_player_id"], 10)
        timeline = self.client.get("/api/v1/matches/7/timeline")
        self.assertEqual(timeline.status_code, 200, timeline.text)
        self.assertEqual(timeline.json()["items"][1]["event_type"], "Substitution")

    def test_real_snapshot_analytics_adapter(self):
        path = Path(__file__).resolve().parents[1] / "data" / "processed" / "3869685" / "canonical-v2.json"
        if not path.is_file():
            self.skipTest("Local canonical snapshot not present")
        from backend.tactiq_analytics.team import calculate_team_metrics
        from backend.tactiq_analytics.shots import calculate_shot_analytics
        doc = json.loads(path.read_text(encoding="utf-8-sig"))
        load_match(self.factory, doc)
        result = self.client.get("/api/v1/matches/3869685/metrics")
        self.assertEqual(result.status_code, 200, result.text[:500])
        self.assertEqual(result.json()["team"], calculate_team_metrics(doc, events_complete=True))
        self.assertEqual(result.json()["shots"]["match"],
                         calculate_shot_analytics(doc, events_complete=True)["match"])
        self.assertEqual(self.client.get("/api/v1/matches/3869685/timeline?limit=1").status_code, 200)

    def test_validation_and_session_cleanup(self):
        self.seed()
        for path in ("/matches?limit=0", "/matches?offset=-1", "/matches?date=bad",
                     "/matches/7/events?period=6", "/matches/nope"):
            r = self.client.get("/api/v1" + path)
            self.assertEqual(r.status_code, 422)
            self.assertEqual(r.json()["error"]["code"], "validation_error")
        self.closed.clear()
        self.client.get("/api/v1/matches/7")
        self.client.get("/api/v1/matches/999")
        self.assertEqual(len(self.closed), 2)

    def test_database_unavailable(self):
        with patch("backend.tactiq_api.dependencies.default_session_factory", side_effect=DatabaseUnavailable()):
            with TestClient(create_app(), raise_server_exceptions=False) as client:
                self.assertEqual(client.get("/api/v1/health").status_code, 200)
                r = client.get("/api/v1/matches")
                self.assertEqual(r.status_code, 503)
                self.assertEqual(r.json()["error"]["code"], "database_unavailable")
        with patch("backend.tactiq_api.read_service.matches", side_effect=OperationalError("", {}, Exception())):
            self.assertEqual(self.client.get("/api/v1/matches").status_code, 503)

    def test_page_boundaries_and_invalid_parameters(self):
        self.seed()
        for suffix, total, size in (("/competitions", 1, 1), ("/matches", 1, 1),
                                    ("/matches/7/events", 3, 3), ("/matches/7/timeline", 2, 2)):
            with self.subTest(path=suffix):
                first = self.client.get("/api/v1" + suffix + "?limit=1").json()
                last = self.client.get("/api/v1" + suffix + f"?limit=1&offset={total-1}").json()
                beyond = self.client.get("/api/v1" + suffix + f"?limit=1&offset={total}").json()
                self.assertEqual((first["total"], first["limit"], first["offset"]), (total, 1, 0))
                self.assertEqual(len(last["items"]), 1)
                self.assertEqual(beyond["items"], [])
        for query in ("limit=201", "limit=-1", "offset=-1", "limit=abc", "date=2022-02-30"):
            with self.subTest(query=query):
                response = self.client.get("/api/v1/matches?" + query)
                self.assertEqual(response.status_code, 422)
                self.assertEqual(response.json()["error"]["code"], "validation_error")
        self.assertEqual(self.client.get("/api/v1/matches?competition_id=999999").json()["total"], 0)
        self.assertEqual(self.client.get("/api/v1/competitions/999999/seasons").status_code, 404)
        self.assertEqual(self.client.get("/api/v1/matches/7/events?period=0").status_code, 422)

    def test_missing_shot_values_and_unexpected_error(self):
        doc = fixture()
        doc["shots"][0]["xg"] = None
        load_match(self.factory, doc)
        response = self.client.get("/api/v1/matches/7/shots")
        self.assertEqual(response.status_code, 200)
        shot = response.json()["map"]["records"][0]
        self.assertIsNone(shot["xg"])
        self.assertIsNone(shot["location"])
        with patch("backend.tactiq_api.read_service.matches", side_effect=ValueError("failure")):
            response = self.client.get("/api/v1/matches")
        self.assertEqual(response.status_code, 500)
        self.assertEqual(response.json()["error"]["code"], "internal_error")
