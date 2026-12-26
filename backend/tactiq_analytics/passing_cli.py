"""Calculate passing analytics, pass maps or network data."""
import argparse
import json
import sys
from pathlib import Path

from .passing import build_pass_map, calculate_passing_analytics
from .passing_network import build_passing_network


def main() -> int:
    parser = argparse.ArgumentParser(description="Calculate passing analytics")
    parser.add_argument("--match", type=int, required=True)
    parser.add_argument("--storage", type=Path, default=Path("data"))
    parser.add_argument("--side", choices=("home", "away"))
    parser.add_argument("--period", type=int, choices=(1, 2, 3, 4))
    parser.add_argument("--incomplete", action="store_true")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--map", action="store_true")
    mode.add_argument("--network", action="store_true")
    mode.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        path = args.storage / "processed" / str(args.match) / "canonical-v2.json"
        snapshot = json.loads(path.read_text(encoding="utf-8-sig"))
        if snapshot["match"]["match_id"] != args.match:
            raise ValueError("Match ID differs from filename")
        tid = snapshot["match"][args.side + "_team_id"] if args.side else None
        fn = build_pass_map if args.map else build_passing_network if args.network else calculate_passing_analytics
        result = fn(snapshot, events_complete=not args.incomplete, team_id=tid, period=args.period)
        if args.map or args.network or args.json:
            print(json.dumps(result, ensure_ascii=True, indent=2))
        else:
            print(f"Match {args.match} | {result['metric_version']}")
            for t in result["teams"]:
                m = t["metrics"]
                pct = "?" if m["completion_pct"] is None else f"{m['completion_pct']:.1f}%"
                print(f"{t['team_id']} {ascii(t['team_name'])}: attempts={m['attempts']} "
                      f"completed={m['completed']} completion={pct} progressive_known={m['progressive_identified']}")
        for warning in result["warnings"]:
            print(f"Warning: {warning}", file=sys.stderr)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"Could not calculate passing analytics: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
