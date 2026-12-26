"""Shared StatsBomb pass classification and spatial conventions."""
import math

INCOMPLETE_PASSES = {"Incomplete", "Out", "Pass Offside", "Injury Clearance"}


def classify_pass(record: dict) -> str:
    outcome = record.get("outcome")
    if outcome is None:
        return "complete"
    name = outcome.get("name") if isinstance(outcome, dict) else None
    return "incomplete" if name in INCOMPLETE_PASSES else "unknown"


def key_pass_ids(links):
    ids = set()
    for link in links:
        if link.get("kind") == "key_pass":
            ids.add(link.get("target_event_id"))
        elif link.get("kind") == "assisted_shot":
            ids.add(link.get("event_id"))
    return ids


def is_key_pass(event_id, record, linked_ids):
    return (record.get("attributes") or {}).get("shot_assist") is True or event_id in linked_ids


def normalize_location(value, direction="left_to_right"):
    """Return attacking-right pitch coordinates, or None for missing/invalid data."""
    if direction not in ("left_to_right", "right_to_left", None):
        raise ValueError("Unknown attacking direction")
    if direction is None or not isinstance(value, (list, tuple)) or len(value) < 2:
        return None
    x, y = value[:2]
    if (any(type(v) not in (int, float) or not math.isfinite(v) for v in (x, y))
            or not 0 <= x <= 120 or not 0 <= y <= 80):
        return None
    return [x, y] if direction == "left_to_right" else [120 - x, 80 - y]


def progressive_pass(start, end, outcome, direction="left_to_right"):
    """Completed forward passes meeting zone-dependent x-distance thresholds."""
    a, b = normalize_location(start, direction), normalize_location(end, direction)
    if outcome == "incomplete":
        return False
    if outcome != "complete" or a is None or b is None:
        return None
    # Own-half to own-half, own-half to opposition-half, and opposition-half starts.
    threshold = (30 if b[0] < 60 else 15) if a[0] < 60 else 10
    return b[0] - a[0] >= threshold
