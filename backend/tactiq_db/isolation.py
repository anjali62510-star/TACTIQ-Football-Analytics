"""Explicit database target checks for manifest-based imports."""
from __future__ import annotations

import os
from pathlib import Path

from sqlalchemy.engine import make_url


def external_database_url() -> str:
    """Require an absolute SQLite file outside the repository and an explicit URL."""
    value = os.environ.get("DATABASE_URL")
    if not value:
        raise ValueError("Manifest imports require an explicit DATABASE_URL")
    url = make_url(value)
    if url.get_backend_name() != "sqlite" or not url.database or url.query:
        raise ValueError("Manifest imports require a plain SQLite file URL")
    path = Path(url.database)
    if not path.is_absolute():
        raise ValueError("Manifest database path must be absolute")
    target = path.resolve()
    repo = Path(__file__).resolve().parents[2]
    if target == repo or repo in target.parents:
        raise ValueError("Manifest database must be outside the repository")
    return "sqlite:///" + target.as_posix()


def assert_pilot_target(expected: Path, repo: Path) -> Path:
    """Verify the configured URL equals the approved external pilot file."""
    target = Path(make_url(external_database_url()).database).resolve()
    expected = expected.resolve()
    repo = repo.resolve()
    if target != expected or target == repo or repo in target.parents:
        raise ValueError("DATABASE_URL does not point to the approved external pilot")
    for existing in (repo / "data" / "tactiq.sqlite3", repo / "tactiq-dev.db"):
        if target == existing.resolve() or (target.exists() and target.samefile(existing)):
            raise ValueError("Pilot target aliases an existing database")
    return target
