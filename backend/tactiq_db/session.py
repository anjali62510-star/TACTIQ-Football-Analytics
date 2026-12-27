"""SQLite engine and session factories for local TACTIQ storage."""
import os
from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.orm import sessionmaker

DEFAULT_DATABASE = Path(__file__).resolve().parents[2] / "data" / "tactiq.sqlite3"


def database_url() -> str:
    return os.environ.get("DATABASE_URL") or "sqlite:///" + DEFAULT_DATABASE.as_posix()


def make_engine(url: str | None = None) -> Engine:
    target = make_url(url or database_url())
    if target.get_backend_name() != "sqlite":
        raise ValueError("TACTIQ requires a SQLite database URL")
    engine = create_engine(target)

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, _):
        connection.execute("PRAGMA foreign_keys=ON")

    return engine


def session_factory(engine: Engine) -> sessionmaker:
    return sessionmaker(bind=engine, expire_on_commit=False)
