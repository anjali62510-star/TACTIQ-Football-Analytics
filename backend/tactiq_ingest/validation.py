"""Validate source structures without requiring optional event attributes."""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any


@dataclass
class Diagnostics:
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def error(self, ref: str, message: str) -> None:
        self.errors.append(f"{ref}: {message}")


def integer(value: Any) -> bool:
    return type(value) is int and value >= 0


def number(value: Any) -> bool:
    return type(value) in (int, float) and math.isfinite(value)


def coordinates(value: Any) -> bool:
    return (isinstance(value, list) and len(value) in (2, 3)
            and all(number(v) for v in value)
            and 0 <= value[0] <= 120 and 0 <= value[1] <= 80)


def validate_events(events: Any, team_ids: set[int]) -> Diagnostics:
    result = Diagnostics()
    if not isinstance(events, list):
        result.error("events", "expected an array")
        return result
    seen = set()
    for i, event in enumerate(events):
        ref = f"event[{i}]"
        if not isinstance(event, dict):
            result.error(ref, "expected an object")
            continue
        eid = event.get("id")
        if not isinstance(eid, str) or not eid:
            result.error(ref, "missing event ID")
        elif eid in seen:
            result.error(ref, "duplicate event ID")
        else:
            seen.add(eid)
        for key in ("index", "period"):
            if not integer(event.get(key)):
                result.error(ref, f"invalid {key}")
        if not isinstance(event.get("timestamp"), str):
            result.error(ref, "invalid timestamp")
        for key in ("type", "team"):
            obj = event.get(key)
            if not isinstance(obj, dict) or not integer(obj.get("id")):
                result.error(ref, f"invalid {key} reference")
        team = event.get("team")
        if isinstance(team, dict) and integer(team.get("id")) and team["id"] not in team_ids:
            result.error(ref, "team not in match")
        player = event.get("player")
        if player is not None and (not isinstance(player, dict) or not integer(player.get("id"))):
            result.error(ref, "invalid player reference")
        if event.get("location") is not None and not coordinates(event["location"]):
            result.error(ref, "invalid location")
        for kind in ("pass", "shot"):
            attrs = event.get(kind)
            if attrs is None:
                continue
            if not isinstance(attrs, dict):
                result.error(ref, f"invalid {kind} attributes")
                continue
            if attrs.get("end_location") is not None and not coordinates(attrs["end_location"]):
                result.error(ref, f"invalid {kind} end_location")
            if kind == "shot" and attrs.get("statsbomb_xg") is not None:
                xg = attrs["statsbomb_xg"]
                if not number(xg) or not 0 <= xg <= 1:
                    result.error(ref, "invalid shot xG")
            if kind == "pass":
                for key in ("recipient", "outcome"):
                    val = attrs.get(key)
                    if val is not None and (not isinstance(val, dict) or not integer(val.get("id"))):
                        result.error(ref, f"invalid pass {key}")
    return result


def validate_lineups(lineups: Any, team_ids: set[int]) -> Diagnostics:
    result = Diagnostics()
    if not isinstance(lineups, list):
        result.error("lineups", "expected an array")
        return result
    seen_teams, seen_players = set(), set()
    for team in lineups:
        if not isinstance(team, dict) or not integer(team.get("team_id")):
            result.error("lineups", "invalid team")
            continue
        tid = team["team_id"]
        if tid not in team_ids or tid in seen_teams:
            result.error("lineups", "unknown or duplicate team")
        seen_teams.add(tid)
        players = team.get("lineup")
        if not isinstance(players, list):
            result.error("lineups", "invalid player list")
            continue
        for player in players:
            if not isinstance(player, dict) or not integer(player.get("player_id")):
                result.error("lineups", "invalid player")
                continue
            pid = player["player_id"]
            if pid in seen_players:
                result.error("lineups", f"duplicate player {pid}")
            seen_players.add(pid)
            positions = player.get("positions")
            if positions is None:
                result.warnings.append(f"player {pid}: positions unavailable")
            elif not isinstance(positions, list):
                result.error(f"player {pid}", "invalid positions")
            else:
                for pos in positions:
                    if not isinstance(pos, dict) or not integer(pos.get("position_id")):
                        result.error(f"player {pid}", "invalid position reference")
                        continue
                    for key in ("from", "to"):
                        if pos.get(key) is not None and not isinstance(pos[key], str):
                            result.error(f"player {pid}", f"invalid position {key}")
                    for key in ("from_period", "to_period"):
                        if pos.get(key) is not None and not integer(pos[key]):
                            result.error(f"player {pid}", f"invalid position {key}")
    if seen_teams != team_ids:
        result.error("lineups", "missing match team")
    return result
