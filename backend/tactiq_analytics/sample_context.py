"""Descriptive exposure and comparison context over selected match rows."""
from collections import Counter
import math
from backend.tactiq_ingest.coverage import coverage_summary


def appearance(row):
    status = row.get("appearance_status")
    if status is not None:
        return {"confirmed": True, "listed": False, "unknown": None}[status]
    if row.get("started") is True or row.get("substituted_on") is True:
        return True
    if row.get("started") is False and row.get("substituted_on") is False:
        return False
    return None


def per90(total, seconds):
    if (type(total) not in (int, float) or not math.isfinite(total)
            or type(seconds) not in (int, float) or not math.isfinite(seconds) or seconds <= 0):
        return None
    return total * 5400 / seconds


def exposure(rows, totals):
    confirmed = [r for r in rows if appearance(r) is True]
    unknown = sum(appearance(r) is None for r in rows)
    seconds = [r.get("playing_seconds") for r in confirmed]
    valid = [v for v in seconds if type(v) in (int, float) and math.isfinite(v) and v > 0]
    complete = bool(confirmed) and not unknown and len(valid) == len(confirmed)
    duration = math.fsum(valid) if complete else None
    return {"selected_matches": len(rows), "confirmed_appearances": len(confirmed),
            "unknown_appearances": unknown, "estimated_seconds": duration,
            "time_complete": complete, "timed_appearances": len(valid),
            "per_90": {k: per90(v, duration) for k, v in totals.items() if not k.endswith("_pct")}}


def sample_context(rows, mode):
    selected = [r for r in rows if mode != "player" or appearance(r) is True]
    opponents = Counter(r.get("opponent_id") for r in selected if r.get("opponent_id") is not None)
    names = {r.get("opponent_id"): r.get("opponent_name") for r in selected}
    sides = Counter(r.get("side") for r in selected)
    dates = sorted(str(r["date"]) for r in selected if r.get("date") is not None)
    return {"selected_matches": len(rows), "context_matches": len(selected),
            "unknown_appearances": sum(appearance(r) is None for r in rows) if mode == "player" else 0,
            "home": sides["home"], "away": sides["away"],
            "unknown_venue": len(selected) - sides["home"] - sides["away"],
            "unknown_opponents": sum(r.get("opponent_id") is None for r in selected),
            "opponents": [{"id": k, "name": names.get(k), "matches": n} for k,n in sorted(opponents.items())],
            "dates": dates, "undated": len(selected) - len(dates),
            "source_reconciliation": dict(Counter(r.get("source_coverage", "unverified") for r in selected)),
            "coverage": coverage_summary(selected),
            "event_coverage": "unverified",  # No authoritative upstream expected counts.
            "missing_provenance": sum(r.get("source_available", r.get("source_revision", True) is not None) is False for r in selected)}


def compare_context(left, right, left_exposure=None, right_exposure=None):
    """Flags describe sample composition. They are not statistical confidence."""
    warnings = []
    def flag(code, message):
        warnings.append({"code": code, "message": message})
    a,b = left, right
    if not a["context_matches"] or not b["context_matches"]:
        flag("empty_sample", "One or both samples have no confirmed context matches.")
    if a["context_matches"] != b["context_matches"]:
        flag("unequal_matches", "The samples contain different numbers of context matches.")
    if not a["undated"] and not b["undated"] and a["dates"] != b["dates"]:
        flag("date_windows", "The recorded match dates differ.")
    if a["undated"] or b["undated"]:
        flag("missing_dates", "Some match dates are unavailable.")
    if a["context_matches"] or b["context_matches"]:
        flag("unknown_coverage", "Upstream completeness is unknown; comparisons describe observed events only.")
    if any(s.get("coverage", {}).get("incomplete_matches", 0) or
           s.get("coverage", {}).get("unavailable_matches", 0) for s in (a, b)):
        flag("incomplete_coverage", "Some matches have incomplete or unavailable event data.")
    if a["missing_provenance"] or b["missing_provenance"]:
        flag("missing_provenance", "Some selected matches lack recorded source provenance.")
    if a["unknown_appearances"] or b["unknown_appearances"]:
        flag("unknown_appearances", "Some listed player appearances could not be confirmed.")
    x = {o["id"] for o in a["opponents"]}
    y = {o["id"] for o in b["opponents"]}
    shared = sorted(x & y)
    if a["unknown_opponents"] or b["unknown_opponents"]:
        flag("missing_opponents", "Some opponent identities are unavailable.")
    counts_a = {o["id"]: o["matches"] for o in a["opponents"]}
    counts_b = {o["id"]: o["matches"] for o in b["opponents"]}
    if x and y and not a["unknown_opponents"] and not b["unknown_opponents"] and (x != y or any(counts_a[k] * b["context_matches"] !=
                                  counts_b[k] * a["context_matches"] for k in x & y)):
        flag("opponent_coverage", "Opponent coverage differs; results are descriptive and not opponent-adjusted.")
    if a["unknown_venue"] or b["unknown_venue"]:
        flag("missing_venue", "Some venues are unavailable.")
    na, nb = a["home"] + a["away"], b["home"] + b["away"]
    if na and nb and not a["unknown_venue"] and not b["unknown_venue"] and a["home"] * nb != b["home"] * na:
        flag("venue_mix", "Home/away distributions differ.")
    if left_exposure is not None and right_exposure is not None:
        if not left_exposure["time_complete"] or not right_exposure["time_complete"]:
            flag("missing_time", "Estimated playing time is incomplete or unavailable; per-90 rates are unavailable.")
        elif left_exposure["estimated_seconds"] != right_exposure["estimated_seconds"]:
            flag("unequal_exposure", "Estimated playing-time exposure differs.")
    status = ("incomplete" if any(w["code"].startswith("missing_") or w["code"] in
              ("unknown_appearances", "empty_sample", "incomplete_coverage") for w in warnings) else
              "context_differences" if warnings else "descriptive")
    return {"status": status, "shared_opponent_ids": shared, "warnings": warnings,
            "opponent_adjusted": False}
