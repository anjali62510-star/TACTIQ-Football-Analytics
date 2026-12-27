"""Progression observations using the existing progressive-pass classification."""
from .advanced_support import evidence as e, advanced_options, references
from backend.tactiq_analytics.passing import summarize


def start_zone(x):
    return "defensive" if x < 40 else "middle" if x < 80 else "attacking"


def progression_summary(rows):
    metrics = summarize(rows)
    zones = {z: [r for r in rows if r["progressive"] is True and start_zone(r["start_location"][0]) == z]
             for z in ("defensive", "middle", "attacking")}
    return metrics, zones


def add_progression_insights(pass_map, team_ids, t, emit):
    if not pass_map["coverage_complete"]:
        return
    records = pass_map["records"]
    groups = {tid: [r for r in records if r["team_id"] == tid] for tid in team_ids}
    summaries = {tid: progression_summary(rows) for tid, rows in groups.items()}

    def coverage(m):
        return {"attempts": m["attempts"], "evaluable": m["progressive_evaluable"],
                "unknown": m["progressive_unknown"]}

    def counts(m, tid, period=None, player=False):
        return [e("progressive_identified", m["progressive_identified"], "count", "pass_map", tid, period),
                e("progressive_evaluable", m["progressive_evaluable"], "count", "pass_map", tid, period),
                e("progressive_unknown", m["progressive_unknown"], "count", "pass_map", tid, period)]

    for tid in team_ids:
        rows = groups[tid]
        m, zones = summaries[tid]
        if m["progressive_passes"] is not None and m["progressive_passes"] >= t.progression_min_count:
            zone = max(zones, key=lambda z: (len(zones[z]), z))
            selected = zones[zone]
            if len(selected) / m["progressive_passes"] >= t.progression_zone_share:
                emit("progressive_zone_share", "passing", "Progressive passes start in one zone",
                     "A large share of the team's completed progressive passes started in the indicated pitch zone.",
                     [e("zone_progressive_passes", len(selected), "count", "pass_map", tid, zone=zone,
                        event_ids=references(selected)),
                      e("progressive_passes", m["progressive_passes"], "count", "pass_map", tid),
                      e("zone_share", len(selected)/m["progressive_passes"], "share", "pass_map", tid,
                        zone=zone, formula="zone progressive passes / team progressive passes")],
                     team_id=tid, sample=m["progressive_passes"], sample_unit="progressive passes",
                     context=zone, distribution=[{"entity_id": tid, "zone": z, "count": len(group),
                         "completed": len(group), "share": len(group)/m["progressive_passes"],
                         "denominator": m["progressive_passes"]} for z, group in zones.items()],
                     **advanced_options(coverage(m)))
        halves = {p: summarize([r for r in rows if r["period"] == p]) for p in (1, 2)}
        if all(h["progressive_passes"] is not None and h["attempts"] >= t.progression_half_min_attempts
               for h in halves.values()):
            if abs(halves[1]["progressive_passes"] - halves[2]["progressive_passes"]) >= t.progression_half_gap:
                ev = [e("progressive_passes", halves[p]["progressive_passes"], "count", "pass_map", tid, period=p)
                      for p in (1, 2)]
                ev += [e("pass_attempts", halves[p]["attempts"], "count", "pass_map", tid, period=p) for p in (1, 2)]
                emit("progressive_half_change", "passing", "Progressive counts differ by half",
                     "The team's completed progressive-pass counts differ between halves. Counts are not time-adjusted rates.",
                     ev, team_id=tid, sample=sum(h["attempts"] for h in halves.values()), sample_unit="passes",
                     **advanced_options({"first_half_attempts": halves[1]["attempts"],
                                         "second_half_attempts": halves[2]["attempts"]}))
        for pid in sorted({r["player_id"] for r in rows if r["player_id"] is not None}):
            pm = summarize([r for r in rows if r["player_id"] == pid])
            if (pm["progressive_passes"] is None or pm["attempts"] < t.player_progression_min_attempts
                    or pm["progressive_passes"] < t.player_progression_count):
                continue
            ev = [e("progressive_passes", pm["progressive_passes"], "count", "pass_map", pid),
                  e("pass_attempts", pm["attempts"], "count", "pass_map", pid)]
            if (m["progressive_passes"] is not None and m["progressive_passes"] >= t.player_progression_team_min
                    and pm["progressive_passes"] / m["progressive_passes"] >= t.player_progression_share):
                ev += [e("team_progressive_passes", m["progressive_passes"], "count", "pass_map", tid),
                       e("team_progressive_share", pm["progressive_passes"]/m["progressive_passes"], "share",
                         "pass_map", pid, formula="player progressive passes / team progressive passes")]
                rule, title = "player_progressive_share", "Large share of team progression"
            else:
                rule, title = "player_progressive_volume", "Notable progressive-pass contribution"
            emit(rule, "player", title, "The player's classified completed progressive passes meet the configured threshold.",
                 ev, team_id=tid, player_id=pid, sample=pm["attempts"], sample_unit="passes",
                 **advanced_options(coverage(pm)))

    if len(team_ids) == 2:
        a, b = sorted(team_ids)
        ma, mb = summaries[a][0], summaries[b][0]
        if all(m["attempts"] >= t.progression_min_attempts and
               m["progressive_evaluable"] / m["attempts"] >= t.channel_min_coverage for m in (ma, mb)):
            high, low = (a, b) if ma["progressive_identified"] >= mb["progressive_identified"] else (b, a)
            mh, ml = summaries[high][0], summaries[low][0]
            # Unknown passes can increase the lower team's count. Require a robust gap.
            if mh["progressive_identified"] - (ml["progressive_identified"] + ml["progressive_unknown"]) >= t.progression_gap:
                complete = not (ma["progressive_unknown"] or mb["progressive_unknown"])
                emit("progressive_team_gap", "passing", "Progressive-pass counts differ",
                     "Identified progressive passes differ between teams. Unknown classifications are included in the coverage bounds.",
                     counts(ma, a) + counts(mb, b), sample=ma["attempts"]+mb["attempts"], sample_unit="passes",
                     coverage_complete=complete, **advanced_options({"first_team_attempts": ma["attempts"],
                        "first_team_unknown": ma["progressive_unknown"], "second_team_attempts": mb["attempts"],
                        "second_team_unknown": mb["progressive_unknown"]}))
