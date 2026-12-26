"""Passing analytics, network and spatial tests."""
import json
import unittest
from pathlib import Path

from backend.tactiq_analytics.pass_rules import normalize_location, progressive_pass
from backend.tactiq_analytics.passing import build_pass_map, calculate_passing_analytics
from backend.tactiq_analytics.passing_network import build_passing_network
from backend.tactiq_analytics.player import calculate_player_metrics
from backend.tactiq_analytics.shot_map import build_shot_map
from backend.tactiq_analytics.team import calculate_team_metrics


def fixture():
    d = {"match": {"match_id": 7, "home_team_id": 1, "away_team_id": 2,
                   "home_score": 0, "away_score": 0},
         "teams": [{"team_id": 1, "name": "A"}, {"team_id": 2, "name": "B"}],
         "players": [{"player_id": p, "name": str(p)} for p in (11, 12, 13, 21, 22)],
         "lineups": [{"match_id": 7, "team_id": 1 if p < 20 else 2, "player_id": p}
                     for p in (11, 12, 13, 21, 22)],
         "events": [], "passes": [], "shots": [], "substitutions": [], "position_intervals": [],
         "event_links": []}

    def add(src, dst, team, outcome=None, start=None, end=None, period=1, attrs=None):
        eid = str(len(d["events"]) + 1)
        d["events"].append({"match_id": 7, "event_id": eid, "event_index": int(eid),
                            "event_type_name": "Pass", "team_id": team, "player_id": src,
                            "period": period, "location": start})
        d["passes"].append({"match_id": 7, "event_id": eid, "recipient_id": dst,
                            "outcome": {"name": outcome} if outcome is not None else None,
                            "end_location": end, "attributes": attrs or {}})
        return eid

    add(11, 12, 1, start=[20, 40], end=[50, 40], attrs={"cross": True})
    add(11, 12, 1, start=[50, 30], end=[65, 30], attrs={"technique": {"name": "Through Ball"},
                                                          "shot_assist": True})
    add(12, 11, 1, start=[65, 20], end=[75, 20], period=2)
    add(11, None, 1, start=[70, 20], end=[80, 20])
    add(11, 11, 1, start=[70, 20], end=[80, 20])
    add(None, 12, 1, start=[70, 20], end=[80, 20])
    add(12, 11, 1, "Incomplete", start=[20, 20], end=[60, 20])
    add(12, None, 1, "Unknown", start=[20, 20], end=[60, 20])
    add(21, 22, 2, start=[80, 10], end=[90, 10], period=2)
    add(21, 22, 2, start=[80, 10], end=[90, 10], period=5)
    return d


class PassingTests(unittest.TestCase):
    def test_classification_and_summaries(self):
        r = calculate_passing_analytics(fixture(), events_complete=True)
        m = r["match"]
        self.assertEqual([m[k] for k in ("attempts", "completed", "incomplete", "unknown")], [9, 7, 1, 1])
        self.assertEqual(m["completion_pct"], 87.5)
        self.assertEqual((m["key_passes"], m["crosses"], m["through_balls"]), (1, 1, 1))
        self.assertEqual(m["progressive_identified"], 7)
        self.assertIsNone(m["progressive_passes"])
        self.assertEqual([x["metrics"]["attempts"] for x in r["periods"]], [7, 2])
        self.assertEqual(calculate_passing_analytics(fixture(), events_complete=True,
                                                     team_id=2, period=2)["match"]["attempts"], 1)

    def test_direction_and_thresholds(self):
        for start, end, expected in (([20, 10], [50, 10], True), ([20, 10], [49, 10], False),
                                     ([50, 20], [65, 20], True), ([50, 20], [64, 20], False),
                                     ([70, 20], [80, 20], True), ([70, 20], [79, 20], False),
                                     ([90, 20], [70, 20], False)):
            with self.subTest(start=start, end=end):
                self.assertEqual(progressive_pass(start, end, "complete"), expected)
                reverse = lambda p: [120 - p[0], 80 - p[1]]
                self.assertEqual(progressive_pass(reverse(start), reverse(end), "complete",
                                                  "right_to_left"), expected)
        self.assertEqual(normalize_location([10, 20], "right_to_left"), [110, 60])
        self.assertIsNone(progressive_pass([10, 20], [50, 20], "complete", None))
        self.assertIsNone(progressive_pass(None, [50, 20], "complete"))
        self.assertIsNone(progressive_pass([10, 20], [50, 20], "unknown"))
        self.assertFalse(progressive_pass(None, None, "incomplete"))
        with self.assertRaises(ValueError):
            normalize_location([1, 2], "guessed")

    def test_network_edges_and_nodes(self):
        n = build_passing_network(fixture(), events_complete=True, team_id=1)
        edges = {(e["source_player_id"], e["recipient_player_id"]): e["completed_passes"] for e in n["edges"]}
        self.assertEqual(edges, {(11, 12): 2, (12, 11): 1})
        t = n["teams"][0]
        self.assertEqual((t["completed_passes"], t["network_passes"]), (6, 3))
        self.assertEqual(t["excluded"], {"missing_passer": 1, "missing_recipient": 1, "self_pass": 1})
        p = next(p for p in n["nodes"] if p["player_id"] == 11)
        self.assertEqual((p["completed_passes_sent"], p["network_sent"],
                          p["completed_passes_received"], p["network_involvement"]), (4, 2, 1, 3))
        self.assertEqual(p["origin_samples"], 4)
        self.assertAlmostEqual(p["average_pass_origin"][0], 52.5)
        self.assertAlmostEqual(n["edges"][0]["team_completed_share"], 2 / 6)

    def test_map_missing_and_invalid(self):
        d = fixture()
        d["events"][0]["location"] = [121, 40]
        d["passes"][0]["end_location"] = None
        r = build_pass_map(d, events_complete=True, team_id=1, period=1)
        row = r["records"][0]
        self.assertEqual(row["source_start_location"], [121, 40])
        self.assertIsNone(row["start_location"])
        self.assertIsNone(row["end_location"])
        self.assertIsNone(row["progressive"])
        self.assertTrue(r["warnings"])
        d["passes"][0]["recipient_id"] = 21
        with self.assertRaises(ValueError):
            build_pass_map(d, events_complete=True)
        d = fixture()
        d["events"][0]["player_id"] = 21
        with self.assertRaises(ValueError):
            build_pass_map(d, events_complete=True)
        with self.assertRaises(ValueError):
            build_pass_map(fixture(), events_complete=True, period=5)

    def test_incomplete_coverage(self):
        d = fixture()
        d["passes"].pop(0)
        a = calculate_passing_analytics(d, events_complete=True)
        self.assertFalse(a["coverage_complete"])
        self.assertIsNone(a["match"]["attempts"])
        n = build_passing_network(d, events_complete=True)
        self.assertEqual(n["edges"], [])
        self.assertIsNone(n["nodes"][0]["network_involvement"])
        self.assertEqual(build_pass_map(fixture(), events_complete=False)["records"], [])

    def test_real_snapshots(self):
        root = Path(__file__).resolve().parents[1] / "data" / "processed"
        paths = [root / str(mid) / "canonical-v2.json" for mid in (3869685, 3869519, 8658)]
        if not all(p.is_file() for p in paths):
            self.skipTest("Local canonical snapshots not present")
        for path in paths:
            with self.subTest(match=path.parent.name):
                d = json.loads(path.read_text(encoding="utf-8-sig"))
                a = calculate_passing_analytics(d, events_complete=True)
                n = build_passing_network(d, events_complete=True)
                teams = calculate_team_metrics(d, events_complete=True)["teams"]
                players = calculate_player_metrics(d, events_complete=True)
                shot_map = build_shot_map(d, events_complete=True)["records"]
                shot_ids = {s["event_id"] for s in shot_map}
                pass_ids = {p["event_id"] for p in build_pass_map(d, events_complete=True)["records"]}
                self.assertTrue(all(l["event_id"] in shot_ids and l["target_event_id"] in pass_ids
                                    for l in d["event_links"] if l["kind"] == "key_pass"
                                    and l["event_id"] in shot_ids))
                self.assertEqual(sum(p["metrics"]["attempts"] for p in a["periods"]), a["match"]["attempts"])
                for t in teams:
                    tid = t["team_id"]
                    m = next(x["metrics"] for x in a["teams"] if x["team_id"] == tid)
                    for key, old in (("attempts", "passes_attempted"), ("completed", "completed_passes"),
                                     ("incomplete", "incomplete_passes"), ("unknown", "unclassified_passes"),
                                     ("completion_pct", "pass_completion_pct")):
                        self.assertEqual(m[key], t[old], (tid, key))
                    pr = [p["metrics"] for p in players["players"] + players["unattributed"] if p["team_id"] == tid]
                    self.assertEqual(sum(p["key_passes"] for p in pr), m["key_passes"])
                    nt = next(x for x in n["teams"] if x["team_id"] == tid)
                    edges = [e for e in n["edges"] if e["team_id"] == tid]
                    nodes = [p for p in n["nodes"] if p["team_id"] == tid]
                    self.assertEqual(sum(e["completed_passes"] for e in edges), nt["network_passes"])
                    self.assertEqual(nt["network_passes"] + sum(nt["excluded"].values()), m["completed"])
                    self.assertEqual(sum(p["network_involvement"] for p in nodes), 2 * nt["network_passes"])
