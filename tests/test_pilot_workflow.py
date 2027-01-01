"""Regression checks for the isolated pilot workflow."""
import importlib.util
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from backend.tactiq_ingest.manifest import external_storage, load_manifest
from backend.tactiq_ingest.source import REVISION

HAS_DB = all(importlib.util.find_spec(name) for name in ("sqlalchemy", "alembic"))


@unittest.skipUnless(HAS_DB, "Database dependencies required")
class PilotTests(unittest.TestCase):
    def test_approved_manifest_and_storage_guard(self):
        from scripts.run_wsl_pilot import APPROVED, MANIFEST, ROOT, check_paths
        manifest = load_manifest(MANIFEST)
        self.assertEqual(manifest.match_ids, APPROVED)
        self.assertEqual((manifest.competition_id, manifest.season_id, manifest.source_revision),
                         (37, 281, REVISION))
        for path in (None, Path("relative"), ROOT, ROOT / "data"):
            with self.assertRaises(ValueError):
                external_storage(path)
        with tempfile.TemporaryDirectory() as d, patch("scripts.run_wsl_pilot.PILOT", Path(d) / "pilot"), \
                patch("backend.tactiq_db.isolation.PILOT_DATABASE", Path(d) / "pilot" / "pilot.sqlite3"), \
                patch.dict(os.environ):
            db, source, reports = check_paths()
            self.assertEqual(db.parent, Path(d).resolve() / "pilot")
            self.assertFalse(db.exists())
            self.assertEqual(source.parent, reports.parent)

    def test_failed_match_can_resume_without_changing_success(self):
        from backend.tactiq_db.load import dry_run_engine
        from backend.tactiq_db.loader import LoadError, load_match
        from sqlalchemy.orm import sessionmaker
        from test_loader import fixture
        engine = dry_run_engine()
        try:
            factory = sessionmaker(bind=engine)
            first = fixture(7)
            second = fixture(8)
            self.assertEqual(load_match(factory, first)["status"], "imported")
            with patch("backend.tactiq_db.loader.verify_match", side_effect=LoadError("injected failure")):
                with self.assertRaises(LoadError):
                    load_match(factory, second)
            self.assertEqual(load_match(factory, first)["status"], "existing")
            self.assertEqual(load_match(factory, second)["status"], "imported")
            self.assertEqual(load_match(factory, second)["status"], "existing")
        finally:
            engine.dispose()


if __name__ == "__main__":
    unittest.main()
