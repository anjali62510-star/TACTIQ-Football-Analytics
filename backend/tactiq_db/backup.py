"""Verified, no-overwrite SQLite backup/restore helpers for isolated data.

The source must be quiescent. These helpers only read the source and only
create a new destination. They do not select or authorize a database path.
"""
from __future__ import annotations

import json
import os
import re
import sqlite3
import stat
from pathlib import Path


class BackupVerificationError(ValueError):
    """Backup, restored copy, or expected identity failed verification."""


def _readonly(path: Path) -> sqlite3.Connection:
    if not path.is_absolute() or not path.is_file():
        raise BackupVerificationError("Source database must be an existing absolute file")
    uri = path.resolve(strict=True).as_uri() + "?mode=ro"
    try:
        connection = sqlite3.connect(uri, uri=True)
        connection.execute("PRAGMA query_only=ON")
        return connection
    except sqlite3.Error as exc:
        raise BackupVerificationError("Could not open database read-only") from exc


def _new_destination(path: Path) -> Path:
    if not path.is_absolute():
        raise BackupVerificationError("Destination must be an absolute path")
    for part in (*reversed(path.parents), path):
        try:
            info = part.lstat()
        except FileNotFoundError:
            continue
        except OSError as exc:
            raise BackupVerificationError("Could not inspect destination path") from exc
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
            raise BackupVerificationError("Linked or reparse-point destination is forbidden")
        if part == path and info.st_nlink > 1:
            raise BackupVerificationError("Hard-linked destination is forbidden")
    if path.exists():
        raise BackupVerificationError("Destination already exists; refusing to overwrite")
    if not path.parent.is_dir():
        raise BackupVerificationError("Destination parent directory must already exist")
    return path.resolve(strict=False)


def verify_intermediate_database(
    path: str | os.PathLike[str],
    *,
    manifest_sha256: str,
    source_revision: str,
    expected_match_ids: tuple[int, ...] | list[int],
) -> dict:
    """Read-only integrity, identity, ledger, provenance, and row-count check."""
    db = Path(path)
    expected_ids = tuple(expected_match_ids)
    if (not re.fullmatch(r"[0-9a-f]{64}", manifest_sha256)
            or not re.fullmatch(r"[0-9a-f]{40}", source_revision)
            or not expected_ids or len(expected_ids) != len(set(expected_ids))):
        raise BackupVerificationError("Invalid expected manifest identity")
    connection = _readonly(db)
    try:
        integrity = connection.execute("PRAGMA integrity_check").fetchone()
        if integrity != ("ok",):
            raise BackupVerificationError("SQLite integrity_check failed")
        if connection.execute("PRAGMA foreign_key_check").fetchall():
            raise BackupVerificationError("SQLite foreign_key_check found violations")
        objects = {row[0] for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")}
        required = {"intermediate_identity", "matches", "ingestion_runs"}
        if not required <= objects:
            raise BackupVerificationError("Database lacks required intermediate identity tables")
        identity_rows = connection.execute(
            "SELECT manifest_sha256, source_revision, selection_count FROM intermediate_identity"
        ).fetchall()
        if identity_rows != [(manifest_sha256, source_revision, len(expected_ids))]:
            raise BackupVerificationError("Database manifest identity does not match expectation")
        match_ids = tuple(row[0] for row in connection.execute(
            "SELECT match_id FROM matches ORDER BY match_id"))
        ledger_rows = connection.execute(
            "SELECT match_id, source_revision, provenance FROM ingestion_runs ORDER BY match_id"
        ).fetchall()
        ledger_ids = tuple(row[0] for row in ledger_rows)
        if match_ids != tuple(sorted(expected_ids)) or ledger_ids != match_ids:
            raise BackupVerificationError("Match rows and durable ledger do not match the expected selection")
        for _, revision, raw_provenance in ledger_rows:
            if revision != source_revision:
                raise BackupVerificationError("Ledger source revision mismatch")
            try:
                provenance = json.loads(raw_provenance) if isinstance(raw_provenance, str) else raw_provenance
                sources = provenance["sources"]
            except (TypeError, KeyError, json.JSONDecodeError) as exc:
                raise BackupVerificationError("Ledger provenance is malformed") from exc
            if not isinstance(sources, dict) or not sources:
                raise BackupVerificationError("Ledger provenance sources are missing")
            for source in sources.values():
                if (not isinstance(source, dict) or source.get("revision") != source_revision
                        or not isinstance(source.get("sha256"), str)
                        or not re.fullmatch(r"[0-9a-f]{64}", source["sha256"])):
                    raise BackupVerificationError("Ledger source fingerprint or revision mismatch")
        counts = {}
        for name in sorted(objects):
            if not re.fullmatch(r"[A-Za-z0-9_]+", name):
                raise BackupVerificationError("Unexpected SQLite object name")
            counts[name] = connection.execute(f'SELECT COUNT(*) FROM "{name}"').fetchone()[0]
        return {"path": str(db.resolve()), "manifest_sha256": manifest_sha256,
                "source_revision": source_revision, "matches": len(match_ids),
                "ledger_entries": len(ledger_ids), "integrity": "ok",
                "foreign_key_violations": 0, "table_counts": counts}
    except sqlite3.Error as exc:
        raise BackupVerificationError("Could not inspect database identity or rows") from exc
    finally:
        connection.close()


def _backup(source: Path, destination: Path, *, manifest_sha256: str,
            source_revision: str, expected_match_ids: tuple[int, ...] | list[int]) -> dict:
    dest = _new_destination(destination)
    if source.resolve(strict=True) == dest:
        raise BackupVerificationError("Source and destination must be different files")
    source_counts = verify_intermediate_database(
        source, manifest_sha256=manifest_sha256, source_revision=source_revision,
        expected_match_ids=expected_match_ids)
    created = False
    completed = False
    src = None
    dst = None
    try:
        src = _readonly(source)
        dst = sqlite3.connect(str(dest))
        created = True
        src.backup(dst)
        dst.commit()
        dst.close()
        dst = None
        src.close()
        src = None
        # Windows requires a writable handle for fsync even though no bytes are
        # written through this handle; SQLite has already closed its copy.
        fd = os.open(dest, os.O_RDWR)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
        copied_counts = verify_intermediate_database(
            dest, manifest_sha256=manifest_sha256, source_revision=source_revision,
            expected_match_ids=expected_match_ids)
        if copied_counts["table_counts"] != source_counts["table_counts"]:
            raise BackupVerificationError("Backup row counts differ from the verified source")
        completed = True
        return copied_counts
    except (OSError, sqlite3.Error) as exc:
        raise BackupVerificationError("SQLite backup could not be completed") from exc
    finally:
        if dst is not None:
            dst.close()
        if src is not None:
            src.close()
        if created and not completed:
            # The destination is a new file created by this call, never a caller file.
            for generated in (dest, Path(str(dest) + "-journal"), Path(str(dest) + "-wal"),
                              Path(str(dest) + "-shm")):
                try:
                    generated.unlink(missing_ok=True)
                except OSError:
                    pass


def backup_database(source: str | os.PathLike[str], destination: str | os.PathLike[str], *,
                    manifest_sha256: str, source_revision: str,
                    expected_match_ids: tuple[int, ...] | list[int]) -> dict:
    """Create a verified backup at a new path; source must be quiescent."""
    return _backup(Path(source), Path(destination), manifest_sha256=manifest_sha256,
                   source_revision=source_revision, expected_match_ids=expected_match_ids)


def restore_database(backup: str | os.PathLike[str], destination: str | os.PathLike[str], *,
                     manifest_sha256: str, source_revision: str,
                     expected_match_ids: tuple[int, ...] | list[int]) -> dict:
    """Restore a verified backup to a new path and reconcile every table count."""
    return _backup(Path(backup), Path(destination), manifest_sha256=manifest_sha256,
                   source_revision=source_revision, expected_match_ids=expected_match_ids)
