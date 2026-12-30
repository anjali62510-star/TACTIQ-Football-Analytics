"""Player metrics: controlled cases and optional local StatsBomb snapshots."""
import json
import math
import unittest
from pathlib import Path

from backend.tactiq_analytics.player import calculate_player_metrics
from backend.tactiq_analytics.team import calculate_team_metrics


def fixture():
    d = {"match": {"match_id": 7, "home_team_id": 1, "away_team_id": 2,
                   "home_score": 2, "away_score": 0},
         "teams": [{"team_id": 1, "name": "A"}, {"team_id": 2, "name": "B"}],
         "players": [{"player_id": i, "name": str(i)} for i in range(11, 16)],
         "lineups": [{"match_id": 7, "team_id": 1 if i < 15 else 2, "player_id": i}
                     for i in range(11, 16)],
         "position_intervals": [], "events": [], "passes": [], "shots": [],
         "substitutions": [], "event_links": []}

    def add(kind, pid=None, team=None, period=1, ms=0, attrs=None):
        eid = str(len(d["events"]) + 1)
        d["events"].append({"match_id": 7, "event_id": eid, "event_type_name": kind,
                            "team_id": team, "player_id": pid, "period": period,
                            "elapsed_ms": ms, "attributes": attrs or {}})
        return eid

    def start(team, ids):
        add("Starting XI", team=team, attrs={"tactics": {
            "lineup": [{"player": {"id": i}} for i in ids]}})

    def shot(pid, outcome, xg, typ="Open Play", period=1, team=1):
        eid = add("Shot", pid, team, period, 100)
        d["shots"].append({"match_id": 7, "event_id": eid, "outcome": {"name": outcome},
                           "xg": xg, "attributes": {"type": {"name": typ}}})
        return eid

    def passing(pid, outcome=None, flags=None):
        eid = add("Pass", pid, 1, ms=100)
        d["passes"].append({"match_id": 7, "event_id": eid, "outcome": outcome,
                            "attributes": flags or {}})
        return eid

    for period, end in ((1, 2800000), (2, 2900000)):
        add("Half Start", period=period)
        add("Half End", period=period, ms=end)
    start(1, [11, 12])
    start(2, [15])
    sub = add("Substitution", 12, 1, period=2, ms=600000)
    d["substitutions"].append({"match_id": 7, "event_id": sub,
                               "outgoing_player_id": 12, "replacement_player_id": 13})
    shot(11, "Goal", 0.8, "Penalty")
    shot(13, "Saved", 0.2)
    shot(None, "Blocked", 0.1)
    shot(11, "Goal", 0.7, "Penalty", period=5)
    add("Own Goal For", team=1)
    add("Own Goal Against", 15, 2)
    key = passing(11, flags={"goal_assist": True, "shot_assist": True})
    d["event_links"].append({"match_id": 7, "kind": "key_pass", "target_event_id": key})
    passing(11, {"name": "Incomplete"})
    passing(11, {"name": "Unknown"})
    add("Duel", 11, 1, attrs={"duel": {"type": {"name": "Tackle"}}})
    add("Duel", 11, 1, attrs={"duel": {"type": {"name": "Aerial Lost"}}})
    for kind in ("Interception", "Ball Recovery", "Clearance", "Block"):
        add(kind, 11, 1)
    add("Foul Committed", 11, 1, attrs={"foul_committed": {"card": {"name": "Yellow Card"}}})
    add("Bad Behaviour", 13, 1, period=2, ms=900000,
        attrs={"bad_behaviour": {"card": {"name": "Red Card"}}})
    return d


def players(d, complete=True):
    result = calculate_player_metrics(d, events_complete=complete)
    return {p["player_id"]: p for p in result["players"]}, result


class PlayerMetricsTests(unittest.TestCase):
    def test_playing_time_and_substitution(self):
        p, _ = players(fixture())
        self.assertTrue(p[11]["started"])
        self.assertEqual(p[11]["playing_seconds"], 5700)
        self.assertTrue(p[12]["substituted_off"])
        self.assertEqual(p[12]["playing_seconds"], 3400)
        self.assertTrue(p[13]["substituted_on"])
        self.assertFalse(p[13]["started"])
        self.assertEqual(p[13]["playing_seconds"], 300)
        self.assertIsNone(p[14]["playing_seconds"])
        self.assertEqual(p[14]["appearance_status"], "unknown")
        self.assertEqual(p[14]["metrics"]["shots"], 0)

    def test_attack_passing_and_own_goals(self):
        p, result = players(fixture())
        m = p[11]["metrics"]
        self.assertEqual((m["goals"], m["assists"], m["shots"], m["shots_on_target"]), (1, 1, 1, 1))
        self.assertAlmostEqual(m["xg"], 0.8)
        self.assertEqual(m["non_penalty_xg"], 0)
        self.assertEqual(m["shot_accuracy_pct"], 100)
        self.assertEqual((m["passes_attempted"], m["completed_passes"], m["incomplete_passes"],
                          m["unclassified_passes"], m["key_passes"]), (3, 1, 1, 1, 1))
        self.assertEqual(m["pass_completion_pct"], 50)
        self.assertEqual(result["unattributed"][0]["metrics"]["blocked_shots"], 1)

    def test_defense_and_discipline(self):
        p, _ = players(fixture())
        m = p[11]["metrics"]
        self.assertEqual([m[k] for k in ("tackles", "interceptions", "recoveries", "clearances",
                                         "blocks", "fouls_committed", "yellow_cards", "red_cards")],
                         [1, 1, 1, 1, 1, 1, 1, 0])
        self.assertEqual(p[13]["metrics"]["red_cards"], 1)

    def test_missing_xg_and_type(self):
        d = fixture()
        d["shots"][1]["xg"] = None
        p, _ = players(d)
        self.assertIsNone(p[13]["metrics"]["xg"])
        self.assertIsNone(p[13]["metrics"]["non_penalty_xg"])
        d["shots"][0]["xg"] = None
        p, _ = players(d)
        self.assertIsNone(p[11]["metrics"]["xg"])
        self.assertEqual(p[11]["metrics"]["non_penalty_xg"], 0)
        d["shots"][0]["attributes"] = {}
        p, _ = players(d)
        self.assertIsNone(p[11]["metrics"]["non_penalty_xg"])

    def test_incomplete_coverage_and_boundaries(self):
        d = fixture()
        p, _ = players(d, complete=False)
        self.assertIsNone(p[11]["metrics"]["goals"])
        self.assertIsNone(p[11]["playing_seconds"])
        d["events"] = [e for e in d["events"] if not (
            e["event_type_name"] == "Half End" and e["period"] == 2)]
        p, _ = players(d)
        self.assertIsNone(p[11]["playing_seconds"])
        d = fixture()
        d["substitutions"][0]["replacement_player_id"] = None
        p, _ = players(d)
        self.assertIsNone(p[13]["playing_seconds"])

    def test_missing_player_and_invalid_references(self):
        d = fixture()
        d["events"][-1]["player_id"] = 15
        with self.assertRaises(ValueError):
            players(d)
        d = fixture()
        d["lineups"].append(d["lineups"][0])
        with self.assertRaises(ValueError):
            players(d)

    def test_unknown_shot_outcome_and_zero_denominators(self):
        d = fixture()
        d["shots"][0]["outcome"] = {"name": "Unknown"}
        p, _ = players(d)
        self.assertEqual(p[11]["metrics"]["unclassified_shots"], 1)
        self.assertIsNone(p[11]["metrics"]["shot_accuracy_pct"])
        self.assertIsNone(p[14]["metrics"]["pass_completion_pct"])
        self.assertIsNone(p[14]["metrics"]["shot_accuracy_pct"])

    def test_real_match_reconciliation(self):
        root = Path(__file__).resolve().parents[1] / "data" / "processed"
        paths = [root / str(mid) / "canonical-v2.json" for mid in (3869685, 3869519, 8658)]
        if not all(p.is_file() for p in paths):
            self.skipTest("Local canonical snapshots not present")
        for path in paths:
            with self.subTest(match=path.parent.name):
                d = json.loads(path.read_text(encoding="utf-8-sig"))
                _, result = players(d)
                teams = calculate_team_metrics(d, events_complete=True)["teams"]
                for team in teams:
                    tid = team["team_id"]
                    rows = [p["metrics"] for p in result["players"] + result["unattributed"]
                            if p["team_id"] == tid]
                    for key in ("shots", "shots_on_target", "shots_off_target", "blocked_shots",
                                "unclassified_shots", "passes_attempted", "completed_passes",
                                "incomplete_passes", "unclassified_passes"):
                        self.assertEqual(sum(r[key] for r in rows), team[key], (tid, key))
                    for key in ("xg", "non_penalty_xg"):
                        if team[key] is not None:
                            self.assertTrue(math.isclose(sum(r[key] for r in rows), team[key],
                                                         abs_tol=1e-9), (tid, key))
                    own = sum(e["event_type_name"] == "Own Goal For" and e["team_id"] == tid
                              and e["period"] in (1, 2, 3, 4) for e in d["events"])
                    self.assertEqual(sum(r["goals"] for r in rows) + own, team["goals_scored"])
