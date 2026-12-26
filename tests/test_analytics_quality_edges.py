"""Regression checks for analytics input quality and eligibility."""
import copy
import unittest

from backend.tactiq_analytics.passing import build_pass_map, calculate_passing_analytics
from backend.tactiq_analytics.passing_network import build_passing_network
from backend.tactiq_analytics.player import calculate_player_metrics
from backend.tactiq_analytics.shot_map import build_shot_map
from backend.tactiq_analytics.shots import calculate_shot_analytics
from backend.tactiq_analytics.team import calculate_team_metrics
from test_player_metrics import fixture


class AnalyticsQualityEdgeTests(unittest.TestCase):
    def test_unexpected_periods_rejected_everywhere(self):
        for period in (0, 6, -1, "1", True):
            for fn in (calculate_team_metrics, calculate_player_metrics, calculate_shot_analytics,
                       build_shot_map, calculate_passing_analytics, build_pass_map, build_passing_network):
                with self.subTest(period=period, function=fn.__name__):
                    d = fixture()
                    d["events"][0]["period"] = period
                    with self.assertRaises(ValueError):
                        fn(d, events_complete=True)

    def test_missing_event_fields_make_coverage_unavailable(self):
        for field in ("period", "event_type_name"):
            d = fixture()
            d["events"][0][field] = None
            with self.subTest(field=field):
                self.assertIsNone(calculate_team_metrics(d, events_complete=True)["teams"][0]["shots"])
                self.assertIsNone(calculate_player_metrics(d, events_complete=True)["players"][0]["metrics"]["shots"])
                self.assertIsNone(calculate_shot_analytics(d, events_complete=True)["match"]["metrics"]["shots"])
                self.assertIsNone(calculate_passing_analytics(d, events_complete=True)["match"]["attempts"])

    def test_own_goal_shot_is_not_a_player_or_team_shot_goal(self):
        d = fixture()
        d["match"].update(home_score=None, away_score=None)
        shot = d["shots"][0]
        shot["attributes"]["type"] = {"name": "Own Goal"}
        team = calculate_team_metrics(d, events_complete=True)["teams"][0]
        player = next(p for p in calculate_player_metrics(d, events_complete=True)["players"]
                      if p["player_id"] == 11)
        self.assertEqual(team["goals_scored"], 1)  # Own Goal For remains.
        self.assertEqual(player["metrics"]["goals"], 0)
        self.assertEqual(calculate_shot_analytics(d, events_complete=True)["match"]["metrics"]["shots"], 2)

    def test_missing_team_and_player_are_not_invented(self):
        d = fixture()
        event = next(e for e in d["events"] if e["event_type_name"] == "Pass")
        event.update(team_id=None, player_id=None)
        self.assertIsNone(calculate_team_metrics(d, events_complete=True)["teams"][0]["passes_attempted"])
        self.assertIsNone(calculate_passing_analytics(d, events_complete=True)["match"]["attempts"])
        self.assertEqual(build_passing_network(d, events_complete=True)["edges"], [])
        d = fixture()
        event = next(e for e in d["events"] if e["event_type_name"] == "Shot")
        event["player_id"] = None
        rows = calculate_shot_analytics(d, events_complete=True)["players"]
        self.assertTrue(any(r["player_id"] is None and r["metrics"]["shots"] == 2 for r in rows))

    def test_empty_and_zero_denominators(self):
        d = fixture()
        for key in ("events", "passes", "shots", "substitutions", "event_links", "position_intervals"):
            d[key] = []
        self.assertIsNone(calculate_team_metrics(d, events_complete=True)["teams"][0]["xg"])
        self.assertIsNone(calculate_passing_analytics(d, events_complete=True)["match"]["completion_pct"])
        self.assertIsNone(calculate_shot_analytics(d, events_complete=True)["match"]["metrics"]["conversion_pct"])
        self.assertEqual(build_shot_map(d, events_complete=True)["records"], [])

    def test_null_zero_unknown_and_repeatability(self):
        d = fixture()
        d["shots"][0]["xg"] = 0
        d["shots"][1]["xg"] = None
        d["events"][0]["location"] = [0, 0]
        before = copy.deepcopy(d)
        for fn in (calculate_team_metrics, calculate_player_metrics, calculate_shot_analytics,
                   build_shot_map, calculate_passing_analytics, build_pass_map, build_passing_network):
            with self.subTest(function=fn.__name__):
                self.assertEqual(fn(d, events_complete=True), fn(d, events_complete=True))
        self.assertEqual(d, before)
        self.assertIsNone(calculate_shot_analytics(d, events_complete=True)["match"]["metrics"]["xg"])
        d["events"].append(dict(d["events"][0]))
        with self.assertRaises(ValueError):
            calculate_team_metrics(d, events_complete=True)
        with self.assertRaises(ValueError):
            build_pass_map(d, events_complete=True)

    def test_unknown_named_event_does_not_become_a_pass_or_shot(self):
        d = fixture()
        d["events"].append({"match_id": 7, "event_id": "other", "event_type_name": "Future Event",
                            "period": 1, "team_id": 1, "player_id": 11})
        self.assertEqual(calculate_passing_analytics(d, events_complete=True)["match"],
                         calculate_passing_analytics(fixture(), events_complete=True)["match"])
        self.assertEqual(calculate_shot_analytics(d, events_complete=True)["match"],
                         calculate_shot_analytics(fixture(), events_complete=True)["match"])
