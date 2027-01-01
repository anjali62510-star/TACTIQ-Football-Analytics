import json
import os
import sqlite3
import stat
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from backend.tactiq_ingest.intermediate import build_document, preflight
from backend.tactiq_ingest.intermediate_scope import MANIFEST_SHA256, load_selection
from backend.tactiq_ingest.source import REVISION


ROOT = Path(__file__).resolve().parents[1]
WORKER = ROOT / "tests" / "intermediate_crash_worker.py"


def ordinary_temp_root():
    if os.name != "nt":
        return None
    candidate = Path.home() / "AppData" / "Local" / "Temp"
    if not candidate.is_dir():
        raise RuntimeError("A normal local Windows temp directory is required for the guarded disk test")
    info = candidate.lstat()
    if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
        raise RuntimeError("The disk recovery test temp directory cannot be linked or a reparse point")
    return candidate


class PersistentCrashRecoveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.selection = load_selection()
        cls.context = preflight()
        cls.docs = [build_document(row["match_id"], cls.context)[0]
                    for row in cls.selection["matches"][:4]]

    def child(self, mode, database, expected_exit=0):
        env = os.environ.copy()
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        result = subprocess.run([sys.executable, "-B", str(WORKER), mode, str(database)],
                                cwd=ROOT, env=env, capture_output=True, text=True, timeout=120)
        self.assertEqual(result.returncode, expected_exit,
                         f"{mode} worker exit={result.returncode}; stderr={result.stderr}")
        return json.loads(result.stdout) if expected_exit == 0 else None

    @staticmethod
    def relation_counts(connection, match_ids):
        marks = ",".join("?" for _ in match_ids)
        names = ("matches", "lineups", "position_intervals", "events", "passes", "shots",
                 "substitutions", "event_links", "ingestion_runs")
        return {name: connection.execute(
            f'SELECT COUNT(*) FROM "{name}" WHERE match_id IN ({marks})', match_ids
        ).fetchone()[0] for name in names}

    def test_persistent_worker_crash_rolls_back_inflight_match_and_resumes(self):
        match_ids = [doc["match"]["match_id"] for doc in self.docs]
        with tempfile.TemporaryDirectory(prefix="tactiq-intermediate-crash-",
                                         dir=ordinary_temp_root()) as directory:
            database = Path(directory) / "crash-recovery.sqlite3"
            self.assertFalse(database.exists())

            # Three complete per-match transactions commit. The fourth match
            # is fully inserted inside its transaction, then the child process
            # exits abruptly before Session.commit reaches SQLite.
            self.child("crash", database, expected_exit=73)
            self.assertTrue(database.is_file())
            with closing(sqlite3.connect(database)) as connection:
                committed = {row[0] for row in connection.execute("SELECT match_id FROM matches")}
                ledger = {row[0] for row in connection.execute("SELECT match_id FROM ingestion_runs")}
                self.assertEqual(committed, set(match_ids[:3]))
                self.assertEqual(ledger, set(match_ids[:3]))
                self.assertNotIn(match_ids[3], committed)
                self.assertNotIn(match_ids[3], ledger)
                self.assertEqual(connection.execute(
                    "SELECT manifest_sha256, source_revision, selection_count FROM intermediate_identity"
                ).fetchone(), (MANIFEST_SHA256, REVISION, 36))

            resumed = self.child("resume", database)
            resumed_status = {row["match_id"]: row["status"] for row in resumed["results"]}
            self.assertEqual([resumed_status[mid] for mid in match_ids],
                             ["existing", "existing", "existing", "imported"])

            expected = {name: sum(len(doc[name]) if name != "matches" and name != "ingestion_runs" else 1
                                  for doc in self.docs)
                        for name in ("matches", "lineups", "position_intervals", "events", "passes",
                                     "shots", "substitutions", "event_links", "ingestion_runs")}
            with closing(sqlite3.connect(database)) as connection:
                self.assertEqual(self.relation_counts(connection, match_ids), expected)
                self.assertEqual(connection.execute(
                    "SELECT manifest_sha256, source_revision, selection_count FROM intermediate_identity"
                ).fetchone(), (MANIFEST_SHA256, REVISION, 36))
                self.assertEqual(connection.execute("PRAGMA integrity_check").fetchone()[0], "ok")
                self.assertEqual(connection.execute("PRAGMA foreign_key_check").fetchall(), [])

            repeated = self.child("repeat", database)
            self.assertTrue(all(row["status"] == "existing" for row in repeated["results"]))
            with closing(sqlite3.connect(database)) as connection:
                self.assertEqual(self.relation_counts(connection, match_ids), expected)
                self.assertEqual(connection.execute("PRAGMA integrity_check").fetchone()[0], "ok")
                self.assertEqual(connection.execute("PRAGMA foreign_key_check").fetchall(), [])

    def test_persistent_source_and_database_identity_mismatches_fail_closed(self):
        for mode in ("source-mismatch", "manifest-mismatch", "database-identity-mismatch"):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory(
                    prefix="tactiq-intermediate-guard-", dir=ordinary_temp_root()) as directory:
                database = Path(directory) / "guard.sqlite3"
                result = self.child(mode, database)
                self.assertIn("rejected", result)
                with closing(sqlite3.connect(database)) as connection:
                    self.assertEqual(connection.execute("SELECT COUNT(*) FROM matches").fetchone()[0], 0)
                    self.assertEqual(connection.execute("SELECT COUNT(*) FROM ingestion_runs").fetchone()[0], 0)
                    self.assertEqual(connection.execute("PRAGMA integrity_check").fetchone()[0], "ok")


if __name__ == "__main__":
    unittest.main()
