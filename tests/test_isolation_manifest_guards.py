"""Fail-closed path and WSL selection checks. No source downloads or persistent imports."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.tactiq_db.isolation import (
    FULL_SEASON_TARGETS, assert_pilot_target, external_database_url,
    pilot_import_permit, validate_target_path, verify_import_target,
)
from backend.tactiq_db.loader import LoadError, load_match
from backend.tactiq_ingest.manifest import DatasetManifest, load_manifest, preflight
from backend.tactiq_ingest.pipeline import ingest_match, process_documents
from backend.tactiq_ingest.source import REVISION, match_scope
from backend.tactiq_ingest.wsl_scope import FULL_SEASON_IDS, PILOT_IDS, validate_selection

ROOT = Path(__file__).resolve().parents[1]
FULL = ROOT / "ingestion/manifests/wsl-2023-24-full-season.json"
PILOT = ROOT / "ingestion/manifests/wsl-2023-24-pilot.json"


class PathGuardTests(unittest.TestCase):
    def test_exact_allowlist_and_protected_paths(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            repo = root / "repo"
            repo.mkdir()
            approved = root / "approved.sqlite3"
            protected = root / "pilot.sqlite3"
            protected.write_bytes(b"protected")
            def check(path, allowed=()):
                return validate_target_path(path, repo=repo, allowed_targets=allowed,
                                            protected_paths=(protected, repo / "data/tactiq.sqlite3",
                                                             repo / "tactiq-dev.db"))
            with self.assertRaises(ValueError):
                check(approved)
            self.assertEqual(check(approved, (approved,)), approved)
            self.assertEqual(check(root / "other" / ".." / approved.name, (approved,)), approved)
            for target in (None, Path("relative.sqlite3"), repo / "db.sqlite3", protected,
                           repo / "data/tactiq.sqlite3", repo / "tactiq-dev.db"):
                with self.subTest(target=target), self.assertRaises(ValueError):
                    check(target, (target,) if target and target.is_absolute() else ())
            self.assertEqual(protected.read_bytes(), b"protected")
            self.assertFalse(approved.exists())

    def test_links_are_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            target = root / "target.sqlite3"
            target.write_bytes(b"protected")
            link = root / "link.sqlite3"
            try:
                link.symlink_to(target)
            except OSError as exc:
                self.skipTest(f"Symlink creation unavailable: {exc}")
            with self.assertRaises(ValueError):
                validate_target_path(link, repo=root / "repo", allowed_targets=(target,))
            alias_dir = root / "alias"
            try:
                alias_dir.symlink_to(root, target_is_directory=True)
            except OSError as exc:
                self.skipTest(f"Directory symlink unavailable: {exc}")
            with self.assertRaises(ValueError):
                validate_target_path(alias_dir / target.name, repo=root / "repo",
                                     allowed_targets=(target,))

    def test_reparse_point_and_relative_allowlist_rejected(self):
        from types import SimpleNamespace
        import stat
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            alias = root / "alias"
            alias.mkdir()
            original = Path.lstat
            def inspect(path):
                if path == alias:
                    return SimpleNamespace(st_mode=stat.S_IFDIR, st_file_attributes=0x400, st_nlink=1)
                return original(path)
            with patch.object(Path, "lstat", inspect), self.assertRaises(ValueError):
                validate_target_path(alias / "db.sqlite3", repo=root / "repo",
                                     allowed_targets=(alias / "db.sqlite3",))
            with self.assertRaises(ValueError):
                validate_target_path(root / "db.sqlite3", repo=root / "repo",
                                     allowed_targets=(Path("db.sqlite3"),))

    def test_hardlink_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            target = root / "protected.sqlite3"
            target.write_bytes(b"protected")
            alias = root / "alias.sqlite3"
            try:
                os.link(target, alias)
            except OSError as exc:
                self.skipTest(f"Hard links unavailable: {exc}")
            with self.assertRaises(ValueError):
                validate_target_path(alias, repo=root / "repo", allowed_targets=(alias,))

    def test_no_default_or_full_season_target(self):
        self.assertEqual(FULL_SEASON_TARGETS, ())
        for url in (None, "sqlite:///relative.db", "postgresql://example/db",
                    "sqlite:///:memory:", "sqlite:///C:/example.db?mode=rw"):
            env = {} if url is None else {"DATABASE_URL": url}
            with self.subTest(url=url), patch.dict(os.environ, env, clear=True), self.assertRaises(ValueError):
                external_database_url()
        with tempfile.TemporaryDirectory() as d, patch.dict(
                os.environ, {"DATABASE_URL": "sqlite:///" + (Path(d) / "other.db").as_posix()}):
            with self.assertRaises(ValueError):
                external_database_url()

    def test_persistent_loader_requires_pilot_permit(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "not-created.sqlite3"
            engine = create_engine("sqlite:///" + path.as_posix())
            try:
                with self.assertRaises(LoadError):
                    load_match(sessionmaker(bind=engine), {}, dry_run=True)
                with self.assertRaises(LoadError):
                    load_match(sessionmaker(bind=engine), {})
                self.assertFalse(path.exists())
            finally:
                engine.dispose()

    def test_pilot_permit_checks_path_and_record_scope(self):
        manifest = load_manifest(PILOT)
        with tempfile.TemporaryDirectory() as d:
            target = Path(d).resolve() / "pilot.sqlite3"
            target.write_bytes(b"test sentinel")
            with patch("backend.tactiq_db.isolation.PILOT_DATABASE", target), patch.dict(
                    os.environ, {"DATABASE_URL": "sqlite:///" + target.as_posix()}):
                self.assertEqual(assert_pilot_target(target, ROOT), target)
                permit = pilot_import_permit(manifest)
                engine = create_engine("sqlite:///" + target.as_posix())
                doc = {"match": {"match_id": PILOT_IDS[0], "competition_id": 37, "season_id": 281},
                       "provenance": {"events": {"revision": REVISION}}}
                try:
                    verify_import_target(engine, doc, permit)
                    with self.assertRaises(ValueError):
                        verify_import_target(engine, doc)
                    with self.assertRaises(ValueError):
                        verify_import_target(engine, doc | {"match": doc["match"] | {"match_id": FULL_SEASON_IDS[0]}}, permit)
                    with self.assertRaises(ValueError):
                        verify_import_target(engine, doc | {"provenance": {"events": {"revision": "a" * 40}}}, permit)
                finally:
                    engine.dispose()
            self.assertEqual(target.read_bytes(), b"test sentinel")


class ManifestGuardTests(unittest.TestCase):
    def test_frozen_selections(self):
        full = load_manifest(FULL)
        pilot = load_manifest(PILOT)
        self.assertEqual(len(FULL_SEASON_IDS), 132)
        self.assertEqual(len(set(FULL_SEASON_IDS)), 132)
        self.assertEqual(full.match_ids, FULL_SEASON_IDS)
        self.assertEqual(pilot.match_ids, PILOT_IDS)
        self.assertEqual(validate_selection(37, 281, REVISION, FULL_SEASON_IDS), "full-season")
        self.assertEqual(validate_selection(37, 281, REVISION, PILOT_IDS), "pilot")

    def test_rejects_invalid_selections(self):
        for ids in (FULL_SEASON_IDS[:-1], FULL_SEASON_IDS + (FULL_SEASON_IDS[0],),
                    FULL_SEASON_IDS[:-1] + (99999999,), PILOT_IDS[:-1], (True,), ()):
            with self.subTest(ids=ids), self.assertRaises(ValueError):
                validate_selection(37, 281, REVISION, ids)
        for cid, sid, rev in ((38, 281, REVISION), (37, 282, REVISION), (37, 281, "a" * 40)):
            with self.subTest(cid=cid, sid=sid, rev=rev), self.assertRaises(ValueError):
                validate_selection(cid, sid, rev, FULL_SEASON_IDS)

    def test_manifest_file_rejects_truncation_and_unknown_ids(self):
        data = json.loads(FULL.read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "manifest.json"
            for ids in (data["match_ids"][:-1], data["match_ids"][:-1] + [99999999],
                        data["match_ids"] + [data["match_ids"][0]]):
                path.write_text(json.dumps(data | {"match_ids": ids}), encoding="utf-8")
                with self.assertRaises(ValueError):
                    load_manifest(path)

    def test_full_season_blocked_before_source_access(self):
        full = load_manifest(FULL)
        with tempfile.TemporaryDirectory() as d, patch(
                "backend.tactiq_ingest.manifest.read_source") as catalog, patch(
                "backend.tactiq_ingest.source.urlopen") as network:
            for call in (lambda: preflight(Path(d), full),
                         lambda: match_scope(FULL_SEASON_IDS[0], full),
                         lambda: ingest_match(Path(d), FULL_SEASON_IDS[0], full),
                         lambda: process_documents(Path(d), FULL_SEASON_IDS[0], 37, 281, {}, {})):
                with self.assertRaises(ValueError):
                    call()
            catalog.assert_not_called()
            network.assert_not_called()
            self.assertEqual(list(Path(d).iterdir()), [])

    def test_cli_cannot_bypass_full_season_guard(self):
        from backend.tactiq_ingest import cli, canonical
        from backend.tactiq_db import load
        with tempfile.TemporaryDirectory() as d, patch(
                "backend.tactiq_ingest.source.urlopen") as network, patch.dict(
                os.environ, {"DATABASE_URL": "sqlite:///" + (Path(d) / "other.db").as_posix()}):
            for entry in (cli.main, canonical.main, load.main):
                with self.subTest(entry=entry), patch("sys.argv", [
                        "command", "--manifest", str(FULL), "--storage", d]):
                    self.assertNotEqual(entry(), 0)
            with patch("sys.argv", ["command", "--manifest", str(FULL), "--storage", d, "--dry-run"]):
                self.assertNotEqual(load.main(), 0)
            network.assert_not_called()
            self.assertEqual(list(Path(d).iterdir()), [])


if __name__ == "__main__":
    unittest.main()
