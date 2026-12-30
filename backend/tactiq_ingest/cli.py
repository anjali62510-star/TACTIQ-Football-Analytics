"""Run from the repository root with python -m backend.tactiq_ingest.cli."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .pipeline import ingest_match
from .source import MATCHES, SourceError
from .manifest import external_storage, load_manifest, preflight


def main() -> int:
    parser = argparse.ArgumentParser(description="Ingest selected pinned StatsBomb matches")
    parser.add_argument("--storage", type=Path)
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--manifest", type=Path)
    selection.add_argument("--match", type=int, choices=sorted(MATCHES), action="append",
                        help="Repeat to select matches; defaults to all three")
    parser.add_argument("--preflight", action="store_true", help="Validate manifest against pinned catalogs only")
    args = parser.parse_args()
    if args.preflight and not args.manifest:
        parser.error("--preflight requires --manifest")
    try:
        manifest = load_manifest(args.manifest) if args.manifest else None
        args.storage = external_storage(args.storage) if manifest else (args.storage or Path("data"))
        if manifest:
            print(json.dumps({"preflight": preflight(args.storage, manifest)}), flush=True)
        if args.preflight:
            return 0
    except (ValueError, OSError, SourceError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 1
    failed = False
    for match_id in dict.fromkeys(manifest.match_ids if manifest else (args.match or MATCHES)):
        try:
            result = ingest_match(args.storage, match_id, manifest)
            failed |= bool(result["errors"])
            print(json.dumps(result, ensure_ascii=True))
        except (SourceError, OSError, ValueError) as exc:
            failed = True
            print(json.dumps({"match_id": match_id, "error": str(exc)}), file=sys.stderr)
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
