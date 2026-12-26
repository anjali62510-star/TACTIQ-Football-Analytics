"""Load local canonical snapshots into an explicitly configured database."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.exc import SQLAlchemyError

from backend.tactiq_ingest.source import MATCHES
from .loader import LoadError, load_match
from .models import Base
from .session import make_engine, session_factory


def dry_run_engine():
    engine = create_engine("sqlite://")

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, _):
        connection.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(engine)
    return engine


def main() -> int:
    parser = argparse.ArgumentParser(description="Load local canonical v2 snapshots")
    parser.add_argument("--storage", type=Path, default=Path("data"))
    parser.add_argument("--match", type=int, choices=sorted(MATCHES), action="append")
    parser.add_argument("--dry-run", action="store_true",
                        help="Validate in disposable SQLite; never connect to DATABASE_URL")
    args = parser.parse_args()
    try:
        engine = dry_run_engine() if args.dry_run else make_engine()
    except (RuntimeError, SQLAlchemyError, ImportError):
        print("Database configuration unavailable. Set DATABASE_URL and install database dependencies.",
              file=sys.stderr)
        return 1
    if not args.dry_run and engine.dialect.name != "postgresql":
        engine.dispose()
        print("DATABASE_URL must select PostgreSQL for persistent imports.", file=sys.stderr)
        return 1
    failed = False
    try:
        factory = session_factory(engine)
        for mid in dict.fromkeys(args.match or MATCHES):
            path = args.storage / "processed" / str(mid) / "canonical-v2.json"
            try:
                doc = json.loads(path.read_text(encoding="utf-8"))
                if not isinstance(doc, dict) or not isinstance(doc.get("match"), dict):
                    raise LoadError("Expected a canonical match object")
                if doc["match"].get("match_id") != mid:
                    raise LoadError("Snapshot match ID differs from filename")
                result = load_match(factory, doc, dry_run=args.dry_run)
                if args.dry_run and result["status"] == "imported":
                    result["status"] = "would_import"
                print(json.dumps(result, ensure_ascii=True))
            except (LoadError, OSError, ValueError, SQLAlchemyError) as exc:
                failed = True
                message = "Database operation failed; check connection and migrations" if isinstance(exc, SQLAlchemyError) else str(exc)
                print(json.dumps({"match_id": mid, "error": message}), file=sys.stderr)
    finally:
        engine.dispose()
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
