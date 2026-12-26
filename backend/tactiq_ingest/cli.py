"""Run from the repository root with python -m backend.tactiq_ingest.cli."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .pipeline import ingest_match
from .source import MATCHES, SourceError


def main() -> int:
    parser = argparse.ArgumentParser(description="Ingest selected pinned StatsBomb matches")
    parser.add_argument("--storage", type=Path, default=Path("data"))
    parser.add_argument("--match", type=int, choices=sorted(MATCHES), action="append",
                        help="Repeat to select matches; defaults to all three")
    args = parser.parse_args()
    failed = False
    for match_id in dict.fromkeys(args.match or MATCHES):
        try:
            result = ingest_match(args.storage, match_id)
            failed |= bool(result["errors"])
            print(json.dumps(result, ensure_ascii=True))
        except (SourceError, OSError, ValueError) as exc:
            failed = True
            print(json.dumps({"match_id": match_id, "error": str(exc)}), file=sys.stderr)
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
