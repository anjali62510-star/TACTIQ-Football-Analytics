"""SQLite engine and session factories for local TACTIQ storage."""
import os
from pathlib import Path
from urllib.parse import unquote, urlsplit

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine, URL, make_url
from sqlalchemy.orm import sessionmaker

DEFAULT_DATABASE = Path(__file__).resolve().parents[2] / "data" / "tactiq.sqlite3"


def database_url() -> str:
    return os.environ.get("DATABASE_URL") or "sqlite:///" + DEFAULT_DATABASE.as_posix()


def database_path(url: str | URL) -> Path | None:
    """Return the actual SQLite file path, validating read-only URI options."""
    target = make_url(url) if isinstance(url, str) else url
    if target.get_backend_name() != "sqlite":
        raise ValueError("TACTIQ requires a SQLite database URL")

    database = target.database
    if database in (None, ":memory:"):
        if target.query:
            raise ValueError("SQLite URI options require a file database")
        return None

    mode = target.query.get("mode")
    uri = str(target.query.get("uri", "")).lower() == "true"
    if database.startswith("file:"):
        if mode != "ro" or not uri or set(target.query) != {"mode", "uri"}:
            raise ValueError("SQLite file URIs must use only mode=ro&uri=true")
        parsed = urlsplit(database)
        if parsed.scheme.lower() != "file" or parsed.netloc:
            raise ValueError("SQLite file URI must refer to a local file")
        raw_path = unquote(parsed.path)
        if os.name == "nt" and len(raw_path) >= 3 and raw_path[0] == "/" and raw_path[2] == ":":
            raw_path = raw_path[1:]
        path = Path(raw_path)
        if not path.is_absolute():
            raise ValueError("SQLite file URI must contain an absolute path")
        return path

    if target.query:
        raise ValueError("SQLite URI options require a file: URI")
    return Path(database)


def make_engine(url: str | None = None) -> Engine:
    target = make_url(url or database_url())
    path = database_path(target)
    if path is not None and target.database.startswith("file:"):
        resolved = path.resolve(strict=True)
        if not resolved.is_file():
            raise ValueError("SQLite database file is unavailable")
    engine = create_engine(target)

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, _):
        connection.execute("PRAGMA foreign_keys=ON")
        if target.database and target.database.startswith("file:"):
            connection.execute("PRAGMA query_only=ON")

    return engine


def session_factory(engine: Engine) -> sessionmaker:
    return sessionmaker(bind=engine, expire_on_commit=False)
