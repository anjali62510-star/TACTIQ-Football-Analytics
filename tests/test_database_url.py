"""SQLite URL validation and read-only URI behavior."""
import hashlib
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from urllib.parse import quote
from unittest.mock import patch

from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from backend.tactiq_api.dependencies import DatabaseUnavailable, default_session_factory
from backend.tactiq_db.session import database_path, make_engine


def read_only_url(path: Path) -> str:
    encoded_path = quote(path.resolve().as_posix(), safe="/:")
    return "sqlite+pysqlite:///file:" + encoded_path + "?mode=ro&uri=true"


class DatabaseUrlTests(unittest.TestCase):
    def setUp(self):
        default_session_factory.cache_clear()

    def tearDown(self):
        default_session_factory.cache_clear()

    @staticmethod
    def create_database(path: Path):
        connection = sqlite3.connect(path)
        try:
            connection.execute("CREATE TABLE sample (value INTEGER NOT NULL)")
            connection.execute("INSERT INTO sample VALUES (7)")
            connection.commit()
        finally:
            connection.close()

    def test_windows_absolute_read_only_uri_resolves_existing_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "demo.sqlite3"
            self.create_database(path)
            url = read_only_url(path)
            self.assertEqual(database_path(url), path.resolve())

    def test_existing_database_is_readable_and_write_protected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "demo.sqlite3"
            self.create_database(path)
            before = hashlib.sha256(path.read_bytes()).hexdigest()
            url = read_only_url(path)
            with patch.dict(os.environ, {"DATABASE_URL": url}):
                factory = default_session_factory()
                session = factory()
                try:
                    self.assertEqual(session.execute(text("SELECT value FROM sample")).scalar_one(), 7)
                    connection = session.connection()
                    self.assertEqual(connection.exec_driver_sql("PRAGMA query_only").scalar_one(), 1)
                    with self.assertRaises(OperationalError):
                        session.execute(text("CREATE TABLE blocked_write (value INTEGER)"))
                    session.rollback()
                finally:
                    session.close()
                    factory.kw["bind"].dispose()
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), before)

    def test_missing_read_only_database_is_rejected_without_creation(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "missing.sqlite3"
            with patch.dict(os.environ, {"DATABASE_URL": read_only_url(path)}):
                with self.assertRaises(DatabaseUnavailable):
                    default_session_factory()
            self.assertFalse(path.exists())

    def test_writable_or_malformed_uri_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "demo.sqlite3"
            self.create_database(path)
            base = "sqlite+pysqlite:///file:" + path.resolve().as_posix()
            for suffix in ("?mode=rw&uri=true", "?mode=rwc&uri=true", "?uri=true", "?mode=ro"):
                with self.subTest(suffix=suffix), self.assertRaises(ValueError):
                    make_engine(base + suffix)
            with self.assertRaises(ValueError):
                make_engine("sqlite+pysqlite:///" + path.resolve().as_posix() + "?mode=ro&uri=true")

    def test_existing_plain_sqlite_configuration_remains_supported(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "existing.sqlite3"
            url = "sqlite:///" + path.resolve().as_posix()
            self.assertEqual(database_path(url), path.resolve())
            engine = make_engine(url)
            try:
                with engine.begin() as connection:
                    connection.execute(text("CREATE TABLE supported (value INTEGER)"))
                    connection.execute(text("INSERT INTO supported VALUES (3)"))
                with engine.connect() as connection:
                    self.assertEqual(connection.execute(text("SELECT value FROM supported")).scalar_one(), 3)
            finally:
                engine.dispose()

    def test_in_memory_sqlite_configuration_remains_supported(self):
        engine = make_engine("sqlite://")
        try:
            with engine.connect() as connection:
                self.assertEqual(connection.execute(text("SELECT 1")).scalar_one(), 1)
        finally:
            engine.dispose()


if __name__ == "__main__":
    unittest.main()
