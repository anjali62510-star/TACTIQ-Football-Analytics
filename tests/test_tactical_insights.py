"""Verify tactical rules against the three local StatsBomb snapshots."""
import json
import math
from pathlib import Path
import unittest
from unittest.mock import patch

from backend.tactiq_insights import generate, Thresholds
from backend.tactiq_analytics.team import calculate_team_metrics
from backend.tactiq_analytics.player import calculate_player_metrics
from backend.tactiq_analytics.shot_map import build_shot_map
from backend.tactiq_analytics.passing import build_pass_map, summarize as pass_summary
from backend.tactiq_analytics.passing_network import network_from_map
from backend.tactiq_analytics.shots import summarize as shot_summary

ROOT = Path(__file__).resolve().parents[1] / "data" / "processed"
IDS = (3869685, 3869519, 8658)


def permissive():
    return Thresholds(min_shots=1, low_xg_per_shot=10, xg_gap=.001,
        min_goal_shots=1, goal_xg_gap=.001, min_period_shots=1, period_share=.01,
        min_classified_passes=1, completion_gap_pp=.001, progressive_passes=1,
        min_network_passes=1, network_share=.001, network_gap=.0001, defensive_gap=1,
        fouls=1, cards=1, player_shots=1, player_goals=1, player_passes=1,
        player_key_passes=1, player_tackles=1, player_interceptions=1, period_change=1,
        team_key_passes=1, player_key_share=.01)


class InsightTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        paths = [ROOT / str(mid) / "canonical-v2.json" for mid in IDS]
        if not all(p.exists() for p in paths):
            raise unittest.SkipTest("Three local canonical snapshots required")
        cls.docs = [json.loads(p.read_text(encoding="utf-8-sig")) for p in paths]
        cls.results = [generate(d, events_complete=True) for d in cls.docs]
        cls.wide = [generate(d, events_complete=True, thresholds=permissive()) for d in cls.docs]

    def test_determinism_and_identity(self):
        counts = []
        for d, result in zip(self.docs, self.results):
            self.assertEqual(result, generate(d, events_complete=True))
            ids = [i["insight_id"] for i in result["insights"]]
            self.assertEqual(len(ids), len(set(ids)))
            self.assertTrue(all(i["match_id"] == d["match"]["match_id"] for i in result["insights"]))
            counts.append(len(ids))
        self.assertGreater(len(set(counts)), 1)

    def test_all_rules_and_severity(self):
        seen = {i["rule_id"] for r in self.wide for i in r["insights"] if i["rule_version"] == "tactical-rules-1"}
        self.assertEqual(seen, {"shot_volume_low_xg", "fewer_shots_more_xg", "goals_xg_gap",
            "shot_period_share", "progressive_volume", "network_concentration", "completion_gap",
            "network_share_gap", "tackle_gap", "half_shot_change", "high_fouls_committed",
            "high_yellow_cards", "player_scoring", "player_key_passes", "player_tackles",
            "player_interceptions", "player_key_share"})
        for r in self.wide:
            for i in (i for i in r["insights"] if i["rule_version"] == "tactical-rules-1"):
                self.assertIn(i["significance"], ("notable", "strong"))
                self.assertTrue(i["evidence"] and i["limitations"] and i["coverage_complete"])
                self.assertGreater(i["sample_size"], 0)

    def test_incomplete_and_minimum_samples(self):
        for d in self.docs:
            self.assertEqual(generate(d, events_complete=False)["insights"], [])
        r = generate(self.docs[0], events_complete=True, thresholds=Thresholds(min_shots=1000, min_goal_shots=1000,
            min_period_shots=1000, min_network_passes=1000, min_classified_passes=1000))
        suppressed = {"shot_volume_low_xg", "fewer_shots_more_xg", "goals_xg_gap", "shot_period_share",
                      "network_concentration", "network_share_gap", "completion_gap", "half_shot_change"}
        self.assertFalse(suppressed & {i["rule_id"] for i in r["insights"]})
        for kw in ({"period_share": 2}, {"min_shots": 0}, {"network_gap": float("nan")}):
            with self.assertRaises(ValueError): Thresholds(**kw)

    def test_inclusive_shot_threshold(self):
        d = self.docs[0]
        shots = build_shot_map(d, events_complete=True)["records"]
        tid = d["match"]["home_team_id"]
        rows = [r for r in shots if r["team_id"] == tid]
        xg = shot_summary(rows, complete=True)["xg"]
        avg = xg / len(rows)
        def found(bound):
            r = generate(d, events_complete=True, thresholds=Thresholds(min_shots=len(rows), low_xg_per_shot=bound))
            return any(i["rule_id"] == "shot_volume_low_xg" and i["team_id"] == tid for i in r["insights"])
        self.assertTrue(found(avg))
        self.assertFalse(found(math.nextafter(avg, 0)))

    def test_missing_xg_suppresses_xg_rules(self):
        import copy
        d = copy.deepcopy(self.docs[0])
        d["shots"][0]["xg"] = None
        r = generate(d, events_complete=True, thresholds=permissive())
        tid = next(e["team_id"] for e in d["events"] if e["event_id"] == d["shots"][0]["event_id"])
        self.assertFalse(any(i["team_id"] == tid and i["rule_id"] in
            {"shot_volume_low_xg", "goals_xg_gap"} for i in r["insights"]))
        self.assertFalse(any(i["rule_id"] == "fewer_shots_more_xg" for i in r["insights"]))

    def test_card_rule_on_controlled_metric(self):
        # Exercise the red-card threshold without altering source match data.
        original = calculate_player_metrics(self.docs[0], events_complete=True)
        import copy
        metrics = copy.deepcopy(original)
        tid = self.docs[0]["match"]["home_team_id"]
        for p in metrics["players"] + metrics["unattributed"]:
            if p["team_id"] == tid: p["metrics"]["red_cards"] = 0
        next(p for p in metrics["players"] if p["team_id"] == tid)["metrics"]["red_cards"] = 3
        with patch("backend.tactiq_analytics.player.calculate_player_metrics", return_value=metrics):
            r = generate(self.docs[0], events_complete=True)
        self.assertTrue(any(i["rule_id"] == "high_red_cards" and i["team_id"] == tid for i in r["insights"]))

    def test_evidence_reconciles(self):
        for d, result in zip(self.docs, self.wide):
            team = {r["team_id"]: r for r in calculate_team_metrics(d, events_complete=True)["teams"]}
            pm = calculate_player_metrics(d, events_complete=True)
            player = {(r["team_id"], r["player_id"]): r["metrics"] for r in pm["players"]}
            shots = build_shot_map(d, events_complete=True)
            passes = build_pass_map(d, events_complete=True)
            net = network_from_map(d, passes)
            event_ids = {r["event_id"] for r in d["events"]}
            for i in result["insights"]:
                self.assertTrue(i["team_id"] is None or i["team_id"] in team)
                if i["player_id"] is not None: self.assertIn((i["team_id"], i["player_id"]), player)
                for e in i["evidence"]:
                    self.assertTrue(set(e["event_ids"]) <= event_ids)
                    self.assertTrue(math.isfinite(e["value"]))
                    tid, metric, dataset = e["entity_id"], e["metric"], e["dataset"]
                    if dataset == "shots":
                        expected = shot_summary([r for r in shots["records"] if r["team_id"] == tid], complete=True)
                        self.assertAlmostEqual(e["value"], expected["shots" if metric == "match_shots" else metric])
                    elif dataset == "passing" and metric in ("completion_pct", "progressive_passes", "progressive_evaluable"):
                        expected = pass_summary([r for r in passes["records"] if r["team_id"] == tid], True)
                        self.assertAlmostEqual(e["value"], expected["shots" if metric == "match_shots" else metric])
                    elif dataset == "network" and metric in ("network_passes", "network_involvement"):
                        rows = net["teams"] if metric == "network_passes" else net["nodes"]
                        key = "team_id" if metric == "network_passes" else "player_id"
                        self.assertEqual(e["value"], next(r[metric] for r in rows if r[key] == tid))
                    elif dataset == "player" and metric != "key_pass_share":
                        row = next(m for (t, p), m in player.items() if p == tid)
                        self.assertEqual(e["value"], row[metric])
                    elif dataset == "player_team_sum":
                        rows = [p["metrics"] for p in pm["players"] + pm["unattributed"] if p["team_id"] == tid]
                        self.assertEqual(e["value"], sum(r[metric] for r in rows))
                    elif dataset == "shot_map" and e["event_ids"] and metric in ("shots", "period_shots"):
                        self.assertEqual(e["value"], len(e["event_ids"]))

class InsightApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from fastapi.testclient import TestClient
        from sqlalchemy import create_engine
        from sqlalchemy.orm import sessionmaker
        from sqlalchemy.pool import StaticPool
        from backend.tactiq_db.models import Base
        from backend.tactiq_db.loader import load_match
        from backend.tactiq_api.app import create_app
        paths = [ROOT / str(mid) / "canonical-v2.json" for mid in IDS]
        if not all(p.exists() for p in paths): raise unittest.SkipTest("Local snapshots required")
        cls.engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        Base.metadata.create_all(cls.engine)
        factory = sessionmaker(bind=cls.engine)
        for path in paths: load_match(factory, json.loads(path.read_text(encoding="utf-8-sig")))
        cls.client = TestClient(create_app(factory))
        cls.client.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.client.__exit__(None, None, None)
        cls.engine.dispose()

    def test_filters_pagination_and_provenance(self):
        for mid in IDS:
            path = f"/api/v1/matches/{mid}/insights"
            full = self.client.get(path + "?limit=200").json()
            self.assertEqual(full["match_id"], mid)
            self.assertTrue(full["source"]["snapshot_fingerprint"])
            page = self.client.get(path + "?limit=2&offset=1").json()
            self.assertEqual(page["items"], full["items"][1:3])
            self.assertEqual(page["total"], full["total"])
            for category in ("attacking", "passing", "defensive", "match_control", "player"):
                filtered = self.client.get(path, params={"category": category, "limit": 200}).json()
                self.assertEqual(filtered["items"], [i for i in full["items"] if i["category"] == category])
            item = next(i for i in full["items"] if i["player_id"] is not None)
            filtered = self.client.get(path, params={"team_id": item["team_id"], "player_id": item["player_id"],
                "significance": item["significance"], "limit": 200}).json()
            self.assertIn(item, filtered["items"])
            self.assertTrue(all(i["team_id"] == item["team_id"] and i["player_id"] == item["player_id"]
                and i["significance"] == item["significance"] for i in filtered["items"]))

    def test_invalid_filters(self):
        path = "/api/v1/matches/3869685/insights"
        for query in ("?team_id=999999999", "?player_id=999999999"):
            self.assertEqual(self.client.get(path + query).status_code, 404)
        for query in ("?category=other", "?significance=critical", "?limit=0", "?offset=-1", "?team_id=0"):
            self.assertEqual(self.client.get(path + query).status_code, 422)
        self.assertEqual(self.client.get("/api/v1/matches/999999999/insights").status_code, 404)
        full = self.client.get(path + "?limit=200").json()
        a = next(i for i in full["items"] if i["player_id"] is not None)
        other = next(i for i in full["items"] if i["team_id"] != a["team_id"])
        self.assertEqual(self.client.get(path, params={"team_id": other["team_id"], "player_id": a["player_id"]}).status_code, 404)
