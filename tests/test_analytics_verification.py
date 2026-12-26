"""Cross-module verification and failure reporting tests."""
import copy
import json
import unittest
from pathlib import Path
from unittest.mock import patch

from backend.tactiq_analytics.quality import verify_match
from backend.tactiq_analytics.shots import calculate_shot_analytics
from backend.tactiq_analytics.passing import calculate_passing_analytics
from test_player_metrics import fixture


class AnalyticsVerificationTests(unittest.TestCase):
    def test_consistent_fixture_and_repeatability(self):
        d = fixture()
        before = copy.deepcopy(d)
        result = verify_match(d, events_complete=True)
        self.assertEqual(result, verify_match(d, events_complete=True))
        self.assertEqual(d, before)
        self.assertTrue(all(c["status"] in ("pass", "partial") and not c["failures"]
                            for c in result["checks"].values()))

    def test_score_discrepancy_is_reported(self):
        d = fixture()
        d["match"]["home_score"] = 9
        r = verify_match(d, events_complete=True)
        self.assertEqual(r["checks"]["team"]["status"], "fail")
        self.assertTrue(r["checks"]["team"]["failures"])
        self.assertIn("Event goals differ from recorded match score.", r["warnings"])

    def test_incorrect_rates_are_detected(self):
        def wrong_shots(*args, **kwargs):
            result = calculate_shot_analytics(*args, **kwargs)
            result["match"]["metrics"]["conversion_pct"] = 999
            return result

        def wrong_passes(*args, **kwargs):
            result = calculate_passing_analytics(*args, **kwargs)
            result["match"]["completion_pct"] = 999
            return result

        with patch("backend.tactiq_analytics.quality.calculate_shot_analytics", side_effect=wrong_shots), \
             patch("backend.tactiq_analytics.quality.calculate_passing_analytics", side_effect=wrong_passes):
            checks = verify_match(fixture(), events_complete=True)["checks"]
        self.assertEqual(checks["shot"]["status"], "fail")
        self.assertEqual(checks["passing"]["status"], "fail")

    def test_incomplete_data_is_not_a_pass(self):
        r = verify_match(fixture(), events_complete=False)
        self.assertTrue(all(c["status"] != "pass" for c in r["checks"].values()))
        self.assertTrue(r["unavailable_metrics"])

    def test_three_real_snapshots(self):
        root = Path(__file__).resolve().parents[1] / "data" / "processed"
        paths = [root / str(mid) / "canonical-v2.json" for mid in (3869519, 3869685, 8658)]
        if not all(p.is_file() for p in paths):
            self.skipTest("Local canonical snapshots not present")
        for path in paths:
            with self.subTest(match=path.parent.name):
                d = json.loads(path.read_text(encoding="utf-8-sig"))
                r = verify_match(d, events_complete=True)
                self.assertEqual(r["source_events"], len(d["events"]))
                for name, check in r["checks"].items():
                    self.assertEqual(check["status"], "pass", (name, check["failures"]))
                    self.assertGreater(check["checked"], 0)
                self.assertTrue(any("Unclassified pass outcomes" in w for w in r["warnings"]))
                self.assertTrue(any("Progressive total" in w for w in r["unavailable_metrics"]))
