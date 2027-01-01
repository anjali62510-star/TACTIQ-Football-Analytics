"""Day 32 deterministic quality checks and read-only API tests."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from backend.tactiq_api.app import create_app
from backend.tactiq_api.analytics_service import load_snapshot
from backend.tactiq_db.session import make_engine, session_factory
from backend.tactiq_db.models import Base
from backend.tactiq_db.loader import load_match
from backend.tactiq_quality import engine, store
from test_loader import fixture


class QualityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.source = root / "source.sqlite3"
        self.quality = root / "quality.sqlite3"
        self.db_engine = make_engine("sqlite:///" + self.source.as_posix())
        Base.metadata.create_all(self.db_engine)
        self.factory = session_factory(self.db_engine)
        # Synthetic database confined to this test's temporary directory.
        with patch("backend.tactiq_db.isolation.verify_import_target"):
            load_match(self.factory, fixture())
        self.app = create_app(self.factory)
        self.app.state.quality_database = self.quality
        self.client = TestClient(self.app, raise_server_exceptions=False)
        self.base = "/api/v1/data-quality"

    def tearDown(self):
        self.client.close()
        self.db_engine.dispose()
        self.temp.cleanup()

    def checksum(self):
        return hashlib.sha256(self.source.read_bytes()).hexdigest()

    def test_coverage_and_empty_state(self):
        data = self.client.get(self.base + "/overview").json()
        self.assertEqual(data["counts"]["events"], 3)
        self.assertEqual(data["coverage"]["event_location"], {"present": 0, "total": 3})
        self.assertIsNone(data["latest_run"])
        self.assertIsNone(data["ingestion_status"])
        self.assertFalse(self.quality.exists())
        self.assertEqual(self.client.get(self.base + "/report").status_code, 404)

    def test_repeat_runs_persist_without_source_writes(self):
        before = self.checksum()
        first = self.client.post(self.base + "/validate").json()
        second = self.client.post(self.base + "/validate").json()
        self.assertNotEqual(first["run_id"], second["run_id"])
        for key in ("issues", "audits", "severity_counts"):
            a, b = first[key], second[key]
            if key == "issues":
                a = [{k:v for k,v in i.items() if k != "detected_at"} for i in a]
                b = [{k:v for k,v in i.items() if k != "detected_at"} for i in b]
            self.assertEqual(a, b)
        history = self.client.get(self.base + "/validation-runs").json()
        self.assertEqual(history["total"], 2)
        self.assertEqual(history["items"][0]["comparison"]["new"], 0)
        self.assertEqual(self.checksum(), before)
        with self.factory() as db:
            self.assertEqual(list(db.execute(__import__("sqlalchemy").text("PRAGMA integrity_check")))[0][0], "ok")
            self.assertEqual(list(db.execute(__import__("sqlalchemy").text("PRAGMA foreign_key_check"))), [])

    def test_rules_and_invalid_data_are_detected_without_mutation(self):
        with self.factory() as db:
            doc, source = load_snapshot(db, 7)
            doc["events"].append(dict(doc["events"][0]))
            doc["events"][0]["location"] = [121, 30]
            doc["events"][0]["timestamp"] = "bad"
            doc["events"][0]["player_id"] = 999
            doc["shots"][0]["xg"] = None
            doc["shots"][0]["outcome"] = {"name": "Unrecognized"}
            doc["passes"][0]["outcome"] = {"name": "Unrecognized"}
            before = json.dumps(doc, sort_keys=True)
            with patch.object(engine, "load_snapshots", return_value={7:(doc, source)}):
                report = engine.validate(db)
            self.assertEqual(json.dumps(doc, sort_keys=True), before)
        rules = {i["rule"] for i in report["issues"]}
        self.assertTrue({"duplicate_event", "event_location", "timestamp", "event_player",
                         "missing_xg", "shot_outcome", "pass_outcome"} <= rules)
        self.assertGreater(report["severity_counts"]["critical"], 0)

    def test_links_subtypes_and_metric_failures(self):
        with self.factory() as db:
            doc, source = load_snapshot(db, 7)
            doc["event_links"][0]["target_event_id"] = "missing"
            doc["passes"][0]["event_id"] = doc["shots"][0]["event_id"]
            failure = {"checks": {"team": {"status":"fail","failures":[{"context":"score"}]}}}
            with patch.object(engine, "load_snapshots", return_value={7:(doc, source)}), \
                 patch.object(engine, "verify_match", return_value=failure):
                report = engine.validate(db)
        self.assertTrue({"event_link","subtype_reference","metric_reconciliation"} <=
                        {i["rule"] for i in report["issues"]})

    def test_invalid_reference_and_database_integrity(self):
        import sqlite3
        from contextlib import closing
        with closing(sqlite3.connect(self.source)) as conn, conn:
            conn.execute("UPDATE events SET team_id=999 WHERE event_index=1")
        with self.factory() as db:
            report = engine.validate(db)
        self.assertIn("foreign_key", {i["rule"] for i in report["issues"]})

    def test_location_validation(self):
        for loc in ([0,0], [120,80], [1,2,3]):
            self.assertTrue(engine.valid_location(loc))
        for loc in (None, [], [-1,0], [0,81], [float("nan"),0], [True,0]):
            self.assertFalse(engine.valid_location(loc))

    def test_scoped_runs_filters_and_exports(self):
        run = self.client.post(self.base + "/validate?match_id=7").json()
        page = self.client.get(self.base + "/issues", params={"run_id":run["run_id"],
            "severity":"informational","limit":1,"offset":0}).json()
        self.assertLessEqual(len(page["items"]), 1)
        self.assertEqual(self.client.get(self.base + "/issues?severity=bad").status_code, 422)
        self.assertEqual(self.client.post(self.base + "/validate?match_id=999").status_code, 404)
        self.assertEqual(self.client.get(self.base + "/report?run_id=bad").status_code, 422)
        self.assertEqual(self.client.get(self.base + "/issues?limit=0").status_code, 422)
        response = self.client.get(self.base + "/report", params={"format":"csv","run_id":run["run_id"]})
        self.assertEqual(response.status_code, 200)
        self.assertIn("rules_version", response.text)
        self.assertIn("attachment", response.headers["content-disposition"])
        self.assertEqual(self.client.get(self.base + "/report?run_id=" + run["run_id"]).json(), run)

    def test_provenance_and_reliability(self):
        for path in ("competition/43","season/106","match/7","team/1","player/10",
                     "event/00000000-0000-0000-0000-000000000001"):
            response = self.client.get(self.base + "/provenance/" + path)
            self.assertEqual(response.status_code, 200, response.text)
            self.assertIsNotNone(response.json()["records"][0]["source"])
        self.assertEqual(self.client.get(self.base + "/provenance/event/invalid").status_code, 422)
        self.assertEqual(self.client.get(self.base + "/provenance/player/999").status_code, 404)
        self.client.post(self.base + "/validate")
        modules = self.client.get(self.base + "/reliability").json()["modules"]
        self.assertEqual(len(modules), 9)
        self.assertTrue(all(m["methodology"].endswith(".md") for m in modules))

    def test_missing_references_and_rule_catalog(self):
        with self.factory() as db:
            doc, source = load_snapshot(db, 7)
            doc["events"][0]["team_id"] = None
            doc["events"][0]["player_id"] = None
            with patch.object(engine, "load_snapshots", return_value={7:(doc, source)}):
                report = engine.validate(db)
        rules = {i["rule"] for i in report["issues"]}
        self.assertTrue({"missing_event_team", "missing_event_player"} <= rules)
        self.assertTrue(rules <= report["rules"].keys())

    def test_dashboard_does_not_execute_validation(self):
        with patch.object(engine, "validate", side_effect=AssertionError("Unexpected scan")):
            for endpoint in ("overview", "issues", "validation-runs", "reliability"):
                self.assertEqual(self.client.get(self.base + "/" + endpoint).status_code, 200)
        self.assertFalse(self.quality.exists())

    def test_report_storage_cannot_be_source(self):
        self.app.state.quality_database = self.source
        before = self.checksum()
        response = self.client.post(self.base + "/validate")
        self.assertEqual(response.status_code, 500)
        self.assertEqual(self.checksum(), before)

    def test_compare_requires_same_scope_and_version(self):
        a = {"run_id":"a","rules_version":"1","match_ids":[7],"issues":[{"id":"x","count":1}]}
        b = {"run_id":"b","rules_version":"1","match_ids":[7],"issues":[{"id":"x","count":2}]}
        self.assertEqual(store.compare_runs(b,a)["changed"], 1)
        self.assertIsNone(store.compare_runs({**b,"match_ids":[8]},a))
        self.assertIsNone(store.compare_runs({**b,"rules_version":"2"},a))


if __name__ == "__main__":
    unittest.main()
