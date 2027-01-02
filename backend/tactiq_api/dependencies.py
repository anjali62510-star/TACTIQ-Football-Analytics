"""Request-scoped database sessions."""
from functools import lru_cache
from fastapi import Request
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.engine import make_url

from backend.tactiq_db.session import database_path, database_url, make_engine, session_factory


class DatabaseUnavailable(Exception):
    """The configured database cannot be used."""


@lru_cache
def default_session_factory():
    try:
        url = make_url(database_url())
        path = database_path(url)
        if path is None or not path.resolve(strict=True).is_file():
            raise RuntimeError("Local database file is unavailable")
        return session_factory(make_engine(url))
    except (OSError, RuntimeError, ValueError, ImportError, SQLAlchemyError) as exc:
        raise DatabaseUnavailable() from exc


def get_session(request: Request):
    factory = request.app.state.session_factory or default_session_factory()
    session = factory()
    try:
        yield session
    finally:
        session.close()
