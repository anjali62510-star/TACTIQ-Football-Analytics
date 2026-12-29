"""Dashboard quality history reads stay bounded."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from backend.tactiq_quality import store


class LatestRunTests(unittest.TestCase):
    def test_missing_store_is_not_created(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "quality.sqlite3"
            self.assertIsNone(store.latest_run(path))
            self.assertFalse(path.exists())

    def test_latest_matches_history_order(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "quality.sqlite3"
            store.save_run(path, {"generated_at": "2026-01-02", "issues": []})
            store.save_run(path, {"generated_at": "2026-01-01", "issues": []})
            store.save_run(path, {"generated_at": "2026-01-02", "issues": []})
            self.assertEqual(store.latest_run(path), store.read_runs(path)[0])
