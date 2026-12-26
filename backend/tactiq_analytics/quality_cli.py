"""Run reproducible analytics quality checks on local canonical exports."""
import argparse
import json
import sys
from pathlib import Path

from .quality import verify_match

DEFAULT_MATCHES = (3869519, 3869685, 8658)


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify TACTIQ analytics consistency")
    parser.add_argument("--match", type=int, action="append", help="Repeat to select matches")
    parser.add_argument("--storage", type=Path, default=Path("data"))
    parser.add_argument("--incomplete", action="store_true", help="Declare partial source coverage")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    reports = []
    try:
        for mid in dict.fromkeys(args.match or DEFAULT_MATCHES):
            path = args.storage / "processed" / str(mid) / "canonical-v2.json"
            snapshot = json.loads(path.read_text(encoding="utf-8-sig"))
            if snapshot["match"]["match_id"] != mid:
                raise ValueError("Match ID differs from filename")
            reports.append(verify_match(snapshot, events_complete=not args.incomplete))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"Verification could not run: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(reports, ensure_ascii=True, indent=2))
    else:
        for report in reports:
            statuses = ", ".join(f"{name}={check['status']}" for name, check in report["checks"].items())
            print(f"{report['match_id']} events={report['source_events']} {statuses}")
            for warning in report["warnings"] + report["unavailable_metrics"]:
                print(f"  {warning}")
            for check in report["checks"].values():
                for failure in check["failures"]:
                    print(f"  Failure: {failure}")
    if any(c["status"] == "fail" for r in reports for c in r["checks"].values()):
        return 1
    return 2 if any(c["status"] == "unavailable" for r in reports for c in r["checks"].values()) else 0


if __name__ == "__main__":
    sys.exit(main())
