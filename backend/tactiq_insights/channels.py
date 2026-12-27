"""Directed passing channels in StatsBomb attacking coordinates."""
from collections import defaultdict

from .advanced_support import evidence as e, advanced_options, references

LANES = ("left", "central", "right")


def lane(y):
    return LANES[min(2, int(y * 3 / 80))]


def channel(record):
    a, b = record["start_location"], record["end_location"]
    return None if a is None or b is None else lane(a[1]) + " to " + lane(b[1])


def channel_summary(records):
    groups = defaultdict(list)
    for row in records:
        key = channel(row)
        if key is not None:
            groups[key].append(row)
    mapped = sum(map(len, groups.values()))
    return {"attempts": len(records), "mapped": mapped, "channels": {
        a + " to " + b: {
            "attempts": len(groups[a + " to " + b]),
            "completed": (None if any(r["outcome"] == "unknown" for r in groups[a + " to " + b])
                          else sum(r["outcome"] == "complete" for r in groups[a + " to " + b])),
            "records": groups[a + " to " + b]}
        for a in LANES for b in LANES}}


def add_channel_insights(pass_map, team_ids, t, emit):
    if not pass_map["coverage_complete"]:
        return
    summaries = {tid: channel_summary([r for r in pass_map["records"] if r["team_id"] == tid])
                 for tid in team_ids}
    eligible = {tid: s for tid, s in summaries.items()
                if s["mapped"] >= t.channel_min_attempts and s["mapped"] / s["attempts"] >= t.channel_min_coverage}

    def distribution(tid):
        s = summaries[tid]
        return [{"entity_id": tid, "zone": zone, "count": group["attempts"],
                 "completed": group["completed"], "share": group["attempts"]/s["mapped"],
                 "denominator": s["mapped"]} for zone, group in s["channels"].items()]
    def rows(tid, zone):
        s = summaries[tid]
        group = s["channels"][zone]
        result = [e("channel_attempts", group["attempts"], "count", "pass_map", tid, zone=zone,
                    event_ids=references(group["records"])),
                  e("mapped_attempts", s["mapped"], "count", "pass_map", tid),
                  e("total_attempts", s["attempts"], "count", "pass_map", tid),
                  e("channel_share", group["attempts"] / s["mapped"], "share", "pass_map", tid,
                    zone=zone, formula="channel attempts / mapped team attempts")]
        if group["completed"] is not None:
            result.append(e("channel_completed", group["completed"], "count", "pass_map", tid, zone=zone))
        return result

    for tid, s in eligible.items():
        zone = max(s["channels"], key=lambda k: (s["channels"][k]["attempts"], k))
        if s["channels"][zone]["attempts"] / s["mapped"] >= t.channel_share:
            emit("pass_channel_concentration", "passing", "Passing attempts concentrate in a channel",
                 "Recorded attempts are concentrated in the indicated directed lateral channel.",
                 rows(tid, zone), team_id=tid, sample=s["mapped"], sample_unit="mapped passes",
                 context=zone, distribution=distribution(tid), coverage_complete=s["mapped"] == s["attempts"],
                 **advanced_options({"mapped": s["mapped"], "attempts": s["attempts"]}))
    if len(eligible) == 2:
        a, b = sorted(eligible)
        sa, sb = eligible[a], eligible[b]
        zone = max(sa["channels"], key=lambda k: (abs(sa["channels"][k]["attempts"]/sa["mapped"] -
                                                      sb["channels"][k]["attempts"]/sb["mapped"]), k))
        gap = abs(sa["channels"][zone]["attempts"]/sa["mapped"] - sb["channels"][zone]["attempts"]/sb["mapped"])
        if gap >= t.channel_gap:
            emit("pass_channel_gap", "passing", "Channel distributions differ",
                 "The teams' shares of mapped attempts in the indicated channel differ.",
                 rows(a, zone) + rows(b, zone), sample=sa["mapped"]+sb["mapped"], sample_unit="mapped passes",
                 context=zone, distribution=distribution(a)+distribution(b),
                 coverage_complete=sa["mapped"] == sa["attempts"] and sb["mapped"] == sb["attempts"],
                 **advanced_options({"first_team_mapped": sa["mapped"], "second_team_mapped": sb["mapped"]}))
