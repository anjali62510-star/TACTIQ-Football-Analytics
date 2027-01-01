"""Focused tests for descriptive sample context and exposure."""
import copy
import math
import unittest

from backend.tactiq_analytics.player import calculate_player_metrics
from backend.tactiq_analytics.player_scouting import summarize
from backend.tactiq_analytics.sample_context import appearance, per90, exposure, sample_context, compare_context
from test_player_metrics import fixture


class ParticipationTests(unittest.TestCase):
    def test_confirmed_listed_and_incomplete(self):
        doc = fixture()
        for pid in range(20, 29):
            doc["players"].append({"player_id": pid, "name": str(pid)})
            doc["lineups"].append({"match_id": 7, "team_id": 1, "player_id": pid})
        xi = next(e for e in doc["events"] if e["event_type_name"] == "Starting XI" and e["team_id"] == 1)
        xi["attributes"]["tactics"]["lineup"] += [{"player":{"id":pid}} for pid in range(20, 29)]
        players = {p["player_id"]:p for p in calculate_player_metrics(doc, events_complete=True)["players"]}
        self.assertEqual(players[11]["appearance_status"], "confirmed")
        self.assertEqual(players[13]["appearance_status"], "confirmed")
        self.assertEqual(players[14]["appearance_status"], "listed")
        self.assertEqual(players[14]["playing_seconds"], 0)
        self.assertEqual(players[13]["playing_seconds"], 300)  # dismissal ends estimate
        self.assertIsNone(calculate_player_metrics(doc, events_complete=False)["players"][0]["playing_seconds"])

    def test_partial_xi_and_ambiguous_activity(self):
        doc = fixture()
        players = {p["player_id"]:p for p in calculate_player_metrics(doc, events_complete=True)["players"]}
        self.assertEqual(players[14]["appearance_status"], "unknown")
        self.assertIsNone(players[14]["playing_seconds"])
        doc["substitutions"][0]["replacement_player_id"] = None
        players = {p["player_id"]:p for p in calculate_player_metrics(doc, events_complete=True)["players"]}
        self.assertEqual(players[13]["appearance_status"], "unknown")
        self.assertIsNone(players[11]["playing_seconds"])
        self.assertIsNone(appearance({"appearance_status":"unknown","started":True}))


class ExposureTests(unittest.TestCase):
    def test_per90_and_missing_denominators(self):
        self.assertEqual(per90(2, 1800), 6)
        self.assertEqual(per90(0, 5400), 0)
        for seconds in (None, 0, -1, float("nan"), float("inf"), True):
            self.assertIsNone(per90(2, seconds))
        self.assertIsNone(per90(None, 5400))
        rows = [{"appearance_status":"confirmed","playing_seconds":1800},
                {"appearance_status":"listed","playing_seconds":0}]
        e = exposure(rows, {"goals":2, "pass_completion_pct":50})
        self.assertTrue(e["time_complete"])
        self.assertEqual(e["per_90"]["goals"], 6)
        self.assertNotIn("pass_completion_pct", e["per_90"])
        rows.append({"appearance_status":"unknown","playing_seconds":None})
        e = exposure(rows, {"goals":None})
        self.assertFalse(e["time_complete"])
        self.assertIsNone(e["estimated_seconds"])
        self.assertIsNone(e["per_90"]["goals"])

    def test_missing_clock_blocks_rates(self):
        rows = [{"match_id":1,"appearance_status":"confirmed","started":True,"substituted_on":False,
                 "substituted_off":False,"playing_seconds":None,"metrics":{"goals":1}}]
        result = summarize(rows)
        self.assertEqual(result["metrics"]["goals"]["total"], 1)
        self.assertIsNone(result["exposure"]["per_90"]["goals"])
        rows.append({"match_id":2,"appearance_status":"unknown","started":None,"substituted_on":None,
                     "substituted_off":None,"playing_seconds":None,"metrics":{"goals":1}})
        self.assertIsNone(summarize(rows)["metrics"]["goals"]["total"])


class ContextTests(unittest.TestCase):
    def row(self, opponent, side, date="2024-01-01", status="confirmed"):
        return dict(opponent_id=opponent, opponent_name=str(opponent), side=side, date=date,
                    appearance_status=status, source_available=True)

    def test_balanced_shared_opponents(self):
        rows = [self.row(1,"home"), self.row(2,"away")]
        a = sample_context(rows, "team")
        q = compare_context(a, a)
        self.assertEqual(q["status"], "context_differences")
        self.assertIn("unknown_coverage", {w["code"] for w in q["warnings"]})
        self.assertEqual(q["shared_opponent_ids"], [1,2])
        self.assertFalse(q["opponent_adjusted"])

    def test_multiple_differences_and_missing_information(self):
        a = sample_context([self.row(1,"home"), self.row(2,"away")], "player")
        b = sample_context([self.row(3,"home","2024-02-01"), self.row(None,None,None),
                            self.row(4,"away",status="unknown"), self.row(5,"home")], "player")
        q = compare_context(a,b,{"time_complete":True,"estimated_seconds":100},
                            {"time_complete":False,"estimated_seconds":None})
        codes = {w["code"] for w in q["warnings"]}
        self.assertTrue({"missing_opponents","missing_venue",
                         "missing_dates","unknown_appearances","missing_time","unequal_matches"} <= codes)
        self.assertEqual(q["status"], "incomplete")

    def test_date_windows_and_missing_context_are_distinct(self):
        a = sample_context([self.row(1,"home")], "team")
        b = sample_context([self.row(1,"home","2024-02-01")], "team")
        self.assertIn("date_windows", {w["code"] for w in compare_context(a,b)["warnings"]})
        b = sample_context([self.row(None,None,None)], "team")
        codes = {w["code"] for w in compare_context(a,b)["warnings"]}
        self.assertTrue({"missing_dates","missing_opponents","missing_venue"} <= codes)
        self.assertFalse({"date_windows","opponent_coverage","venue_mix"} & codes)

    def test_venue_mix_and_opponent_frequency(self):
        a = sample_context([self.row(1,"home"),self.row(2,"away")], "team")
        b = sample_context([self.row(1,"home"),self.row(1,"home"),self.row(2,"home")], "team")
        codes = {w["code"] for w in compare_context(a,b)["warnings"]}
        self.assertTrue({"venue_mix","opponent_coverage","unequal_matches"} <= codes)
