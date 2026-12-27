"""Verify advanced evidence against local StatsBomb snapshots."""
import copy
import json
import math
from pathlib import Path
import unittest

from backend.tactiq_insights import generate
from backend.tactiq_insights.advanced_thresholds import AdvancedThresholds
from backend.tactiq_insights.channels import channel, channel_summary, lane, add_channel_insights
from backend.tactiq_insights.periods import add_period_insights
from backend.tactiq_insights.progression import start_zone, progression_summary, add_progression_insights
from backend.tactiq_analytics.passing import build_pass_map, summarize
from backend.tactiq_analytics.shot_map import build_shot_map
from backend.tactiq_analytics.shots import summarize as shots_summary

ROOT = Path(__file__).resolve().parents[1] / "data" / "processed"
IDS = (3869685, 3869519, 8658)


def collect(function, *args):
    out = []
    def emit(*a, **kw):
        out.append((a, kw))
    function(*args, emit)
    return out


class AdvancedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        paths = [ROOT / str(mid) / "canonical-v2.json" for mid in IDS]
        if not all(p.exists() for p in paths):
            raise unittest.SkipTest("Three local snapshots required")
        cls.docs = [json.loads(p.read_text(encoding="utf-8-sig")) for p in paths]
        cls.results = [generate(d, events_complete=True) for d in cls.docs]
        cls.shots = [build_shot_map(d, events_complete=True) for d in cls.docs]
        cls.passes = [build_pass_map(d, events_complete=True) for d in cls.docs]

    def test_real_rules_and_determinism(self):
        rules = set()
        for d, result in zip(self.docs, self.results):
            self.assertEqual(result, generate(d, events_complete=True))
            ids = [i["insight_id"] for i in result["insights"]]
            self.assertEqual(len(ids), len(set(ids)))
            rules.update(i["rule_id"] for i in result["insights"])
            self.assertTrue(all(i["methodology"] for i in result["insights"]))
        self.assertTrue({"team_half_shot_change", "team_half_xg_change", "pass_channel_concentration",
            "progressive_team_gap", "progressive_zone_share", "progressive_half_change",
            "player_progressive_volume"} <= rules)

    def test_period_evidence_and_missing_xg(self):
        for d, shots, result in zip(self.docs, self.shots, self.results):
            for i in result["insights"]:
                if i["rule_id"] not in ("team_half_shot_change", "team_half_xg_change"):
                    continue
                for e in i["evidence"]:
                    rows = [r for r in shots["records"] if r["team_id"] == e["entity_id"] and r["period"] == e["period"]]
                    expected = shots_summary(rows, complete=True)[e["metric"]]
                    self.assertAlmostEqual(e["value"], expected)
                    self.assertTrue(set(e["event_ids"]) <= {r["event_id"] for r in rows})
        broken = copy.deepcopy(self.shots[0])
        broken["records"][0]["xg"] = None
        tid = broken["records"][0]["team_id"]
        out = collect(add_period_insights, broken, AdvancedThresholds(half_xg_gap=.001, half_min_shots=1))
        self.assertFalse(any(a[0] == "team_half_xg_change" and kw["team_id"] == tid for a, kw in out))
        self.assertEqual(collect(add_period_insights, dict(broken, coverage_complete=False), AdvancedThresholds()), [])

    def test_channel_boundaries_and_real_distribution(self):
        self.assertEqual([lane(x) for x in (0, 80/3, 160/3, 80)], ["left", "central", "right", "right"])
        self.assertEqual([start_zone(x) for x in (0, 40, 80, 120)], ["defensive", "middle", "attacking", "attacking"])
        self.assertIsNone(channel({"start_location": None, "end_location": [10, 10]}))
        for passes, result in zip(self.passes, self.results):
            for i in result["insights"]:
                if not i["rule_id"].startswith("pass_channel_"):
                    continue
                for tid in {v["entity_id"] for v in i["distribution"]}:
                    rows = [r for r in passes["records"] if r["team_id"] == tid]
                    mapped = [r for r in rows if r["start_location"] and r["end_location"]]
                    dist = [v for v in i["distribution"] if v["entity_id"] == tid]
                    self.assertEqual(len(dist), 9)
                    self.assertEqual(sum(v["count"] for v in dist), len(mapped))
                    for v in dist:
                        group = [r for r in mapped if channel(r) == v["zone"]]
                        self.assertEqual(v["count"], len(group))
                        self.assertEqual(v["completed"], None if any(r["outcome"] == "unknown" for r in group)
                                         else sum(r["outcome"] == "complete" for r in group))
                        self.assertAlmostEqual(v["share"], len(group)/len(mapped))

    def test_channel_threshold_and_incomplete_coverage(self):
        rows = copy.deepcopy(self.passes[0]["records"])
        tid = rows[0]["team_id"]
        team = [r for r in rows if r["team_id"] == tid]
        s = channel_summary(team)
        share = max(g["attempts"] for g in s["channels"].values()) / s["mapped"]
        def rules(bound, data):
            return collect(add_channel_insights, {"coverage_complete": True, "records": data}, [tid],
                           AdvancedThresholds(channel_share=bound))
        self.assertTrue(rules(share, team))
        self.assertFalse(rules(math.nextafter(share, 1), team))
        team[0]["start_location"] = None
        out = rules(.01, team)
        self.assertFalse(out[0][1]["coverage_complete"])
        for r in team: r["start_location"] = None
        self.assertFalse(rules(.01, team))

    def test_progression_reconciliation(self):
        for passes, result in zip(self.passes, self.results):
            for i in result["insights"]:
                if i["rule_id"] not in ("progressive_zone_share", "progressive_half_change",
                        "player_progressive_volume", "player_progressive_share", "progressive_team_gap"):
                    continue
                for e in i["evidence"]:
                    rows = [r for r in passes["records"] if r["team_id"] == e["entity_id"] or r["player_id"] == e["entity_id"]]
                    if e["period"]: rows = [r for r in rows if r["period"] == e["period"]]
                    m, zones = progression_summary(rows)
                    if e["metric"] == "zone_progressive_passes":
                        self.assertEqual(e["value"], len(zones[e["zone"]]))
                    elif e["metric"] == "team_progressive_passes":
                        self.assertEqual(e["value"], m["progressive_passes"])
                    elif e["metric"] in m:
                        self.assertEqual(e["value"], m[e["metric"]])
                    self.assertTrue(set(e["event_ids"]) <= {r["event_id"] for r in rows})

    def test_unknown_progression_is_never_zero(self):
        rows = copy.deepcopy(self.passes[1]["records"])
        for r in rows: r["progressive"] = None
        out = collect(add_progression_insights, {"coverage_complete": True, "records": rows},
                      sorted({r["team_id"] for r in rows}), AdvancedThresholds())
        self.assertEqual(out, [])
        m = summarize(rows)
        self.assertIsNone(m["progressive_passes"])
        self.assertEqual(m["progressive_unknown"], len(rows))
        for kw in ({"channel_share": 2}, {"half_min_shots": 0}, {"half_xg_gap": float("nan")}):
            with self.assertRaises(ValueError): AdvancedThresholds(**kw)

    def test_comparison_and_player_share_rules(self):
        rows = self.passes[1]["records"]
        teams = sorted({r["team_id"] for r in rows})
        t = AdvancedThresholds(channel_gap=.001, player_progression_min_attempts=1,
            player_progression_count=1, player_progression_team_min=1, player_progression_share=.01)
        channels = collect(add_channel_insights, self.passes[1], teams, t)
        gap = next((a, kw) for a, kw in channels if a[0] == "pass_channel_gap")
        self.assertEqual(len(gap[1]["distribution"]), 18)
        progression = collect(add_progression_insights, self.passes[1], teams, t)
        share = next((a, kw) for a, kw in progression if a[0] == "player_progressive_share")
        evidence = {e["metric"]: e["value"] for e in share[0][4]}
        self.assertAlmostEqual(evidence["team_progressive_share"],
            evidence["progressive_passes"] / evidence["team_progressive_passes"])
        self.assertIsNotNone(share[1]["player_id"])