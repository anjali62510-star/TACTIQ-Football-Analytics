"""Load local canonical snapshots into an explicitly configured database."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError

from backend.tactiq_ingest.source import MATCHES
from backend.tactiq_ingest.manifest import external_storage, load_manifest, validate_document
from backend.tactiq_ingest.wsl_scope import require_ingestion_enabled
from .isolation import external_database_url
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
    parser.add_argument("--storage", type=Path)
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--match", type=int, choices=sorted(MATCHES), action="append")
    selection.add_argument("--manifest", type=Path)
    parser.add_argument("--dry-run", action="store_true",
                        help="Validate in disposable SQLite; never connect to DATABASE_URL")
    args = parser.parse_args()
    try:
        manifest = load_manifest(args.manifest) if args.manifest else None
        if manifest:
            require_ingestion_enabled(manifest)
        args.storage = external_storage(args.storage) if manifest else (args.storage or Path("data"))
        if args.dry_run:
            engine = dry_run_engine()
        else:
            if manifest is None:
                raise ValueError("Persistent imports require the dedicated approved runner")
            url = make_url(external_database_url())
            if url.get_backend_name() != "sqlite" or not url.database or not Path(url.database).is_file():
                raise RuntimeError("Apply migrations to the intended SQLite file first")
            engine = make_engine(url)
    except ValueError as exc:
        print(f"Import blocked: {exc}", file=sys.stderr)
        return 1
    except (RuntimeError, SQLAlchemyError, ImportError):
        print("Database unavailable. Apply migrations to the intended SQLite file first.",
              file=sys.stderr)
        return 1
    if not args.dry_run and (engine.dialect.name != "sqlite" or not engine.url.database or engine.url.database == ":memory:"):
        engine.dispose()
        print("Persistent imports require a SQLite file URL.", file=sys.stderr)
        return 1
    failed = False
    try:
        factory = session_factory(engine)
        for mid in dict.fromkeys(manifest.match_ids if manifest else (args.match or MATCHES)):
            path = args.storage / "processed" / str(mid) / "canonical-v2.json"
            try:
                doc = json.loads(path.read_text(encoding="utf-8"))
                if not isinstance(doc, dict) or not isinstance(doc.get("match"), dict):
                    raise LoadError("Expected a canonical match object")
                if doc["match"].get("match_id") != mid:
                    raise LoadError("Snapshot match ID differs from filename")
                if manifest:
                    validate_document(doc, manifest, mid)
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
