"""Explicit bounds for analytical windows, independent of response pagination."""
import os

HARD_LIMIT = 500


def configured_limit():
    try:
        value = int(os.environ.get("TACTIQ_ANALYTICAL_MATCH_LIMIT", "200"))
    except ValueError as exc:
        raise ValueError("Invalid TACTIQ_ANALYTICAL_MATCH_LIMIT") from exc
    if not 1 <= value <= HARD_LIMIT:
        raise ValueError("Analytical match limit must be between 1 and 500")
    return value


def validate_selection(eligible, requested=None):
    """Return IDs without truncation. Ordering remains the caller's responsibility."""
    available = set(eligible)
    if requested is not None:
        if not requested or len(requested) != len(set(requested)):
            raise ValueError("Select distinct matches.")
        selected = set(requested)
        if not selected <= available:
            raise ValueError("Selected matches must belong to the requested scope.")
    else:
        selected = available
    if len(selected) > configured_limit():
        raise ValueError(f"Select at most {configured_limit()} matches or narrow the scope.")
    return selected
