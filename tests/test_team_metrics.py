"""Team metric tests with controlled fixtures and optional local real snapshots."""
import json
import math
import unittest
from pathlib import Path

from backend.tactiq_analytics.team import calculate_team_metrics, check_metrics


def fixture():
    match = {"match_id": 7, "home_team_id": 1, "away_team_id": 2,
             "home_score": 2, "away_score": 1}
    doc = {"match": match, "teams": [{"team_id": 1, "name": "A"}, {"team_id": 2, "name": "B"}],
           "events": [], "passes": [], "shots": []}

    def add(kind, team, period=1, **details):
        eid = str(len(doc["events"]) + 1)
        doc["events"].append({"match_id": 7, "event_id": eid, "event_type_name": kind,
                              "team_id": team, "period": period})
        if kind == "Shot":
            doc["shots"].append({"match_id": 7, "event_id": eid, **details})
        if kind == "Pass":
            doc["passes"].append({"match_id": 7, "event_id": eid, **details})

    def shot(team, outcome, xg, kind="Open Play", period=1):
        add("Shot", team, period, outcome={"name": outcome}, xg=xg,
            attributes={"type": {"name": kind}})

    shot(1, "Goal", 0.8, "Penalty")
    shot(1, "Blocked", 0.1)
    shot(1, "Off T", 0.2)
    shot(2, "Saved", 0.3)
    shot(2, "Goal", 0.4)
    add("Own Goal For", 1)
    add("Own Goal Against", 2)
    add("Pass", 1, outcome=None)
    add("Pass", 1, outcome={"name": "Incomplete"})
    add("Pass", 1, outcome={"name": "Unknown"})
    add("Pass", 2, outcome=None)
    shot(2, "Goal", 0.7, "Penalty", period=5)
    return doc


class TeamMetricsTests(unittest.TestCase):
    def test_both_teams_and_reconciliation(self):
        result = calculate_team_metrics(fixture(), events_complete=True)
        a, b = result["teams"]
        self.assertEqual(result["warnings"], [])
        self.assertEqual((a["outcome"], b["outcome"]), ("win", "loss"))
        self.assertEqual((a["goals_scored"], b["goals_scored"]), (2, 1))
        self.assertEqual((a["goal_difference"], b["goal_difference"]), (1, -1))
        self.assertEqual((a["shots"], a["shots_on_target"], a["shots_off_target"],
                          a["blocked_shots"]), (3, 1, 1, 1))
        self.assertAlmostEqual(a["xg"], 1.1)
        self.assertAlmostEqual(a["non_penalty_xg"], 0.3)
        self.assertAlmostEqual(a["shot_accuracy_pct"], 100 / 3)
        self.assertEqual((a["passes_attempted"], a["completed_passes"],
                          a["incomplete_passes"], a["unclassified_passes"]), (3, 1, 1, 1))
        self.assertEqual(a["pass_completion_pct"], 50)
        self.assertEqual(b["passes_attempted"], 1)
        self.assertEqual(b["pass_completion_pct"], 100)
        self.assertEqual(b["shots"], 2)  # Shootout excluded.

    def test_draw_and_score_discrepancy(self):
        doc = fixture()
        doc["match"].update(home_score=1, away_score=1)
        r = calculate_team_metrics(doc, events_complete=True)
        self.assertEqual([t["outcome"] for t in r["teams"]], ["draw", "draw"])
        self.assertIn("Event goals differ from recorded match score.", r["warnings"])

    def test_missing_xg_and_zero(self):
        doc = fixture()
        doc["shots"][0]["xg"] = None
        doc["shots"][1]["xg"] = 0
        a = calculate_team_metrics(doc, events_complete=True)["teams"][0]
        self.assertIsNone(a["xg"])
        self.assertAlmostEqual(a["non_penalty_xg"], 0.2)
        self.assertEqual(a["shots_with_xg"], 2)
        doc["shots"][1]["xg"] = None
        a = calculate_team_metrics(doc, events_complete=True)["teams"][0]
        self.assertIsNone(a["non_penalty_xg"])

    def test_unknown_outcomes_and_empty(self):
        doc = fixture()
        doc["shots"][1]["outcome"] = {"name": "Unknown"}
        a = calculate_team_metrics(doc, events_complete=True)["teams"][0]
        self.assertEqual(a["unclassified_shots"], 1)
        self.assertIsNone(a["shot_accuracy_pct"])
        doc["events"], doc["shots"], doc["passes"] = [], [], []
        r = calculate_team_metrics(doc, events_complete=True)
        self.assertIsNone(r["teams"][0]["shots"])
        self.assertEqual(r["teams"][0]["goals_scored"], 2)
        self.assertTrue(r["warnings"])

    def test_incomplete_collections(self):
        doc = fixture()
        r = calculate_team_metrics(doc, events_complete=False)
        self.assertIsNone(r["teams"][0]["passes_attempted"])
        self.assertIsNone(r["teams"][0]["xg"])
        doc["shots"].pop(0)
        r = calculate_team_metrics(doc, events_complete=True)
        self.assertIsNone(r["teams"][0]["shots"])
        self.assertTrue(r["warnings"])

    def test_fallback_goals_and_own_goal(self):
        doc = fixture()
        doc["match"].update(home_score=None, away_score=None)
        r = calculate_team_metrics(doc, events_complete=True)
        self.assertEqual(r["teams"][0]["goals_scored"], 2)
        doc["shots"][0]["outcome"] = None
        r = calculate_team_metrics(doc, events_complete=True)
        self.assertIsNone(r["teams"][0]["goals_scored"])

    def test_invalid_references_and_values(self):
        doc = fixture()
        doc["events"].append(dict(doc["events"][0]))
        with self.assertRaises(ValueError):
            calculate_team_metrics(doc, events_complete=True)
        doc = fixture()
        doc["shots"][0]["xg"] = -1
        with self.assertRaises(ValueError):
            calculate_team_metrics(doc, events_complete=True)
        doc = fixture()
        doc["events"][0]["team_id"] = 999
        with self.assertRaises(ValueError):
            calculate_team_metrics(doc, events_complete=True)
        a = calculate_team_metrics(fixture(), events_complete=True)["teams"][0]
        a["completed_passes"] = 999
        with self.assertRaises(ValueError):
            check_metrics(a)

    def test_real_local_snapshots(self):
        root = Path("data/processed")
        ids = (3869685, 3869519, 8658)
        paths = [root / str(mid) / "canonical-v2.json" for mid in ids]
        if not all(p.exists() for p in paths):
            self.skipTest("Generate the three local canonical exports to run integration checks")
        for path in paths:
            with self.subTest(match=path.parent.name):
                doc = json.loads(path.read_text(encoding="utf-8"))
                r = calculate_team_metrics(doc, events_complete=True)
                self.assertEqual(r["warnings"], [])
                events = {e["event_id"]: e for e in doc["events"]}
                for team in r["teams"]:
                    tid = team["team_id"]
                    shots = [s for s in doc["shots"] if events[s["event_id"]]["team_id"] == tid
                             and events[s["event_id"]]["period"] in (1, 2, 3, 4)]
                    self.assertEqual(team["shots"], len(shots))
                    self.assertAlmostEqual(team["xg"], math.fsum(s["xg"] for s in shots))
                    self.assertEqual(team["passes_attempted"], team["completed_passes"]
                                     + team["incomplete_passes"] + team["unclassified_passes"])
                    self.assertEqual(team["shots"], team["shots_on_target"] + team["shots_off_target"]
                                     + team["blocked_shots"] + team["unclassified_shots"])


if __name__ == "__main__":
    unittest.main()
