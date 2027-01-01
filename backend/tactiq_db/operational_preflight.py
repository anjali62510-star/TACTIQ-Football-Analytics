"""Read-only capacity planning for a future explicitly approved SQLite target.

This module never creates a directory/database and never returns an import
permit. The caller must still pass the ordinary ingestion path allowlist and
scope checks before any persistent write.
"""
from __future__ import annotations

import os
import shutil
import stat
from dataclasses import dataclass
from pathlib import Path
from typing import Callable


DEFAULT_RESERVE_BYTES = 3 * 1024**3


class CapacityPreflightError(ValueError):
    """The target or its capacity could not be established safely."""


@dataclass(frozen=True)
class CapacityPlan:
    target: Path
    volume_probe: Path
    available_bytes: int
    estimated_database_bytes: int
    backup_bytes: int
    temporary_bytes: int
    reserve_bytes: int
    required_bytes: int


def _reject_links(path: Path) -> None:
    """Reject symlinks, Windows reparse points, and a hard-linked target."""
    for part in (*reversed(path.parents), path):
        try:
            info = part.lstat()
        except FileNotFoundError:
            continue
        except OSError as exc:
            raise CapacityPreflightError("Could not inspect every target path component") from exc
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
            raise CapacityPreflightError("Symlink or reparse-point target path is forbidden")
        if part == path and info.st_nlink > 1:
            raise CapacityPreflightError("Hard-linked target is forbidden")


def _canonical_absolute(value: Path, label: str) -> Path:
    if not value.is_absolute():
        raise CapacityPreflightError(f"{label} must be an absolute path")
    if ".." in value.parts:
        raise CapacityPreflightError(f"{label} must not contain parent-directory aliases")
    if value.drive.startswith("\\\\"):
        raise CapacityPreflightError("Network and device paths are forbidden")
    _reject_links(value)
    try:
        return value.resolve(strict=False)
    except OSError as exc:
        raise CapacityPreflightError(f"Could not resolve {label}") from exc


def _volume_probe(target: Path) -> Path:
    candidate = target.parent
    while not candidate.exists():
        if candidate.parent == candidate:
            raise CapacityPreflightError("Could not find an existing parent on the target volume")
        candidate = candidate.parent
    try:
        if not candidate.is_dir():
            raise CapacityPreflightError("Nearest existing target parent is not a directory")
        _reject_links(candidate)
    except OSError as exc:
        raise CapacityPreflightError("Could not inspect the target volume parent") from exc
    return candidate


def capacity_preflight(
    target: str | os.PathLike[str],
    *,
    expected_target: str | os.PathLike[str],
    repo: str | os.PathLike[str],
    protected_paths: tuple[str | os.PathLike[str], ...],
    estimated_database_bytes: int,
    backup_bytes: int,
    temporary_bytes: int,
    reserve_bytes: int = DEFAULT_RESERVE_BYTES,
    disk_usage: Callable = shutil.disk_usage,
) -> CapacityPlan:
    """Check capacity for one exact future target without authorizing writes.

    ``expected_target`` is an identity assertion supplied by a future approved
    runner, not a global/full-season allowlist. Existing files are never
    overwritten; this preflight is for a new target and fails if one exists.
    """
    raw = Path(target)
    expected = Path(expected_target)
    normalized = _canonical_absolute(raw, "Target")
    normalized_expected = _canonical_absolute(expected, "Expected target")
    if normalized != normalized_expected:
        raise CapacityPreflightError("Target does not match the exact expected path")

    repository = Path(repo).resolve(strict=True)
    if normalized == repository or repository in normalized.parents:
        raise CapacityPreflightError("Database target must be outside the repository")
    for protected_value in protected_paths:
        protected = _canonical_absolute(Path(protected_value), "Protected path")
        if normalized == protected:
            raise CapacityPreflightError("Target matches a protected database path")
        if normalized.exists() and protected.exists():
            try:
                if normalized.samefile(protected):
                    raise CapacityPreflightError("Target aliases a protected database")
            except OSError as exc:
                raise CapacityPreflightError("Could not compare target with protected paths") from exc

    if normalized.exists():
        raise CapacityPreflightError("Target already exists; refusing to overwrite or resume implicitly")

    values = (estimated_database_bytes, backup_bytes, temporary_bytes, reserve_bytes)
    if any(type(value) is not int or value < 0 for value in values):
        raise CapacityPreflightError("Capacity estimates and reserve must be nonnegative integers")

    probe = _volume_probe(normalized)
    try:
        free = disk_usage(probe).free
    except (OSError, AttributeError, TypeError) as exc:
        raise CapacityPreflightError("Could not establish free space on the target volume") from exc
    if type(free) is not int or free < 0:
        raise CapacityPreflightError("Target volume returned an invalid free-space value")

    required = estimated_database_bytes + backup_bytes + temporary_bytes + reserve_bytes
    if free < required:
        raise CapacityPreflightError(
            f"Insufficient target-volume space: {free} bytes available, {required} required"
        )
    return CapacityPlan(normalized, probe, free, estimated_database_bytes, backup_bytes,
                        temporary_bytes, reserve_bytes, required)
