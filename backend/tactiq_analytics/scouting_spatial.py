"""Event-location summaries using existing shot and pass classifications."""
from backend.tactiq_insights.channels import channel
from backend.tactiq_insights.progression import start_zone

LANES = ("left", "central", "right")
CHANNELS = tuple(a + " to " + b for a in LANES for b in LANES)
ZONES = ("defensive", "middle", "attacking")
SHOT_ZONES = tuple(a + " / " + b for a in ZONES for b in LANES)


def summarize(team_id, shots, passes):
    shot_rows = [r for r in shots["records"] if r["team_id"] == team_id]
    pass_rows = [r for r in passes["records"] if r["team_id"] == team_id]
    bins = {"shots": {k: [] for k in SHOT_ZONES}, "channels": {k: [] for k in CHANNELS},
            "progression": {k: [] for k in ZONES}}
    for row in shot_rows:
        loc = row["location"]
        if loc is not None:
            lateral = LANES[min(2, int(loc[1] * 3 / 80))]
            bins["shots"][start_zone(loc[0]) + " / " + lateral].append(row["event_id"])
    progressive = [r for r in pass_rows if r["progressive"] is True]
    unknown = sum(r["progressive"] is None for r in pass_rows)
    for row in pass_rows:
        key = channel(row)
        if key is not None:
            bins["channels"][key].append(row["event_id"])
    for row in progressive:
        bins["progression"][start_zone(row["start_location"][0])].append(row["event_id"])
    result = {}
    for key, total, complete in (("shots",len(shot_rows),shots["coverage_complete"]),
        ("channels",len(pass_rows),passes["coverage_complete"]),
        ("progression",len(progressive),passes["coverage_complete"] and unknown == 0)):
        groups = bins[key]
        mapped = sum(len(ids) for ids in groups.values())
        result[key] = {"total": total if (key != "progression" or complete) else None,
            "mapped": mapped if complete else None, "complete": complete,
            "bins": {k: {"count":len(ids), "event_ids":ids[:5]} for k, ids in groups.items()} if complete else {}}
    result["progression_identified"] = {"total":len(progressive) if passes["coverage_complete"] else None, 
        "mapped":len(progressive) if passes["coverage_complete"] else None, "complete":passes["coverage_complete"],
        "bins":{k:{"count":len(ids),"event_ids":ids[:5]} for k,ids in bins["progression"].items()}
        if passes["coverage_complete"] else {}}
    result["period_shots"] = ({str(p): sum(r["period"] == p for r in shot_rows) for p in (1,2,3,4)}
                               if shots["coverage_complete"] else None)
    return result


def combine(rows):
    result = {}
    for key in ("shots", "channels", "progression", "progression_identified"):
        available = [r["spatial"][key] for r in rows if r["spatial"][key]["complete"]]
        keys = sorted({k for r in available for k in r["bins"]})
        counts = {k:sum(r["bins"].get(k, {}).get("count", 0) for r in available) for k in keys}
        total = sum(r["total"] for r in available)
        mapped = sum(r["mapped"] for r in available)
        result[key] = {"counts":counts if len(available) == len(rows) and rows else {},
            "total":total if len(available) == len(rows) and rows else None,
            "mapped":mapped if len(available) == len(rows) and rows else None,
            "eligible_matches":len(available), "selected_matches":len(rows)}
    result["period_shots"] = ({str(p):sum(r["spatial"]["period_shots"][str(p)] for r in rows) for p in (1,2,3,4)}
        if rows and all(r["spatial"]["period_shots"] is not None for r in rows) else None)
    return result
