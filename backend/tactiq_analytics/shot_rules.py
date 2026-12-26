"""Shared StatsBomb shot classification for match analytics."""
from dataclasses import dataclass
import math

ON_TARGET = {"Goal", "Saved", "Saved to Post"}
OFF_TARGET = {"Off T", "Post", "Wayward", "Saved Off Target"}
BLOCKED = {"Blocked"}


def label(value):
    return value.get("name") if isinstance(value, dict) else None


@dataclass(frozen=True)
class ShotClassification:
    outcome: str | None
    category: str
    penalty: bool | None
    xg: float | None


def classify_shot(shot: dict) -> ShotClassification | None:
    """Return None for own goals, otherwise classify the supplied shot."""
    outcome = label(shot.get("outcome"))
    shot_type = label((shot.get("attributes") or {}).get("type"))
    if outcome == "Own Goal" or shot_type == "Own Goal":
        return None
    xg = shot.get("xg")
    if xg is not None and (type(xg) not in (int, float) or not math.isfinite(xg) or not 0 <= xg <= 1):
        raise ValueError("Invalid shot xG")
    category = ("goal" if outcome == "Goal" else "saved" if outcome in ON_TARGET else
                "off_target" if outcome in OFF_TARGET else "blocked" if outcome in BLOCKED else
                "unclassified")
    return ShotClassification(outcome, category, None if shot_type is None else shot_type == "Penalty", xg)
