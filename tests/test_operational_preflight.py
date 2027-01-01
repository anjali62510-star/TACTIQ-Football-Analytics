"""Capacity guard tests use only disposable temporary paths."""
from collections import namedtuple
import os
from pathlib import Path
import stat
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from backend.tactiq_db.operational_preflight import (
    DEFAULT_RESERVE_BYTES,
    CapacityPreflightError,
    capacity_preflight,
)


Usage = namedtuple("Usage", "total used free")


def ordinary_temp_root():
    if os.name != "nt":
        return None
    candidate = Path.home() / "AppData" / "Local" / "Temp"
    info = candidate.lstat()
    if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
        raise RuntimeError("Operational guard tests require a non-reparse temp directory")
    return candidate


class CapacityPreflightTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=ordinary_temp_root())
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.repo = self.root / "repo"
        self.repo.mkdir()
        self.target = self.root / "pilot-external" / "season.sqlite3"
        self.target.parent.mkdir()
        self.protected = self.root / "protected.sqlite3"
        self.protected.write_bytes(b"protected")

    def call(self, *, target=None, expected=None, free=10 * 1024**3, disk_usage=None,
             reserve=DEFAULT_RESERVE_BYTES, database=100, backup=100, temporary=50,
             protected=None, repo=None):
        return capacity_preflight(
            target or self.target,
            expected_target=expected or self.target,
            repo=repo or self.repo,
            protected_paths=tuple(protected if protected is not None else (self.protected,)),
            estimated_database_bytes=database,
            backup_bytes=backup,
            temporary_bytes=temporary,
            reserve_bytes=reserve,
            disk_usage=disk_usage or (lambda _: Usage(20 * 1024**3, 10 * 1024**3, free)),
        )

    def test_reports_exact_path_and_component_budget_without_creating_target(self):
        plan = self.call(free=DEFAULT_RESERVE_BYTES + 250)
        self.assertEqual(plan.target, self.target.resolve())
        self.assertEqual(plan.available_bytes, DEFAULT_RESERVE_BYTES + 250)
        self.assertEqual(plan.required_bytes, DEFAULT_RESERVE_BYTES + 250)
        self.assertEqual(plan.estimated_database_bytes, 100)
        self.assertEqual(plan.backup_bytes, 100)
        self.assertEqual(plan.temporary_bytes, 50)
        self.assertEqual(plan.reserve_bytes, DEFAULT_RESERVE_BYTES)
        self.assertFalse(self.target.exists())

    def test_insufficient_capacity_fails_closed(self):
        with self.assertRaisesRegex(CapacityPreflightError, "Insufficient target-volume space"):
            self.call(free=DEFAULT_RESERVE_BYTES + 249)
        self.assertFalse(self.target.exists())

    def test_capacity_lookup_failure_fails_closed(self):
        def unavailable(_):
            raise OSError("volume query unavailable")
        with self.assertRaisesRegex(CapacityPreflightError, "Could not establish free space"):
            self.call(disk_usage=unavailable)

    def test_invalid_estimate_or_reserve_fails_closed(self):
        for value in (-1, True, 1.5):
            with self.subTest(value=value), self.assertRaises(CapacityPreflightError):
                self.call(database=value)

    def test_relative_and_nonmatching_paths_are_rejected(self):
        with self.assertRaisesRegex(CapacityPreflightError, "absolute"):
            self.call(target=Path("relative.sqlite3"))
        with self.assertRaisesRegex(CapacityPreflightError, "exact expected path"):
            self.call(expected=self.root / "other.sqlite3")

    def test_parent_alias_is_rejected(self):
        alias = self.target.parent / ".." / self.target.parent.name / self.target.name
        with self.assertRaisesRegex(CapacityPreflightError, "parent-directory aliases"):
            self.call(target=alias)

    def test_repository_and_protected_paths_are_rejected(self):
        with self.assertRaisesRegex(CapacityPreflightError, "outside the repository"):
            self.call(target=self.repo / "db.sqlite3", expected=self.repo / "db.sqlite3")
        with self.assertRaisesRegex(CapacityPreflightError, "protected database path"):
            self.call(target=self.protected, expected=self.protected)

    def test_existing_target_is_never_overwritten(self):
        self.target.write_bytes(b"keep")
        with self.assertRaisesRegex(CapacityPreflightError, "already exists"):
            self.call()
        self.assertEqual(self.target.read_bytes(), b"keep")

    def test_symlink_target_is_rejected_when_supported(self):
        link = self.target.parent / "linked.sqlite3"
        try:
            link.symlink_to(self.protected)
        except (OSError, NotImplementedError) as exc:
            self.skipTest(f"symlink creation is unavailable: {exc}")
        with self.assertRaisesRegex(CapacityPreflightError, "Symlink or reparse-point"):
            self.call(target=link, expected=link)

    def test_hard_link_target_is_rejected_when_supported(self):
        linked = self.target.parent / "hard-linked.sqlite3"
        try:
            os.link(self.protected, linked)
        except (OSError, NotImplementedError) as exc:
            self.skipTest(f"hard-link creation is unavailable: {exc}")
        with self.assertRaisesRegex(CapacityPreflightError, "Hard-linked target"):
            self.call(target=linked, expected=linked)

    def test_reparse_point_component_is_rejected(self):
        original_lstat = Path.lstat
        reparse = SimpleNamespace(st_mode=stat.S_IFDIR, st_file_attributes=0x400, st_nlink=1)
        def fake_lstat(path):
            return reparse if path == self.target.parent else original_lstat(path)
        with patch.object(Path, "lstat", fake_lstat):
            with self.assertRaisesRegex(CapacityPreflightError, "reparse-point"):
                self.call()

    def test_hard_link_count_is_rejected(self):
        original_lstat = Path.lstat
        linked = SimpleNamespace(st_mode=stat.S_IFREG, st_file_attributes=0, st_nlink=2)
        def fake_lstat(path):
            return linked if path == self.target else original_lstat(path)
        with patch.object(Path, "lstat", fake_lstat):
            with self.assertRaisesRegex(CapacityPreflightError, "Hard-linked target"):
                self.call()

    def test_unknown_volume_probe_fails_closed(self):
        def inaccessible(_):
            raise AttributeError("missing free field")
        with self.assertRaisesRegex(CapacityPreflightError, "Could not establish free space"):
            self.call(disk_usage=inaccessible)


if __name__ == "__main__":
    unittest.main()
