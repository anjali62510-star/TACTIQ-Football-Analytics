"""Persistent SQLite CLI and migration integration."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HAS_DB = all(importlib.util.find_spec(name) for name in ("sqlalchemy", "alembic"))


@unittest.skipUnless(HAS_DB, "Install requirements-db.txt")
class PersistentSQLiteTests(unittest.TestCase):
    def test_migrate_import_and_repeat(self):
        from sqlalchemy import select, func
        from backend.tactiq_db.models import Base
        from backend.tactiq_db.session import make_engine
        from test_loader import fixture

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            db = root / "tactiq.sqlite3"
            url = "sqlite:///" + db.as_posix()
            mid = 3869685
            snapshot = root / "processed" / str(mid) / "canonical-v2.json"
            snapshot.parent.mkdir(parents=True)
            snapshot.write_text(json.dumps(fixture(mid)), encoding="utf-8")
            env = os.environ | {"DATABASE_URL": url}

            def run(*args):
                return subprocess.run([sys.executable, "-m", *args], env=env, check=True,
                                      capture_output=True, text=True)

            run("alembic", "upgrade", "head")
            args = ("backend.tactiq_db.load", "--storage", str(root), "--match", str(mid))
            first = json.loads(run(*args).stdout)
            second = json.loads(run(*args).stdout)
            self.assertEqual(first["status"], "imported")
            self.assertEqual(second["status"], "existing")
            self.assertTrue(first["verified"] and second["verified"])
            engine = make_engine(url)
            try:
                with engine.connect() as connection:
                    self.assertEqual(connection.exec_driver_sql("PRAGMA foreign_keys").scalar(), 1)
                    self.assertEqual(connection.scalar(select(func.count()).select_from(Base.metadata.tables["events"])), 3)
            finally:
                engine.dispose()


if __name__ == "__main__":
    unittest.main()
