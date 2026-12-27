"""Day 16 API catalog and existing-file behavior."""
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

HAS_API = all(importlib.util.find_spec(n) for n in ("fastapi", "httpx", "sqlalchemy", "alembic"))

if HAS_API:
    from fastapi.testclient import TestClient
    from backend.tactiq_api.app import create_app
    from backend.tactiq_api.dependencies import default_session_factory


@unittest.skipUnless(HAS_API, "Install requirements-api.txt")
class SQLiteApiTests(unittest.TestCase):
    def test_missing_database_is_not_created(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "missing.sqlite3"
            url = "sqlite:///" + path.as_posix()
            with patch.dict(os.environ, {"DATABASE_URL": url}):
                default_session_factory.cache_clear()
                try:
                    with TestClient(create_app()) as client:
                        self.assertEqual(client.get("/api/v1/matches").status_code, 503)
                    result = subprocess.run([sys.executable, "-m", "backend.tactiq_db.load"],
                                            capture_output=True, text=True)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertFalse(path.exists())
                finally:
                    default_session_factory.cache_clear()

    def test_catalog_names_are_source_values(self):
        from sqlalchemy import create_engine
        from sqlalchemy.orm import sessionmaker
        from sqlalchemy.pool import StaticPool
        from backend.tactiq_db.models import Base
        from backend.tactiq_db.loader import load_match
        from test_loader import fixture

        engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        try:
            Base.metadata.create_all(engine)
            factory = sessionmaker(bind=engine)
            load_match(factory, fixture())
            with TestClient(create_app(factory)) as client:
                row = client.get("/api/v1/matches").json()["items"][0]
                self.assertEqual((row["home_team_name"], row["away_team_name"]), ("A", "B"))
                self.assertEqual((row["competition_name"], row["season_name"]), ("Competition", "Season"))
                self.assertEqual(client.get("/api/v1/matches/7").json(), row)
        finally:
            engine.dispose()
