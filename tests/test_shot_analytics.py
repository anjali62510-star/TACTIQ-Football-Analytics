"""Shot analytics and map tests, including local StatsBomb reconciliation."""
import json
import math
import unittest
from pathlib import Path

from backend.tactiq_analytics.player import calculate_player_metrics
from backend.tactiq_analytics.shot_map import build_shot_map
from backend.tactiq_analytics.shots import calculate_shot_analytics
from backend.tactiq_analytics.team import calculate_team_metrics


def fixture():
    d = {"match": {"match_id": 7, "home_team_id": 1, "away_team_id": 2,
                   "home_score": 2, "away_score": 1},
         "teams": [{"team_id": 1, "name": "A"}, {"team_id": 2, "name": "B"}],
         "players": [{"player_id": 11, "name": "P"}, {"player_id": 22, "name": "Q"}],
         "lineups": [{"match_id": 7, "team_id": t, "player_id": p} for t, p in ((1, 11), (2, 22))],
         "events": [], "shots": [], "passes": [], "substitutions": [], "event_links": [],
         "position_intervals": []}

    def shot(outcome, xg, typ="Open Play", team=1, pid=11, period=1, location=None):
        eid = str(len(d["events"]) + 1)
        d["events"].append({"match_id": 7, "event_id": eid, "event_type_name": "Shot",
                            "team_id": team, "player_id": pid, "period": period,
                            "location": location, "timestamp": "00:01:00.000"})
        d["shots"].append({"match_id": 7, "event_id": eid, "outcome": {"name": outcome},
                           "xg": xg, "attributes": {"type": {"name": typ}} if typ else {},
                           "end_location": [120, 40, 1]})
    shot("Goal", 0.8, "Penalty", location=[108, 40])
    shot("Saved", 0.2, location=[100, 30])
    shot("Blocked", 0.1, period=2, location=[90, 20])
    shot("Off T", 0.3, team=2, pid=22, period=2, location=[99, 45])
    shot("Goal", 0.9, "Penalty", period=5)
    d["events"].append({"match_id": 7, "event_id": "own", "event_type_name": "Own Goal For",
                        "team_id": 1, "player_id": None, "period": 2})
    return d


class ShotAnalyticsTests(unittest.TestCase):
    def test_metrics_and_breakdown(self):
        r = calculate_shot_analytics(fixture(), events_complete=True)
        m = r["match"]["metrics"]
        self.assertEqual([m[k] for k in ("shots", "goals", "shots_on_target", "shots_off_target",
                                         "blocked_shots")], [4, 1, 2, 1, 1])
        self.assertEqual(m["shot_accuracy_pct"], 50)
        self.assertEqual(m["conversion_pct"], 25)
        self.assertAlmostEqual(m["xg"], 1.4)
        self.assertAlmostEqual(m["non_penalty_xg"], 0.6)
        self.assertAlmostEqual(m["goals_minus_xg"], -0.4)
        self.assertAlmostEqual(m["average_xg_per_shot"], 0.35)
        self.assertEqual(r["match"]["shot_types"]["penalty"]["shots"], 1)
        self.assertEqual(r["match"]["shot_types"]["non_penalty"]["shots"], 3)
        self.assertEqual([p["metrics"]["shots"] for p in r["periods"]], [2, 2])
        self.assertEqual([t["metrics"]["shots"] for t in r["teams"]], [3, 1])
        self.assertEqual([p["metrics"]["shots"] for p in r["players"]], [3, 1])

    def test_outcome_categories(self):
        for outcome, category in (("Goal", "goal"), ("Saved", "saved"), ("Saved to Post", "saved"),
                                  ("Off T", "off_target"), ("Post", "off_target"),
                                  ("Wayward", "off_target"), ("Saved Off Target", "off_target"),
                                  ("Blocked", "blocked"), ("Other", "unclassified")):
            with self.subTest(outcome=outcome):
                d = fixture()
                d["shots"][0]["outcome"] = {"name": outcome}
                r = build_shot_map(d, events_complete=True)
                self.assertEqual(r["records"][0]["category"], category)
                if category == "unclassified":
                    m = calculate_shot_analytics(d, events_complete=True)["match"]["metrics"]
                    self.assertIsNone(m["shot_accuracy_pct"])
                    self.assertIsNone(m["conversion_pct"])
                    self.assertIsNone(m["goals_minus_xg"])

    def test_missing_xg_and_type(self):
        d = fixture()
        d["shots"][0]["xg"] = None
        m = calculate_shot_analytics(d, events_complete=True)["match"]["metrics"]
        self.assertIsNone(m["xg"])
        self.assertIsNone(m["average_xg_per_shot"])
        self.assertIsNone(m["goals_minus_xg"])
        self.assertAlmostEqual(m["non_penalty_xg"], 0.6)
        d["shots"][0]["attributes"] = {}
        r = calculate_shot_analytics(d, events_complete=True)
        self.assertIsNone(r["match"]["metrics"]["non_penalty_xg"])
        self.assertEqual(r["match"]["shot_types"]["unknown"]["shots"], 1)
        d["shots"][1]["xg"] = 0
        self.assertEqual(build_shot_map(d, events_complete=True)["records"][1]["xg"], 0)
        d["shots"][1]["xg"] = float("nan")
        with self.assertRaises(ValueError):
            calculate_shot_analytics(d, events_complete=True)

    def test_map_coordinates_filter_and_attribution(self):
        d = fixture()
        d["events"][1]["location"] = None
        d["events"][2]["location"] = [121, 20]
        d["events"][2]["player_id"] = None
        r = build_shot_map(d, events_complete=True, team_id=1)
        self.assertEqual(len(r["records"]), 3)
        self.assertEqual(r["records"][0]["location"], [108, 40])
        self.assertIsNone(r["records"][1]["location"])
        self.assertEqual(r["records"][2]["source_location"], [121, 20])
        self.assertIsNone(r["records"][2]["location"])
        self.assertIsNone(r["records"][2]["player_id"])
        self.assertTrue(r["warnings"])
        self.assertEqual(len(build_shot_map(d, events_complete=True, team_id=2)["records"]), 1)
        with self.assertRaises(ValueError):
            build_shot_map(d, events_complete=True, team_id=3)
        d["events"][0]["player_id"] = 22
        with self.assertRaises(ValueError):
            build_shot_map(d, events_complete=True)

    def test_incomplete_and_own_goals(self):
        d = fixture()
        d["shots"][0]["outcome"] = {"name": "Own Goal"}
        self.assertEqual(calculate_shot_analytics(d, events_complete=True)["match"]["metrics"]["shots"], 3)
        r = calculate_shot_analytics(d, events_complete=False)
        self.assertIsNone(r["match"]["metrics"]["shots"])
        self.assertEqual(build_shot_map(d, events_complete=False)["records"], [])
        d = fixture()
        d["shots"].pop()
        d["shots"].pop()
        self.assertIsNone(calculate_shot_analytics(d, events_complete=True)["match"]["metrics"]["shots"])

    def test_zero_shots(self):
        d = fixture()
        d["events"] = [e for e in d["events"] if e["event_type_name"] != "Shot"]
        d["shots"] = []
        m = calculate_shot_analytics(d, events_complete=True)["match"]["metrics"]
        self.assertEqual(m["shots"], 0)
        self.assertEqual(m["xg"], 0)
        self.assertIsNone(m["conversion_pct"])
        self.assertIsNone(m["shot_accuracy_pct"])
        self.assertIsNone(m["average_xg_per_shot"])

    def test_real_snapshots(self):
        root = Path(__file__).resolve().parents[1] / "data" / "processed"
        paths = [root / str(mid) / "canonical-v2.json" for mid in (3869685, 3869519, 8658)]
        if not all(p.is_file() for p in paths):
            self.skipTest("Local canonical snapshots not present")
        for path in paths:
            with self.subTest(match=path.parent.name):
                d = json.loads(path.read_text(encoding="utf-8-sig"))
                r = calculate_shot_analytics(d, events_complete=True)
                teams = calculate_team_metrics(d, events_complete=True)["teams"]
                players = calculate_player_metrics(d, events_complete=True)["players"]
                self.assertEqual(sum(p["metrics"]["shots"] for p in r["periods"]),
                                 r["match"]["metrics"]["shots"])
                for t in teams:
                    row = next(x["metrics"] for x in r["teams"] if x["team_id"] == t["team_id"])
                    for key in ("shots", "shots_on_target", "shots_off_target", "blocked_shots",
                                "unclassified_shots", "xg", "non_penalty_xg", "shot_accuracy_pct"):
                        self.assertTrue(math.isclose(row[key], t[key], abs_tol=1e-9), (t["team_id"], key))
                    pr = [p["metrics"] for p in players if p["team_id"] == t["team_id"]]
                    self.assertEqual(sum(p["goals"] for p in pr), row["goals"])
                    self.assertAlmostEqual(math.fsum(p["xg"] for p in pr), row["xg"])
                self.assertEqual(len(build_shot_map(d, events_complete=True)["records"]),
                                 r["match"]["metrics"]["shots"])
