"""Team-level half comparisons using the existing shot map."""
from .advanced_support import evidence as e, advanced_options, references
from backend.tactiq_analytics.shots import summarize


def add_period_insights(shot_map, thresholds, emit):
    if not shot_map["coverage_complete"]:
        return
    records = shot_map["records"]
    for tid in sorted({r["team_id"] for r in records}):
        halves = {p: [r for r in records if r["team_id"] == tid and r["period"] == p] for p in (1, 2)}
        if min(map(len, halves.values())) < thresholds.half_min_shots:
            continue
        a, b = halves[1], halves[2]
        coverage = {"first_half_shots": len(a), "second_half_shots": len(b)}
        counts = [e("shots", len(rows), "count", "shot_map", tid, period=p,
                    event_ids=references(rows)) for p, rows in halves.items()]
        if abs(len(a) - len(b)) >= thresholds.half_shot_gap:
            emit("team_half_shot_change", "attacking", "Team shot counts differ by half",
                 "The team's recorded shot counts differ between the first and second halves. Counts are not time-adjusted rates.",
                 counts, team_id=tid, sample=len(a)+len(b), sample_unit="shots", **advanced_options(coverage))
        xg = {p: summarize(rows, complete=True)["xg"] for p, rows in halves.items()}
        if any(v is None for v in xg.values()):
            continue
        if abs(xg[1] - xg[2]) >= thresholds.half_xg_gap:
            emit("team_half_xg_change", "attacking", "Chance generation differs by half",
                 "The team's supplied shot xG totals differ between halves. Shot counts provide context for the totals.",
                 counts + [e("xg", xg[p], "xG", "shot_map", tid, period=p,
                             formula="sum of supplied shot xG") for p in (1, 2)],
                 team_id=tid, sample=len(a)+len(b), sample_unit="shots", **advanced_options(coverage))
