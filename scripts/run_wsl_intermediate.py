"""Import the frozen 36-match WSL selection into its one approved database."""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import os
import sys
import time
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import text

from backend.tactiq_db.isolation import (
    assert_intermediate_target, intermediate_import_permit,
)
from backend.tactiq_db.loader import load_match
from backend.tactiq_db.session import make_engine, session_factory
from backend.tactiq_ingest.intermediate import build_document, preflight
from backend.tactiq_ingest.intermediate_scope import MANIFEST_SHA256, load_selection
from backend.tactiq_ingest.source import REVISION

ROOT = Path(__file__).resolve().parents[1]
IDENTITY_TABLE = "intermediate_identity"


def _memory_bytes() -> int | None:
    if os.name != "nt":
        return None
    import ctypes
    from ctypes import wintypes

    class COUNTERS(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
                    ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                    ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                    ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]

    info = COUNTERS()
    info.cb = ctypes.sizeof(info)
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    process = kernel.GetCurrentProcess
    process.restype = wintypes.HANDLE
    psapi = ctypes.WinDLL("psapi", use_last_error=True)
    get_info = psapi.GetProcessMemoryInfo
    get_info.argtypes = [wintypes.HANDLE, ctypes.POINTER(COUNTERS), wintypes.DWORD]
    get_info.restype = wintypes.BOOL
    ok = get_info(process(), ctypes.byref(info), info.cb)
    return int(info.PeakWorkingSetSize) if ok else None


@contextlib.contextmanager
def _writer_lock(target):
    """One process at a time; Windows releases the byte lock on process exit."""
    import msvcrt
    lock_path = target.with_name(target.name + ".writer.lock")
    if (lock_path.is_symlink() or
            (lock_path.exists() and (getattr(lock_path.stat(), "st_file_attributes", 0) & 0x400
                                     or getattr(lock_path.stat(), "st_nlink", 1) > 1))):
        raise ValueError("Writer lock path must not be linked")
    handle = lock_path.open("a+b")
    try:
        handle.seek(0)
        if handle.read(1) == b"":
            handle.write(b"0")
            handle.flush()
        handle.seek(0)
        try:
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError as exc:
            raise RuntimeError("Another intermediate import process holds the writer lock") from exc
        yield
    finally:
        try:
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
        except OSError:
            pass
        handle.close()


def _identity(engine) -> dict | None:
    with engine.connect() as conn:
        exists = conn.execute(text("SELECT 1 FROM sqlite_master WHERE type='table' AND name=:n"),
                              {"n": IDENTITY_TABLE}).first()
        if not exists:
            return None
        return dict(conn.execute(text(f"SELECT * FROM {IDENTITY_TABLE}")).mappings().one())


def _initialize(engine):
    target = assert_intermediate_target()
    target.parent.mkdir(parents=True, exist_ok=True)
    target = assert_intermediate_target()
    if target.exists():
        raise FileExistsError("Approved target already exists; refusing to overwrite")
    fd = os.open(target, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    os.close(fd)
    cfg = Config(str(ROOT / "alembic.ini"))
    with engine.begin() as connection:
        cfg.attributes["connection"] = connection
        command.upgrade(cfg, "head")
        connection.exec_driver_sql(
            f"CREATE TABLE {IDENTITY_TABLE} (manifest_sha256 TEXT NOT NULL, source_revision TEXT NOT NULL, "
            "selection_count INTEGER NOT NULL CHECK(selection_count=36))")
        connection.exec_driver_sql(f"INSERT INTO {IDENTITY_TABLE} VALUES (?, ?, 36)",
                                   (MANIFEST_SHA256, REVISION))
    assert_intermediate_target()


def _verify_identity(engine, selected):
    identity = _identity(engine)
    if identity != {"manifest_sha256": MANIFEST_SHA256, "source_revision": REVISION,
                    "selection_count": 36}:
        raise ValueError("Database identity does not match frozen 36-match authorization")
    with engine.connect() as conn:
        versions = conn.exec_driver_sql("SELECT version_num FROM alembic_version").scalars().all()
        if versions != ["0001"]:
            raise ValueError("Database schema version differs from the initialized validation schema")
        ids = {int(row[0]) for row in conn.execute(text("SELECT match_id FROM matches"))}
        if not ids <= set(selected):
            raise ValueError("Database contains a match outside the approved selection")
        ledger = {int(row[0]) for row in conn.execute(text("SELECT match_id FROM ingestion_runs"))}
        if ids != ledger:
            raise ValueError("Durable per-match ledger differs from database matches")
    return ids


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--resume", action="store_true", help="resume the existing approved target")
    parser.add_argument("--verify-only", action="store_true", help="read-only verification, requires --resume")
    parser.add_argument("--interrupt-after", type=int, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if args.verify_only and not args.resume:
        parser.error("--verify-only requires --resume")
    selection = load_selection()
    selected = tuple(row["match_id"] for row in selection["matches"])
    source_context = preflight()
    docs = {mid: build_document(mid, source_context) for mid in selected}
    target = assert_intermediate_target()
    target.parent.mkdir(parents=True, exist_ok=True)
    target = assert_intermediate_target()
    if args.resume and not target.is_file():
        raise FileNotFoundError("--resume requires the existing approved database")
    if not args.resume and target.exists():
        raise FileExistsError("Approved target already exists; use --resume after review")
    if not target.parent.is_dir():
        raise FileNotFoundError("Approved database directory is unavailable")
    with _writer_lock(target):
        engine = make_engine("sqlite:///" + target.as_posix())
        started = time.perf_counter()
        timings, results = [], []
        try:
            if args.resume:
                _verify_identity(engine, selected)
            else:
                _initialize(engine)
            permit = intermediate_import_permit()
            factory = session_factory(engine)
            completed = _verify_identity(engine, selected)
            if args.verify_only:
                print(json.dumps({"status": "verified", "completed_matches": len(completed),
                                  "database_bytes": target.stat().st_size}))
                return 0
            for mid in selected:
                before = time.perf_counter()
                result = load_match(factory, docs[mid][0], permit=permit)
                elapsed = time.perf_counter() - before
                timings.append(elapsed)
                results.append({"match_id": mid, "status": result["status"], "counts": result["counts"],
                                "seconds": elapsed, "warnings": docs[mid][2]})
                if args.interrupt_after and len(timings) == args.interrupt_after:
                    print(json.dumps({"status": "interrupted_as_requested", "completed": len(timings)}), flush=True)
                    os._exit(75)
            with engine.connect() as conn:
                integrity = conn.exec_driver_sql("PRAGMA integrity_check").scalar()
                foreign_keys = conn.exec_driver_sql("PRAGMA foreign_key_check").fetchall()
                if integrity != "ok" or foreign_keys:
                    raise ValueError(f"Integrity failure: {integrity}; foreign keys={foreign_keys[:5]}")
            completed = _verify_identity(engine, selected)
            if len(completed) != 36:
                raise ValueError("Expected exactly 36 completed match ledger entries")
            print(json.dumps({"status": "passed", "database": str(target),
                              "manifest_sha256": hashlib.sha256(
                                  (ROOT / "ingestion/manifests/wsl-2023-24-intermediate-36.json").read_bytes()
                              ).hexdigest(), "matches": results, "completed_matches": len(completed),
                              "duration_seconds": time.perf_counter() - started,
                              "database_bytes": target.stat().st_size,
                              "peak_working_set_bytes": _memory_bytes()}, ensure_ascii=False))
            return 0
        finally:
            engine.dispose()


if __name__ == "__main__":
    sys.exit(main())
