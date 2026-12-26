"""Calculate player metrics from a local canonical v2 export."""
import argparse
import json
import sys
from pathlib import Path

from .player import calculate_player_metrics


def main() -> int:
    parser = argparse.ArgumentParser(description="Calculate player match metrics")
    parser.add_argument("--match", type=int, required=True)
    parser.add_argument("--player", type=int, help="Show detailed metrics for one player")
    parser.add_argument("--storage", type=Path, default=Path("data"))
    parser.add_argument("--incomplete", action="store_true")
    parser.add_argument("--json", action="store_true", help="Print the complete result as JSON")
    args = parser.parse_args()
    path = args.storage / "processed" / str(args.match) / "canonical-v2.json"
    try:
        snapshot = json.loads(path.read_text(encoding="utf-8-sig"))
        if snapshot["match"]["match_id"] != args.match:
            raise ValueError("Match ID differs from filename")
        result = calculate_player_metrics(snapshot, events_complete=not args.incomplete)
        if args.player is not None:
            player = next((p for p in result["players"] if p["player_id"] == args.player), None)
            if player is None:
                raise ValueError("Player not found in match lineup")
            print(json.dumps(player, ensure_ascii=True, indent=2))
        elif args.json:
            print(json.dumps(result, ensure_ascii=True, indent=2))
        else:
            print(f"Match {args.match} | {result['metric_version']}")
            for p in result["players"]:
                m = p["metrics"]
                if p["started"] is False and not p["substituted_on"] and not any(
                    m[k] for k in ("shots", "passes_attempted", "tackles", "fouls_committed")
                ):
                    continue
                minutes = "?" if p["playing_seconds"] is None else f"{p['playing_seconds'] / 60:.1f}"
                print(f"{p['team_id']} {p['player_id']} {ascii(p['player_name'])} "
                      f"min={minutes} G={m['goals']} A={m['assists']} "
                      f"SH={m['shots']} P={m['completed_passes']}/{m['passes_attempted']}")
        for warning in result["warnings"]:
            print(f"Warning: {warning}", file=sys.stderr)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"Could not calculate player metrics: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
