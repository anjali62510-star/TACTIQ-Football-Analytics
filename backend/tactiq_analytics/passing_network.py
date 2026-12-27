"""Deterministic passing networks from completed source passes."""
from collections import Counter, defaultdict
import math

from .passing import build_pass_map

NETWORK_VERSION = "passing-network-1"


def build_passing_network(snapshot: dict, *, events_complete: bool, team_id: int | None = None,
                          period: int | None = None) -> dict:
    data = build_pass_map(snapshot, events_complete=events_complete, team_id=team_id, period=period)
    return network_from_map(snapshot, data, team_id)


def network_from_map(snapshot, data, team_id=None):
    """Build nodes and directed edges from a validated pass map."""
    complete = data["coverage_complete"]
    names = {p["player_id"]: p.get("name") for p in snapshot["players"]}
    team_names = {t["team_id"]: t.get("name") for t in snapshot["teams"]}
    edges, sent, received, team_completed, excluded = (Counter() for _ in range(5))
    origins = defaultdict(list)
    for r in data["records"]:
        if team_id is not None and r["team_id"] != team_id:
            continue
        if r["outcome"] != "complete":
            continue
        tid, src, dst = r["team_id"], r["player_id"], r["recipient_id"]
        team_completed[tid] += 1
        if src is not None:
            sent[(tid, src)] += 1
            if r["start_location"] is not None:
                origins[(tid, src)].append(r["start_location"])
        if src is None:
            excluded[(tid, "missing_passer")] += 1
        elif dst is None:
            excluded[(tid, "missing_recipient")] += 1
        elif src == dst:
            excluded[(tid, "self_pass")] += 1
        else:
            edges[(tid, src, dst)] += 1
            received[(tid, dst)] += 1
    network_sent = Counter()
    for (tid, src, dst), count in edges.items():
        network_sent[(tid, src)] += count
    nodes = []
    for row in sorted(snapshot["lineups"], key=lambda r: (r["team_id"], r["player_id"])):
        tid, pid = row["team_id"], row["player_id"]
        if team_id is not None and tid != team_id:
            continue
        points = origins[(tid, pid)]
        avg = ([math.fsum(p[i] for p in points) / len(points) for i in (0, 1)] if points else None)
        nodes.append({"team_id": tid, "player_id": pid, "name": names.get(pid),
                      "completed_passes_sent": sent[(tid, pid)] if complete else None,
                      "network_sent": network_sent[(tid, pid)] if complete else None,
                      "completed_passes_received": received[(tid, pid)] if complete else None,
                      "network_involvement": network_sent[(tid, pid)] + received[(tid, pid)] if complete else None,
                      "average_pass_origin": avg, "origin_samples": len(points) if complete else None})
    edge_rows = [{"team_id": tid, "source_player_id": src, "recipient_player_id": dst,
                  "completed_passes": count, "team_completed_share": count / team_completed[tid]}
                 for (tid, src, dst), count in sorted(edges.items())]
    summaries = [{"team_id": tid, "team_name": name,
                  "completed_passes": team_completed[tid] if complete else None,
                  "network_passes": sum(v for (t, _, _), v in edges.items() if t == tid) if complete else None,
                  "excluded": {reason: excluded[(tid, reason)] if complete else None
                               for reason in ("missing_passer", "missing_recipient", "self_pass")}}
                 for tid, name in team_names.items() if team_id is None or tid == team_id]
    return {"match_id": data["match_id"], "network_version": NETWORK_VERSION,
            "coverage_complete": complete, "coordinate_system": data["coordinate_system"],
            "teams": summaries, "nodes": nodes, "edges": edge_rows, "warnings": data["warnings"]}
