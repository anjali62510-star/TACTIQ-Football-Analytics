"""Regression tests for evidence lineage and source completeness."""
import asyncio
import copy
import json
import os
from pathlib import Path
import unittest

from backend.tactiq_analytics.team import calculate_team_metrics
from backend.tactiq_insights import generate
from backend.tactiq_explanations.evidence import build_packet, confidence
from backend.tactiq_explanations.verification import source_checks, structure_checks
from backend.tactiq_explanations.service import explain, RequestGuard
from backend.tactiq_explanations.contracts import ExplanationError
from backend.tactiq_explanations.provider import AIConfig

ROOT = Path(__file__).resolve().parents[1] / "data" / "processed"


def source_for(doc):
    return dict(source_revision=doc["provenance"]["events"]["revision"],
                snapshot_fingerprint=doc["input_fingerprint"], canonical_version=doc["canonical_version"])


class EvidenceIntegrityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = ROOT / "3869685" / "canonical-v2.json"
        if not path.exists():
            raise unittest.SkipTest("Local canonical snapshot required")
        cls.doc = json.loads(path.read_text(encoding="utf-8-sig"))
        cls.source = source_for(cls.doc)
        cls.insights = generate(cls.doc, events_complete=True)["insights"]
        cls.insight = next(i for i in cls.insights if i["rule_id"] == "team_half_xg_change")

    def test_genuine_and_numeric_tampering(self):
        packet = build_packet(self.doc, self.source, self.insight)
        self.assertIsNotNone(packet)
        for metric in ("shots", "xg"):
            changed = copy.deepcopy(self.insight)
            next(r for r in changed["evidence"] if r["metric"] == metric)["value"] = 999999
            self.assertIsNone(build_packet(self.doc, self.source, changed))

    def test_scope_identity_and_provenance(self):
        for field, value in (("match_id", 0), ("team_id", 0), ("player_id", 999999999)):
            self.assertIsNone(build_packet(self.doc, self.source, dict(self.insight, **{field: value})))
        for field in ("entity_id", "event_ids"):
            changed = copy.deepcopy(self.insight)
            changed["evidence"][0][field] = [ "invalid" ] if field == "event_ids" else 999999999
            self.assertIsNone(build_packet(self.doc, self.source, changed))
        for field in ("snapshot_fingerprint", "source_revision"):
            self.assertIsNone(build_packet(self.doc, dict(self.source, **{field: "0" * 64}), self.insight))

    def test_missing_values_are_not_zero(self):
        changed = copy.deepcopy(self.doc)
        shot = changed["shots"][0]
        shot["xg"] = None
        team = next(e["team_id"] for e in changed["events"] if e["event_id"] == shot["event_id"])
        result = calculate_team_metrics(changed, events_complete=True)
        self.assertIsNone(next(t["xg"] for t in result["teams"] if t["team_id"] == team))
        altered = copy.deepcopy(self.insight)
        altered["evidence"][0]["value"] = None
        self.assertIsNone(build_packet(self.doc, self.source, altered))
        altered["evidence"][0]["value"] = 0
        self.assertIsNone(build_packet(self.doc, self.source, altered))

    def test_structure_and_authoritative_counts(self):
        info = structure_checks(self.doc)
        self.assertEqual(info["event_coverage"], "unverified")
        n = len(self.doc["events"])
        self.assertEqual(structure_checks(self.doc, n)["event_coverage"], "verified")
        self.assertIsNone(structure_checks(self.doc, n + 1))
        changed = copy.deepcopy(self.doc)
        changed["events"].append(changed["events"][0])
        self.assertIsNone(structure_checks(changed))
        changed = copy.deepcopy(self.doc)
        changed["event_links"][0]["target_event_id"] = "missing"
        self.assertIsNone(structure_checks(changed))
        self.assertTrue(source_checks(self.doc, self.source)["provenance_present"])

    def test_packet_preserves_scope_and_rejects_inconsistent_source(self):
        packet = build_packet(self.doc, self.source, self.insight)
        self.assertEqual(packet["source_coverage"], "unverified")
        self.assertEqual(packet["upstream_completeness"], "unknown")
        self.assertEqual(packet["observed_events"], len(self.doc["events"]))
        self.assertEqual(packet["claim_scope"], "single_match")
        self.assertIsNone(build_packet(self.doc, dict(self.source, event_coverage_status="inconsistent"), self.insight))

    def test_single_match_confidence_is_limited(self):
        packet = build_packet(self.doc, self.source, self.insight)
        packet["sample_size"] = 300
        packet["evidence"] = packet["evidence"] * 30
        self.assertEqual(packet["claim_scope"], "single_match")
        self.assertEqual(confidence(packet), "Limited")
        packet["coverage_complete"] = False
        self.assertEqual(confidence(packet), "Limited")

    def test_other_match_evidence_cannot_be_pooled(self):
        path = ROOT / "3869519" / "canonical-v2.json"
        if not path.exists():
            self.skipTest("Second canonical snapshot required")
        other = json.loads(path.read_text(encoding="utf-8-sig"))
        other_insights = generate(other, events_complete=True)["insights"]
        candidate = next(i for i in other_insights if i["sample_size"] >= 3)
        self.assertIsNone(build_packet(self.doc, self.source, candidate))
        self.assertIsNotNone(build_packet(other, source_for(other), candidate))

    def test_provider_failures_leave_deterministic_insights_available(self):
        class Failing:
            name, model = "test", "test"
            def __init__(self, mode):
                self.mode = mode
            async def select(self, packet, allowed):
                if self.mode == "timeout":
                    await asyncio.sleep(1)
                if self.mode == "error":
                    raise RuntimeError("test failure")
                return {"insight_id": "invalid"}
        before = copy.deepcopy(self.insight)
        for mode, status in (("timeout", 504), ("error", 502), ("invalid", 502)):
            with self.assertRaises(ExplanationError) as err:
                asyncio.run(explain(self.doc, self.source, self.insight, Failing(mode),
                    AIConfig("test", "test", .01, 6), RequestGuard()))
            self.assertEqual(err.exception.status, status)
        self.assertEqual(before, self.insight)
        self.assertIn(before, generate(self.doc, events_complete=True)["insights"])

    def test_world_cup_and_optional_pilot(self):
        paths = list(ROOT.glob("*/canonical-v2.json"))
        pilot_path = os.environ.get("TACTIQ_TEST_PILOT_CANONICAL")
        if pilot_path:
            paths.append(Path(pilot_path))
        for path in paths:
            with self.subTest(match=path.parent.name):
                doc = json.loads(path.read_text(encoding="utf-8-sig"))
                insights = generate(doc, events_complete=True)["insights"]
                source = source_for(doc)
                self.assertTrue(any(build_packet(doc, source, i) is not None
                                    for i in insights if i["sample_size"] >= 3 and len(i["evidence"]) <= 24))
