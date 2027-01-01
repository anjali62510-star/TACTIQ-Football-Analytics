"""The generic CLI must never write to an arbitrary configured database."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class PersistentSQLiteTests(unittest.TestCase):
    def test_pilot_permit_with_synthetic_disposable_database(self):
        from unittest.mock import patch
        from sqlalchemy import func, select
        from backend.tactiq_db.isolation import pilot_import_permit
        from backend.tactiq_db.loader import load_match
        from backend.tactiq_db.models import Base
        from backend.tactiq_db.session import make_engine, session_factory
        from backend.tactiq_ingest.manifest import load_manifest
        from backend.tactiq_ingest.source import REVISION
        from test_loader import fixture

        root = Path(__file__).resolve().parents[1]
        manifest = load_manifest(root / "ingestion/manifests/wsl-2023-24-pilot.json")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory).resolve() / "pilot.sqlite3"
            url = "sqlite:///" + path.as_posix()
            with patch("backend.tactiq_db.isolation.PILOT_DATABASE", path), patch.dict(
                    os.environ, {"DATABASE_URL": url}):
                permit = pilot_import_permit(manifest)
                engine = make_engine(url)
                try:
                    Base.metadata.create_all(engine)
                    doc = fixture(manifest.match_ids[0])
                    doc["competition"]["competition_id"] = 37
                    doc["season"].update(competition_id=37, season_id=281)
                    doc["match"].update(competition_id=37, season_id=281)
                    doc["provenance"]["events"]["revision"] = REVISION
                    factory = session_factory(engine)
                    self.assertEqual(load_match(factory, doc, permit=permit)["status"], "imported")
                    self.assertEqual(load_match(factory, doc, permit=permit)["status"], "existing")
                    with engine.connect() as conn:
                        count = conn.scalar(select(func.count()).select_from(Base.metadata.tables["events"]))
                        self.assertEqual(count, 3)
                finally:
                    engine.dispose()

    def test_cli_rejects_unapproved_target_without_creating_it(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "unapproved.sqlite3"
            env = os.environ | {"DATABASE_URL": "sqlite:///" + path.as_posix(),
                                "PYTHONDONTWRITEBYTECODE": "1"}
            result = subprocess.run([sys.executable, "-B", "-m", "backend.tactiq_db.load",
                                     "--storage", directory, "--match", "3869685"],
                                    env=env, capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(path.exists())
            self.assertEqual(list(Path(directory).iterdir()), [])


if __name__ == "__main__":
    unittest.main()
