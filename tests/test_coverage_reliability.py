"""Coverage policy and scope regressions using disposable in-memory records."""
import unittest

from backend.tactiq_ingest.coverage import coverage_status, events_usable, coverage_summary
from backend.tactiq_analytics.competition import match_facts, overview
from backend.tactiq_analytics.player_scouting import summarize
from backend.tactiq_analytics.sample_context import sample_context, compare_context
from backend.tactiq_analytics.scouting_trends import detect, validate_evidence
from backend.tactiq_analytics.opposition import contributors
from backend.tactiq_api.competition_service import leaderboard_page
from test_player_metrics import fixture


def trend_row(mid, status, shots=10):
    return {"match_id": mid, "source_coverage": status, "source_revision": "revision",
            "snapshot_fingerprint": "fingerprint", "metrics": {"shots": shots},
            "spatial": {"period_shots": None, "channels": {"complete": False},
                        "progression": {"complete": False}}}


def player_row(mid, status, value=1, appearance="confirmed"):
    return {"match_id": mid, "source_coverage": status, "appearance_status": appearance,
            "started": True, "substituted_on": False, "substituted_off": False,
            "playing_seconds": 5400, "metrics": {"goals": value, "goal_contribution": value}}


class CoverageReliabilityTests(unittest.TestCase):
    def test_source_states_and_zero(self):
        self.assertEqual(coverage_status(None, []), "unavailable")
        self.assertEqual(coverage_status({}, []), "unavailable")
        self.assertEqual(coverage_status({}, [{"event_id": "a"}]), "unverified")
        coverage = dict(version="source-counts-1", parsed_events=0, normalized_events=0,
                        unique_event_ids=0, retrieval="recorded", parsing="passed", normalization="passed")
        self.assertEqual(coverage_status({"coverage": coverage}, []), "source_reconciled")
        self.assertEqual(coverage_status({"coverage": coverage}, [{"event_id": "a"}]), "inconsistent")
        for status, expected in (("source_reconciled", True), ("unverified", True),
                                 ("inconsistent", False), ("unavailable", False), ("other", False)):
            self.assertEqual(events_usable({"event_coverage_status": status}), expected)
        self.assertFalse(events_usable(None))

    def test_competition_excludes_inconsistent_events(self):
        doc = fixture()
        doc["match"].update(date="2024-01-01", competition_id=1, season_id=2)
        good = match_facts(doc, {"event_coverage_status": "source_reconciled"})
        bad = match_facts(doc, {"event_coverage_status": "inconsistent"})
        self.assertIsNotNone(good["metrics"]["shots"])
        self.assertIsNone(bad["metrics"]["shots"])
        result = overview([good, bad])
        self.assertIsNone(result["metrics"]["shots"]["total"])
        self.assertEqual(result["metrics"]["shots"]["eligible_matches"], 1)
        self.assertEqual(result["coverage"]["incomplete_matches"], 1)
        self.assertEqual(result["coverage"]["event_count_known_matches"], 1)
        self.assertEqual(result["coverage"]["upstream_completeness"], "unknown")

    def test_recurrence_uses_only_eligible_observations(self):
        rows = [trend_row(i, "source_reconciled") for i in range(4)]
        rows.append(trend_row(4, "unverified", 0))
        findings = detect(1, rows)
        high = next(f for f in findings if f["rule_id"] == "high_shots")
        self.assertEqual(high["coverage"], {"eligible": 4, "selected": 5})
        self.assertNotIn(4, {e["match_id"] for e in high["evidence"]})
        rows[0]["source_coverage"] = "unverified"
        with self.assertRaises(ValueError):
            validate_evidence([high], rows)
        rows[0]["source_coverage"] = "source_reconciled"
        self.assertEqual(detect(1, rows + [trend_row(5, "inconsistent")]), [])
        self.assertEqual(detect(1, [trend_row(1, "source_reconciled", None),
                                    trend_row(2, "source_reconciled", None)]), [])
        zero = detect(1, [trend_row(1, "source_reconciled", 0), trend_row(2, "source_reconciled", 0)])
        self.assertTrue(any(f["rule_id"] == "low_shots" for f in zero))

    def test_player_appearance_and_per90_scope(self):
        rows = [player_row(1, "source_reconciled", 1), player_row(2, "source_reconciled", 2),
                player_row(3, "unverified", None), player_row(4, "source_reconciled", 99, "listed")]
        result = summarize(rows)
        self.assertEqual(result["participation"]["confirmed_appearances"], 3)
        self.assertIsNone(result["metrics"]["goals"]["total"])
        self.assertIsNone(result["exposure"]["per_90"]["goals"])
        self.assertEqual(result["findings"], [])
        rows[2]["metrics"]["goals"] = 0
        result = summarize(rows)
        self.assertEqual(result["metrics"]["goals"]["total"], 3)
        self.assertEqual(result["exposure"]["per_90"]["goals"], 1)
        rows[2]["appearance_status"] = "unknown"
        self.assertIsNone(summarize(rows)["exposure"]["per_90"]["goals"])

    def test_opposition_contributors_require_reconciled_appearances(self):
        rows = [dict(player_row(1, "source_reconciled", 2), player_name="Player")]
        self.assertEqual(len(contributors({11: rows})), 1)
        rows[0]["source_coverage"] = "unverified"
        self.assertEqual(contributors({11: rows}), [])

    def test_comparison_and_ranking_disclose_unknown(self):
        rows = [{"source_coverage": "source_reconciled", "observed_events": 0},
                {"source_coverage": "unverified", "observed_events": 4},
                {"source_coverage": "unavailable", "observed_events": None}]
        coverage = coverage_summary(rows)
        self.assertIsNone(coverage_summary([rows[2]])["observed_events"])
        self.assertEqual(coverage_summary([rows[0]])["observed_events"], 0)
        self.assertEqual(coverage["observed_events"], 4)
        self.assertEqual(coverage["event_count_known_matches"], 2)
        context = sample_context(rows, "team")
        quality = compare_context(context, context)
        self.assertEqual(quality["status"], "incomplete")
        self.assertTrue({"unknown_coverage", "incomplete_coverage"} <= {w["code"] for w in quality["warnings"]})
        items = [{"id": i, "metrics": {"goals_scored": v}, "source_coverage": coverage_summary([r])}
                 for i, v, r in ((1, 100, rows[1]), (2, 1, rows[0]))]
        page = leaderboard_page(items, "team")
        self.assertEqual([r["id"] for r in page["items"]], [2, 1])
        self.assertEqual([r["ranking_eligible"] for r in page["items"]], [True, False])


if __name__ == "__main__":
    unittest.main()
