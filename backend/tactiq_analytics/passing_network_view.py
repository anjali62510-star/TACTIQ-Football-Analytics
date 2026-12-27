"""Filtered network summaries using the same pass classifications as passing analytics."""
from collections import Counter, defaultdict

from .passing import build_pass_map, summarize
from .passing_network import network_from_map


class NetworkFilterError(ValueError):
    """A requested team or player is outside the match."""


def build_network_view(snapshot, *, events_complete, team_id=None, player_id=None, min_volume=1):
    if min_volume < 1:
        raise NetworkFilterError("Minimum pass volume must be positive.")
    teams = {t["team_id"] for t in snapshot["teams"]}
    roster = {r["player_id"]: r["team_id"] for r in snapshot["lineups"]}
    if team_id is not None and team_id not in teams:
        raise NetworkFilterError("Team is outside this match.")
    if player_id is not None and (player_id not in roster or
                                  (team_id is not None and roster[player_id] != team_id)):
        raise NetworkFilterError("Player is outside the selected match or team.")
    passes = build_pass_map(snapshot, events_complete=events_complete)
    network = network_from_map(snapshot, passes, team_id)
    complete = passes["coverage_complete"]
    edges = [e for e in network["edges"] if e["completed_passes"] >= min_volume and
             (player_id is None or player_id in (e["source_player_id"], e["recipient_player_id"]))]
    pairs = {(e["team_id"], e["source_player_id"], e["recipient_player_id"]) for e in edges}

    def in_scope(row):
        if team_id is not None and row["team_id"] != team_id:
            return False
        if player_id is not None and player_id not in (row["player_id"], row["recipient_id"]):
            return False
        # At threshold one, retain all eligible passes, including unlinked attempts.
        return min_volume == 1 or (row["team_id"], row["player_id"], row["recipient_id"]) in pairs

    rows = [r for r in passes["records"] if in_scope(r)]
    sent = defaultdict(list)
    received, involvement = Counter(), Counter()
    for row in rows:
        key = (row["team_id"], row["player_id"])
        sent[key].append(row)
        if row["outcome"] == "complete" and row["recipient_id"] is not None and row["recipient_id"] != row["player_id"]:
            received[(row["team_id"], row["recipient_id"])] += 1
    for edge in edges:
        for pid in (edge["source_player_id"], edge["recipient_player_id"]):
            involvement[(edge["team_id"], pid)] += edge["completed_passes"]
    players = []
    for node in network["nodes"]:
        key = (node["team_id"], node["player_id"])
        if player_id is not None and key[1] != player_id and not involvement[key]:
            continue
        players.append({"team_id": key[0], "player_id": key[1], "name": node["name"],
                        "passing": summarize(sent[key], complete),
                        "completed_received": received[key] if complete else None,
                        "visible_involvement": involvement[key] if complete else None})
    ranked = sorted((p for p in players if p["visible_involvement"]),
                    key=lambda p: (-p["visible_involvement"], p["team_id"], p["player_id"]))
    network["edges"] = edges
    network["view"] = {"team_id": team_id, "player_id": player_id, "min_volume": min_volume,
                       "metrics": summarize(rows, complete), "players": players,
                       "most_connected": ranked[:5], "visible_edges": len(edges) if complete else None,
                       "visible_completed": sum(e["completed_passes"] for e in edges) if complete else None}
    return network
