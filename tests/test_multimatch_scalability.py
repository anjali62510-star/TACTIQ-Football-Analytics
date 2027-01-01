"""Phase 3 safeguards with isolated inputs and SQLite sessions."""
import concurrent.futures
import copy
import os
import unittest
from unittest.mock import patch

from sqlalchemy import create_engine, insert, MetaData, Table, Column, Integer
from sqlalchemy.orm import Session

from backend.tactiq_analytics.selection import configured_limit, validate_selection
from backend.tactiq_analytics.scouting_trends import detect, validate_evidence
from backend.tactiq_api import analytics_service
from backend.tactiq_api.snapshot_scope import snapshot_request, current, calculated
from backend.tactiq_ingest.coverage import validate_coverage, coverage_status


class SelectionTests(unittest.TestCase):
    def test_windows_and_limits(self):
        with patch.dict(os.environ, {"TACTIQ_ANALYTICAL_MATCH_LIMIT": "200"}):
            for size in (100, 132):
                self.assertEqual(len(validate_selection(range(size))), size)
            self.assertEqual(validate_selection(range(132), [8, 2]), {8, 2})
            for ids in ([2, 2], [999], []):
                with self.assertRaises(ValueError):
                    validate_selection(range(132), ids)
        with patch.dict(os.environ, {"TACTIQ_ANALYTICAL_MATCH_LIMIT": "100"}):
            with self.assertRaises(ValueError):
                validate_selection(range(132))
        for limit in ("0", "501", "invalid"):
            with patch.dict(os.environ, {"TACTIQ_ANALYTICAL_MATCH_LIMIT": limit}):
                with self.assertRaises(ValueError):
                    configured_limit()

    def test_pagination_does_not_define_selection(self):
        available = list(range(132))
        page = available[20:40]
        self.assertEqual(len(page), 20)
        self.assertEqual(validate_selection(available), set(available))
        with self.assertRaises(ValueError):
            validate_selection(available[:-1], [131])


class RecurrenceTests(unittest.TestCase):
    def row(self, mid, shots):
        return {"match_id": mid, "source_coverage": "source_reconciled",
                "source_revision": "rev", "snapshot_fingerprint": str(mid),
                "metrics": {"shots": shots, "xg": None, "tackles": None, "interceptions": None},
                "spatial": {"period_shots": None, "channels": {"complete": False},
                            "progression": {"complete": False}}}

    def test_coverage_and_evidence(self):
        rows = [self.row(1, 12), self.row(2, 11)]
        self.assertEqual(detect(1, rows[:1]), [])
        findings = detect(1, rows)
        self.assertEqual(findings[0]["qualification"], "repeated_observation")
        self.assertEqual(findings[0]["confidence"], "descriptive")
        self.assertEqual(detect(1, rows + [self.row(3, None)]), [])
        damaged = copy.deepcopy(findings)
        damaged[0]["evidence"][0]["value"] += 1
        with self.assertRaises(ValueError):
            validate_evidence(damaged, rows)
        damaged = copy.deepcopy(findings)
        damaged[0]["evidence"][0]["matches_rule"] = False
        with self.assertRaises(ValueError):
            validate_evidence(damaged, rows)
        damaged = copy.deepcopy(findings)
        damaged[0]["evidence"][0]["event_ids"] = ["wrong"]
        with self.assertRaises(ValueError):
            validate_evidence(damaged, rows)
        with self.assertRaises(ValueError):
            detect(1, rows + rows[:1])


class CoverageTests(unittest.TestCase):
    def test_counts_are_reconciliation_only(self):
        events = [{"event_id": "a"}, {"event_id": "b"}]
        provenance = {"events": {"sha256": "a"*64}}
        coverage = dict(version="source-counts-1", match_id=7, retrieval="recorded",
                        parsing="passed", normalization="passed", parsed_events=2,
                        normalized_events=2, unique_event_ids=2, source_sha256="a"*64,
                        authoritative_expected_events=None)
        self.assertEqual(validate_coverage(coverage, 7, events, provenance), "source_reconciled")
        self.assertEqual(coverage_status({}, events), "unverified")
        self.assertEqual(coverage_status({"coverage": {}}, events), "inconsistent")
        self.assertEqual(coverage_status({"coverage": "partial"}, events), "inconsistent")
        self.assertEqual(coverage_status({"coverage": dict(coverage, parsed_events=True)}, events), "inconsistent")
        self.assertEqual(coverage_status({"coverage": coverage}, events), "source_reconciled")
        self.assertEqual(coverage_status({"coverage": coverage}, events[:1]), "inconsistent")
        for invalid in (events[:1], [events[0], events[0]]):
            with self.assertRaises(ValueError):
                validate_coverage(coverage, 7, invalid, provenance)
        with self.assertRaises(ValueError):
            validate_coverage(dict(coverage, authoritative_expected_events=2), 7, events, provenance)


class SnapshotTests(unittest.TestCase):
    def test_hits_invalidation_and_equivalence(self):
        engine = create_engine("sqlite://")
        table = Table("test_rows", MetaData(), Column("id", Integer, primary_key=True))
        table.metadata.create_all(engine)
        calls = []
        def load(session, ids):
            session.execute(table.select())
            calls.extend(ids)
            return {mid: ({"id": mid}, None) for mid in ids}
        @snapshot_request
        def run(session):
            first = analytics_service.load_snapshots(session, [1, 2])
            again = analytics_service.load_snapshots(session, [2, 1])
            self.assertEqual(first, again)
            self.assertEqual((current().hits, current().misses), (2, 2))
            session.execute(insert(table), {"id": 1})
            self.assertEqual(analytics_service.load_snapshots(session, [1]), {1: ({"id": 1}, None)})
            session.commit()
            analytics_service.load_snapshots(session, [2])
            session.rollback()
            analytics_service.load_snapshots(session, [2])
            obj = first[1][0]
            self.assertEqual(calculated(obj, True, "test", lambda: 3), 3)
            self.assertEqual(calculated(obj, True, "test", lambda: 9), 3)
        with patch.object(analytics_service, "_load_snapshots", side_effect=load):
            with Session(engine) as session:
                run(session)
            self.assertEqual(calls, [1, 2, 1, 2, 2])
            self.assertIsNone(current())
        engine.dispose()

    def test_thread_scopes_are_independent(self):
        @snapshot_request
        def run(value):
            scope = current()
            scope.items[value] = value
            return list(scope.items)
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            self.assertEqual(list(pool.map(run, range(12))), [[i] for i in range(12)])
