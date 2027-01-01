"""Manifest selection, source-cache recovery, and isolation checks."""
import hashlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from backend.tactiq_ingest.manifest import DatasetManifest, load_manifest, preflight, validate_document
from backend.tactiq_ingest.source import BASE_URL, REVISION, SourceError, match_scope, read_source
from backend.tactiq_db.isolation import assert_pilot_target, external_database_url
from backend.tactiq_ingest.wsl_scope import PILOT_IDS


def manifest_data():
    return {"schema_version": 1, "name": "test", "competition_id": 37, "season_id": 281,
            "source_revision": REVISION, "match_ids": list(PILOT_IDS)}


class ManifestTests(unittest.TestCase):
    def test_validation(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "manifest.json"
            path.write_text(json.dumps(manifest_data()), encoding="utf-8")
            manifest = load_manifest(path)
            self.assertEqual(manifest.match_ids, PILOT_IDS)
            self.assertEqual(match_scope(PILOT_IDS[0], manifest), (37, 281))
            self.assertEqual(match_scope(8658), (43, 3))
            with self.assertRaises(ValueError):
                match_scope(9, manifest)
            for change in ({"match_ids": [7, 7]}, {"match_ids": []}, {"match_ids": [True]},
                           {"source_revision": "a" * 40}, {"season_id": 0},
                           {"schema_version": 2}, {"extra": "field"}):
                path.write_text(json.dumps(manifest_data() | change), encoding="utf-8")
                with self.subTest(change=change), self.assertRaises(ValueError):
                    load_manifest(path)

    def test_preflight_rejects_wrong_scope(self):
        manifest = DatasetManifest("test", 37, 281, REVISION, PILOT_IDS)
        catalog = [{"competition_id": 37, "season_id": 281}]
        matches = [{"match_id": PILOT_IDS[0], "competition": {"competition_id": 43},
                    "season": {"season_id": 281}, "home_team": {"home_team_id": 1},
                    "away_team": {"away_team_id": 2}}]
        with patch("backend.tactiq_ingest.manifest.read_source",
                   side_effect=[(catalog, {"revision": REVISION}), (matches, {"revision": REVISION})]):
            with self.assertRaises(ValueError):
                preflight(Path("."), manifest)

    def test_document_revision_and_scope(self):
        manifest = DatasetManifest("test", 37, 281, REVISION, PILOT_IDS)
        doc = {"match": {"match_id": PILOT_IDS[0], "competition_id": 37, "season_id": 281},
               "provenance": {"events": {"revision": REVISION}}}
        validate_document(doc, manifest, PILOT_IDS[0])
        doc["provenance"]["events"]["revision"] = "a" * 40
        with self.assertRaises(ValueError):
            validate_document(doc, manifest, PILOT_IDS[0])


class CacheRecoveryTests(unittest.TestCase):
    def test_recover_missing_metadata_and_raw_without_overwriting(self):
        raw = b'{"ok":true}'
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            path = root / "raw" / REVISION / "events" / "7.json"
            path.parent.mkdir(parents=True)
            path.write_bytes(raw)
            with patch("backend.tactiq_ingest.source.urlopen", return_value=io.BytesIO(raw)):
                data, info = read_source(root, "events/7.json")
            self.assertEqual(data, {"ok": True})
            self.assertEqual(info["sha256"], hashlib.sha256(raw).hexdigest())
            path.unlink()
            with patch("backend.tactiq_ingest.source.urlopen", return_value=io.BytesIO(raw)):
                self.assertEqual(read_source(root, "events/7.json")[0], data)
            self.assertEqual(path.read_bytes(), raw)

    def test_conflicting_or_partial_cache_is_preserved(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            path = root / "raw" / REVISION / "events" / "7.json"
            path.parent.mkdir(parents=True)
            path.write_bytes(b"{partial")
            with patch("backend.tactiq_ingest.source.urlopen", return_value=io.BytesIO(b"{}")):
                with self.assertRaises(SourceError):
                    read_source(root, "events/7.json")
            self.assertEqual(path.read_bytes(), b"{partial")
            path.with_suffix(".meta.json").write_text(json.dumps({
                "url": BASE_URL + "events/7.json", "revision": "a" * 40, "sha256": "b" * 64
            }), encoding="utf-8")
            with self.assertRaises(SourceError):
                read_source(root, "events/7.json")


class IsolationTests(unittest.TestCase):
    def test_requires_explicit_external_absolute_target(self):
        repo = Path(__file__).resolve().parents[1]
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(ValueError):
                external_database_url()
        for value in ("sqlite:///relative.db", "sqlite:///" + (repo / "data/tactiq.sqlite3").as_posix(),
                      "postgresql://example/db"):
            with patch.dict(os.environ, {"DATABASE_URL": value}):
                with self.assertRaises(ValueError):
                    external_database_url()
        with tempfile.TemporaryDirectory() as d:
            target = Path(d) / "pilot.sqlite3"
            with patch("backend.tactiq_db.isolation.PILOT_DATABASE", target), \
                 patch.dict(os.environ, {"DATABASE_URL": "sqlite:///" + target.as_posix()}):
                self.assertEqual(assert_pilot_target(target, repo), target.resolve())
                with self.assertRaises(ValueError):
                    assert_pilot_target(target.with_name("other.sqlite3"), repo)


if __name__ == "__main__":
    unittest.main()
