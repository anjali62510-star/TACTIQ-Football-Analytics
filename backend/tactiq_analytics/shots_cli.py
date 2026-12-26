"""Calculate shot analytics or export shot-map records."""
import argparse
import json
import sys
from pathlib import Path

from .shot_map import build_shot_map
from .shots import calculate_shot_analytics


def main() -> int:
    parser = argparse.ArgumentParser(description="Calculate detailed shot analytics")
    parser.add_argument("--match", type=int, required=True)
    parser.add_argument("--storage", type=Path, default=Path("data"))
    parser.add_argument("--side", choices=("home", "away"))
    parser.add_argument("--incomplete", action="store_true")
    parser.add_argument("--map", action="store_true", help="Print shot-map JSON")
    parser.add_argument("--json", action="store_true", help="Print full analytics JSON")
    args = parser.parse_args()
    path = args.storage / "processed" / str(args.match) / "canonical-v2.json"
    try:
        snapshot = json.loads(path.read_text(encoding="utf-8-sig"))
        if snapshot["match"]["match_id"] != args.match:
            raise ValueError("Match ID differs from filename")
        tid = snapshot["match"][args.side + "_team_id"] if args.side else None
        fn = build_shot_map if args.map else calculate_shot_analytics
        result = fn(snapshot, events_complete=not args.incomplete, team_id=tid)
        if args.map or args.json:
            print(json.dumps(result, ensure_ascii=True, indent=2))
        else:
            print(f"Match {args.match} | {result['metric_version']}")
            for team in result["teams"]:
                m = team["metrics"]
                xg = "?" if m["xg"] is None else f"{m['xg']:.3f}"
                print(f"{team['team_id']} {ascii(team['team_name'])}: "
                      f"shots={m['shots']} goals={m['goals']} xG={xg}")
        for warning in result["warnings"]:
            print(f"Warning: {warning}", file=sys.stderr)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"Could not calculate shot analytics: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
