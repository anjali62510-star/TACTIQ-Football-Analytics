"""Map validated StatsBomb records to the TACTIQ logical contract."""
from __future__ import annotations

import re
from typing import Any

VERSION = "1"


def elapsed_ms(timestamp: str) -> int:
    match = re.fullmatch(r"(\d{2}):(\d{2}):(\d{2})(?:\.(\d{1,3}))?", timestamp)
    if not match:
        raise ValueError(f"Invalid period timestamp: {timestamp}")
    hours, minutes, seconds, fraction = match.groups()
    if int(minutes) > 59 or int(seconds) > 59:
        raise ValueError(f"Invalid period timestamp: {timestamp}")
    return ((int(hours) * 60 + int(minutes)) * 60 + int(seconds)) * 1000 + int((fraction or "").ljust(3, "0"))


def normalize_event(event: dict[str, Any], match_id: int, competition_id: int,
                    season_id: int) -> dict[str, Any]:
    player = event.get("player") or {}
    possession_team = event.get("possession_team") or {}
    return {
        "match_id": match_id, "competition_id": competition_id, "season_id": season_id,
        "event_id": event["id"], "event_index": event["index"],
        "period": event["period"], "timestamp": event["timestamp"],
        "elapsed_ms": elapsed_ms(event["timestamp"]),
        "team_id": event["team"]["id"], "player_id": player.get("id"),
        "event_type_id": event["type"]["id"], "event_type_name": event["type"].get("name"),
        "possession_id": event.get("possession"), "possession_team_id": possession_team.get("id"),
        "location": event.get("location"), "pass": event.get("pass"),
        "shot": event.get("shot"), "related_events": event.get("related_events"),
        "source_attributes": event,
    }


def normalize_lineups(lineups: list[dict], match_id: int) -> list[dict]:
    return [{"match_id": match_id, "team_id": team["team_id"],
             "team_name": team.get("team_name"), "players": team["lineup"]}
            for team in lineups]
