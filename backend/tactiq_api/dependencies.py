"""Request-scoped database sessions."""
from functools import lru_cache

from fastapi import Request
from sqlalchemy.exc import SQLAlchemyError

from backend.tactiq_db.session import make_engine, session_factory


class DatabaseUnavailable(Exception):
    """The configured database cannot be used."""


@lru_cache
def default_session_factory():
    try:
        return session_factory(make_engine())
    except (RuntimeError, ValueError, ImportError, SQLAlchemyError) as exc:
        raise DatabaseUnavailable() from exc


def get_session(request: Request):
    factory = request.app.state.session_factory or default_session_factory()
    session = factory()
    try:
        yield session
    finally:
        session.close()
