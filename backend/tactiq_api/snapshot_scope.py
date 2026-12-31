"""Bounded, request-local reuse of read-only canonical snapshots."""
from collections import OrderedDict
from contextvars import ContextVar
from functools import wraps
from threading import get_ident

from sqlalchemy import event
from sqlalchemy.orm import Session

_current = ContextVar("tactiq_snapshot_scope", default=None)
MAX_SNAPSHOTS = 16


class SnapshotScope:
    def __init__(self):
        self.owner = get_ident()
        self.items = OrderedDict()
        self.derived = OrderedDict()
        self.hits = 0
        self.misses = 0

    def clear(self):
        self.items.clear()
        self.derived.clear()


def current():
    scope = _current.get()
    return scope if scope and scope.owner == get_ident() else None


def snapshot_request(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        if current() is not None:
            return fn(*args, **kwargs)
        token = _current.set(SnapshotScope())
        try:
            return fn(*args, **kwargs)
        finally:
            _current.reset(token)
    return wrapped


def invalidate(*args):
    scope = current()
    if scope:
        scope.clear()


@event.listens_for(Session, "before_flush")
@event.listens_for(Session, "after_commit")
@event.listens_for(Session, "after_rollback")
def invalidate_session(session, *args):
    invalidate()


@event.listens_for(Session, "do_orm_execute")
def invalidate_on_write(state):
    if state.is_insert or state.is_update or state.is_delete:
        invalidate()


def calculated(doc, complete, name, function):
    """Reuse pure match calculations within the same request. Results are read-only."""
    scope = current()
    if scope is None:
        return function()
    key = (id(doc), complete, name)
    if key in scope.derived:
        scope.derived.move_to_end(key)
        return scope.derived[key][1]
    result = function()
    # Retain the document so Python cannot reuse its identity while cached.
    scope.derived[key] = (doc, result)
    while len(scope.derived) > MAX_SNAPSHOTS * 4:
        scope.derived.popitem(last=False)
    return result
