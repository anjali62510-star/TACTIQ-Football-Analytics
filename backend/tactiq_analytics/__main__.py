"""Calculate team metrics from a local canonical v2 export."""
import argparse
import json
import sys
from pathlib import Path

from .team import calculate_team_metrics


def main() -> int:
    parser = argparse.ArgumentParser(description="Calculate team match performance")
    parser.add_argument("--match", type=int, required=True)
    parser.add_argument("--storage", type=Path, default=Path("data"))
    parser.add_argument("--incomplete", action="store_true", help="Mark event coverage incomplete")
    args = parser.parse_args()
    path = args.storage / "processed" / str(args.match) / "canonical-v2.json"
    try:
        snapshot = json.loads(path.read_text(encoding="utf-8"))
        if snapshot["match"]["match_id"] != args.match:
            raise ValueError("Match ID differs from filename")
        print(json.dumps(calculate_team_metrics(snapshot, events_complete=not args.incomplete),
                         ensure_ascii=True, indent=2))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"Could not calculate match metrics: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
