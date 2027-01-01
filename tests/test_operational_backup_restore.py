"""Backup/restore tests touch only new files in a managed temporary directory."""
import hashlib
import os
import shutil
import sqlite3
import stat
import tempfile
import unittest
from pathlib import Path

from backend.tactiq_db.backup import (
    BackupVerificationError,
    backup_database,
    restore_database,
    verify_intermediate_database,
)
from backend.tactiq_ingest.intermediate_scope import MANIFEST_SHA256, load_selection
from backend.tactiq_ingest.source import REVISION


PILOT_ROOT = Path(r"C:\Users\Anjali\Projects\TACTIQ-pilots\wsl-2023-24-4b73468")
SOURCE_DB = PILOT_ROOT / "databases" / "intermediate-36.sqlite3"


def file_sha256(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def ordinary_temp_root():
    if os.name != "nt":
        return None
    candidate = Path.home() / "AppData" / "Local" / "Temp"
    info = candidate.lstat()
    if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
        raise RuntimeError("Backup tests require a non-reparse temp directory")
    return candidate


class BackupRestoreTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.match_ids = tuple(row["match_id"] for row in load_selection()["matches"])
        if not SOURCE_DB.is_file():
            raise RuntimeError("Expected the existing read-only 36-match validation DB")
        cls.source_sha = file_sha256(SOURCE_DB)
        cls.temp = tempfile.TemporaryDirectory(prefix="tactiq-backup-restore-", dir=ordinary_temp_root())
        cls.root = Path(cls.temp.name)
        cls.backup = cls.root / "verified-backup.sqlite3"
        cls.restored = cls.root / "restored-copy.sqlite3"
        cls.backup_report = backup_database(
            SOURCE_DB, cls.backup, manifest_sha256=MANIFEST_SHA256,
            source_revision=REVISION, expected_match_ids=cls.match_ids)
        cls.restore_report = restore_database(
            cls.backup, cls.restored, manifest_sha256=MANIFEST_SHA256,
            source_revision=REVISION, expected_match_ids=cls.match_ids)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_quiescent_backup_and_separate_restore_reconcile(self):
        self.assertTrue(self.backup.is_file())
        self.assertTrue(self.restored.is_file())
        self.assertEqual(self.backup_report["integrity"], "ok")
        self.assertEqual(self.restore_report["integrity"], "ok")
        self.assertEqual(self.backup_report["foreign_key_violations"], 0)
        self.assertEqual(self.restore_report["foreign_key_violations"], 0)
        self.assertEqual(self.backup_report["matches"], 36)
        self.assertEqual(self.backup_report["ledger_entries"], 36)
        self.assertEqual(self.backup_report["table_counts"], self.restore_report["table_counts"])
        self.assertEqual(self.backup_report["table_counts"]["events"], 135621)
        self.assertEqual(self.backup_report["table_counts"]["event_links"], 202746)
        self.assertEqual(file_sha256(SOURCE_DB), self.source_sha)

    def test_manifest_revision_and_match_scope_mismatch_fail(self):
        for kwargs in (
            {"manifest_sha256": "0" * 64, "source_revision": REVISION,
             "expected_match_ids": self.match_ids},
            {"manifest_sha256": MANIFEST_SHA256, "source_revision": "0" * 40,
             "expected_match_ids": self.match_ids},
            {"manifest_sha256": MANIFEST_SHA256, "source_revision": REVISION,
             "expected_match_ids": self.match_ids[:-1]},
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(BackupVerificationError):
                verify_intermediate_database(self.backup, **kwargs)

    def test_invalid_backup_is_detected(self):
        invalid = self.root / "not-a-database.sqlite3"
        invalid.write_bytes(b"not a sqlite database")
        with self.assertRaises(BackupVerificationError):
            verify_intermediate_database(invalid, manifest_sha256=MANIFEST_SHA256,
                                         source_revision=REVISION,
                                         expected_match_ids=self.match_ids)

    def test_tampered_database_identity_is_detected(self):
        tampered = self.root / "tampered-identity.sqlite3"
        shutil.copyfile(self.backup, tampered)
        connection = sqlite3.connect(tampered)
        try:
            connection.execute("UPDATE intermediate_identity SET manifest_sha256=?", ("0" * 64,))
            connection.commit()
        finally:
            connection.close()
        with self.assertRaisesRegex(BackupVerificationError, "manifest identity"):
            verify_intermediate_database(tampered, manifest_sha256=MANIFEST_SHA256,
                                         source_revision=REVISION,
                                         expected_match_ids=self.match_ids)

    def test_destination_is_never_overwritten(self):
        existing = self.root / "keep.sqlite3"
        existing.write_bytes(b"keep-me")
        with self.assertRaisesRegex(BackupVerificationError, "already exists"):
            backup_database(SOURCE_DB, existing, manifest_sha256=MANIFEST_SHA256,
                            source_revision=REVISION, expected_match_ids=self.match_ids)
        self.assertEqual(existing.read_bytes(), b"keep-me")

    def test_source_database_remains_unchanged(self):
        current = file_sha256(SOURCE_DB)
        self.assertEqual(current, self.source_sha)


if __name__ == "__main__":
    unittest.main()
