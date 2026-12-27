"""Reconcile the HTTP API against local canonical StatsBomb snapshots."""
import importlib.util
import json
from pathlib import Path
import unittest

HAS_API = all(importlib.util.find_spec(name) for name in ("fastapi", "httpx", "sqlalchemy", "alembic"))
ROOT = Path(__file__).resolve().parents[1] / "data" / "processed"
MATCH_IDS = (3869519, 3869685, 8658)

if HAS_API:
    from fastapi.testclient import TestClient
    from sqlalchemy import create_engine, event
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.pool import StaticPool
    from backend.tactiq_api.app import create_app
    from backend.tactiq_db.loader import load_match
    from backend.tactiq_db.models import Base
    from backend.tactiq_analytics.team import calculate_team_metrics
    from backend.tactiq_analytics.player import calculate_player_metrics
    from backend.tactiq_analytics.shots import calculate_shot_analytics
    from backend.tactiq_analytics.shot_map import build_shot_map
    from backend.tactiq_analytics.passing import calculate_passing_analytics
    from backend.tactiq_analytics.passing_network import build_passing_network


@unittest.skipUnless(HAS_API, "Install requirements-api.txt")
class RealApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        paths = [ROOT / str(mid) / "canonical-v2.json" for mid in MATCH_IDS]
        if not all(p.is_file() for p in paths):
            raise unittest.SkipTest("All three local canonical snapshots are required")
        cls.docs = [json.loads(p.read_text(encoding="utf-8-sig")) for p in paths]
        cls.engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)

        @event.listens_for(cls.engine, "connect")
        def foreign_keys(connection, _):
            connection.execute("PRAGMA foreign_keys=ON")

        Base.metadata.create_all(cls.engine)
        factory = sessionmaker(bind=cls.engine)
        for doc in cls.docs:
            load_match(factory, doc)
        cls.client = TestClient(create_app(factory), raise_server_exceptions=False)

    @classmethod
    def tearDownClass(cls):
        cls.client.close()
        cls.engine.dispose()

    def get(self, path):
        response = self.client.get("/api/v1" + path)
        self.assertEqual(response.status_code, 200, response.text[:500])
        return response.json()

    def test_catalog_and_source_events(self):
        for doc in self.docs:
            mid, match = doc["match"]["match_id"], doc["match"]
            with self.subTest(match=mid):
                detail = self.get(f"/matches/{mid}")
                self.assertEqual({k: detail[k] for k in match}, match)
                self.assertTrue(detail["home_team_name"] and detail["away_team_name"])
                seasons = self.get(f"/competitions/{match['competition_id']}/seasons")
                self.assertIn(match["season_id"], [s["season_id"] for s in seasons["items"]])
                page = self.get(f"/matches/{mid}/events?limit=200")
                self.assertEqual(page["total"], len(doc["events"]))
                self.assertEqual(page["items"], sorted(doc["events"], key=lambda e: (e["event_index"], e["event_id"]))[:200])
                last = self.get(f"/matches/{mid}/events?limit=1&offset={len(doc['events'])-1}")
                self.assertEqual(last["items"][0]["event_id"], doc["events"][-1]["event_id"])
                sample = next(e for e in doc["events"] if e["player_id"] and e["event_type_name"] == "Pass")
                filtered = self.get(f"/matches/{mid}/events?team_id={sample['team_id']}&player_id={sample['player_id']}&period={sample['period']}&event_type=Pass")
                expected = [e for e in doc["events"] if e["team_id"] == sample["team_id"] and
                            e["player_id"] == sample["player_id"] and e["period"] == sample["period"] and
                            e["event_type_name"] == "Pass"]
                self.assertEqual(filtered["total"], len(expected))
                self.assertEqual(self.get(f"/matches/{mid}/events?player_id=999999999")["items"], [])

    def test_analytics_match_existing_calculations(self):
        for doc in self.docs:
            mid = doc["match"]["match_id"]
            with self.subTest(match=mid):
                result = self.get(f"/matches/{mid}/metrics")
                self.assertEqual(result["source"]["snapshot_fingerprint"], doc["input_fingerprint"])
                for key, fn in (("team", calculate_team_metrics), ("player", calculate_player_metrics),
                                ("shots", calculate_shot_analytics), ("passing", calculate_passing_analytics)):
                    self.assertEqual(result[key], fn(doc, events_complete=True), key)
                shots = self.get(f"/matches/{mid}/shots")
                self.assertEqual(shots["analytics"], result["shots"])
                self.assertEqual(shots["map"], build_shot_map(doc, events_complete=True))
                network = self.get(f"/matches/{mid}/passing-network?limit=200")
                expected = build_passing_network(doc, events_complete=True)
                self.assertEqual(network["nodes"], expected["nodes"])
                self.assertEqual(network["teams"], expected["teams"])
                self.assertEqual(network["edges"]["total"], len(expected["edges"]))
                self.assertEqual(network["edges"]["items"], expected["edges"][:200])
                tail = self.get(f"/matches/{mid}/passing-network?limit=1&offset={max(0, len(expected['edges'])-1)}")
                self.assertEqual(tail["edges"]["items"], expected["edges"][-1:])
                for team in expected["teams"]:
                    edges = [e for e in expected["edges"] if e["team_id"] == team["team_id"]]
                    self.assertEqual(sum(e["completed_passes"] for e in edges), team["network_passes"])
                    self.assertEqual(team["completed_passes"], team["network_passes"] + sum(team["excluded"].values()))

    def test_timeline_order_and_references(self):
        for doc in self.docs:
            mid = doc["match"]["match_id"]
            with self.subTest(match=mid):
                page = self.get(f"/matches/{mid}/timeline?limit=200")
                self.assertEqual(len(page["items"]), min(page["total"], 200))
                events = {e["event_id"]: e for e in doc["events"]}
                indexes = [events[e["event_id"]]["event_index"] for e in page["items"]]
                self.assertEqual(indexes, sorted(indexes))
                for item in page["items"]:
                    source = events[item["event_id"]]
                    for key in ("period", "timestamp", "elapsed_ms", "team_id", "player_id"):
                        self.assertEqual(item[key], source[key])
                self.assertEqual(self.get(f"/matches/{mid}/timeline?offset={page['total']}&limit=1")["items"], [])

    def test_shot_selection_and_details(self):
        from backend.tactiq_analytics.shots import summarize
        for doc in self.docs:
            mid = doc["match"]["match_id"]
            with self.subTest(match=mid):
                base = self.get(f"/matches/{mid}/shots")
                players = {p["player_id"]: p["name"] for p in doc["players"]}
                for record in base["map"]["records"]:
                    self.assertEqual(record["player_name"], players.get(record["player_id"]))
                for side, category in (("home", "goal"), ("away", "saved"), ("home", "blocked")):
                    response = self.get(f"/matches/{mid}/shots?side={side}&category={category}")
                    records = [r for r in base["map"]["records"]
                               if r["side"] == side and r["category"] == category]
                    self.assertEqual(response["selection"]["metrics"], summarize(records, complete=True))
                    self.assertEqual(response["selection"]["side"], side)
                    self.assertEqual(response["selection"]["category"], category)
                    self.assertEqual(sum(t["metrics"]["shots"] for t in response["selection"]["teams"]), len(records))
        self.assertEqual(self.client.get("/api/v1/matches/8658/shots?category=invalid").status_code, 422)
        self.assertEqual(self.client.get("/api/v1/matches/8658/shots?side=invalid").status_code, 422)

    def test_passing_network_views_reconcile(self):
        for doc in self.docs:
            mid = doc["match"]["match_id"]
            with self.subTest(match=mid):
                passing = calculate_passing_analytics(doc, events_complete=True)
                base = self.get(f"/matches/{mid}/passing-network?limit=200")
                self.assertEqual(base["view"]["metrics"], passing["match"])
                for team in passing["teams"]:
                    tid = team["team_id"]
                    filtered = self.get(f"/matches/{mid}/passing-network?team_id={tid}&limit=200")
                    self.assertEqual(filtered["view"]["metrics"], team["metrics"])
                    self.assertTrue(all(n["team_id"] == tid for n in filtered["nodes"]))
                    self.assertTrue(all(e["team_id"] == tid for e in filtered["edges"]["items"]))
                    player = next(p for p in passing["players"] if p["team_id"] == tid and p["metrics"]["attempts"])
                    pid = player["player_id"]
                    selected = self.get(f"/matches/{mid}/passing-network?team_id={tid}&player_id={pid}&min_volume=5&limit=200")
                    edges = selected["edges"]["items"]
                    self.assertTrue(all(e["completed_passes"] >= 5 and pid in
                                        (e["source_player_id"], e["recipient_player_id"]) for e in edges))
                    self.assertEqual(selected["view"]["visible_completed"], sum(e["completed_passes"] for e in edges))
                    self.assertEqual(selected["view"]["visible_edges"], len(edges))
                    full = self.get(f"/matches/{mid}/passing-network?team_id={tid}&player_id={pid}")
                    detail = next(p for p in full["view"]["players"] if p["player_id"] == pid)
                    self.assertEqual(detail["passing"], player["metrics"])
        for query in ("min_volume=0", "team_id=999999999", "player_id=999999999"):
            self.assertEqual(self.client.get(f"/api/v1/matches/8658/passing-network?{query}").status_code, 422)

    def test_timeline_reconciles_all_source_incidents(self):
        kinds = {"Shot", "Own Goal For", "Substitution", "Foul Committed", "Bad Behaviour"}
        for doc in self.docs:
            mid = doc["match"]["match_id"]
            with self.subTest(match=mid):
                expected = sorted((e for e in doc["events"] if e["event_type_name"] in kinds),
                                  key=lambda e: (e["period"], e["elapsed_ms"], e["event_index"], e["event_id"]))
                items = []
                for offset in range(0, len(expected) + 1, 71):
                    page = self.get(f"/matches/{mid}/timeline?limit=71&offset={offset}")
                    self.assertEqual(page["total"], len(expected))
                    items.extend(page["items"])
                self.assertEqual([e["event_id"] for e in items], [e["event_id"] for e in expected])
                self.assertEqual(len({e["event_id"] for e in items}), len(items))
                for item, source in zip(items, expected):
                    for key in ("period", "timestamp", "elapsed_ms", "event_index", "team_id", "player_id"):
                        self.assertEqual(item[key], source[key])
                    if source["event_type_name"] == "Own Goal For":
                        self.assertEqual(item["category"], "own_goal")
                    if source["event_type_name"] == "Substitution":
                        self.assertEqual(item["category"], "substitution")
                categories = {e["category"] for e in items}
                self.assertTrue({"goal", "shot", "substitution", "foul", "yellow_card"} <= categories)
