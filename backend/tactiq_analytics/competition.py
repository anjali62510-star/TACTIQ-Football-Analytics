"""Competition summaries from existing match-level analytics."""
from collections import defaultdict
from math import fsum
from backend.tactiq_ingest.coverage import events_usable, source_status, coverage_summary
from backend.tactiq_analytics import cross_match, player_scouting
from backend.tactiq_analytics.team import calculate_team_metrics
from backend.tactiq_analytics.player import calculate_player_metrics
from backend.tactiq_analytics.shot_map import build_shot_map
from backend.tactiq_analytics.passing import build_pass_map, summarize as pass_summary
DEFENSE = ("tackles", "interceptions", "recoveries", "clearances", "blocks", "fouls_committed", "yellow_cards", "red_cards")

VERSION = "competition-1"


def strict_sum(values):
    values = list(values)
    return None if not values or any(v is None for v in values) else fsum(values)


def match_facts(doc, source):
    complete = events_usable(source)
    mid = doc["match"]["match_id"]
    teams = calculate_team_metrics(doc, events_complete=complete)
    players = calculate_player_metrics(doc, events_complete=complete)
    shots = build_shot_map(doc, events_complete=complete)
    passes = build_pass_map(doc, events_complete=complete)
    team_rows = []
    for t in teams["teams"]:
        tid = t["team_id"]
        sr = [r for r in shots["records"] if r["team_id"] == tid]
        pr = [r for r in passes["records"] if r["team_id"] == tid]
        ps = pass_summary(pr, passes["coverage_complete"])
        defense = [r["metrics"] for r in players["players"] + players["unattributed"] if r["team_id"] == tid]
        metrics = dict(t)
        metrics.update({k:strict_sum(r.get(k) for r in defense) for k in DEFENSE})
        metrics.update(shot_goals=sum(r["category"] == "goal" for r in sr) if shots["coverage_complete"] else None,
            **{k:ps[k] for k in ("key_passes","progressive_passes","progressive_evaluable","progressive_unknown",
                                 "through_balls","crosses")})
        side = "home" if doc["match"]["home_team_id"] == tid else "away"
        team_rows.append({"match_id":mid,"team_id":tid,"name":t["team_name"],"side":side,
                          "outcome":t["outcome"],"metrics":metrics})
    by_player = defaultdict(list)
    for p in passes["records"]:
        by_player[(p["team_id"],p["player_id"])].append(p)
    player_rows = []
    for p in players["players"]:
        ps = pass_summary(by_player[(p["team_id"],p["player_id"])], passes["coverage_complete"])
        m = dict(p["metrics"])
        m["progressive_passes"] = ps["progressive_passes"]
        m["goal_contribution"] = m["goals"] + m["assists"] if m["goals"] is not None and m["assists"] is not None else None
        player_rows.append(dict(p, match_id=mid, metrics=m))
    halves = {}
    for period in (1, 2):
        sr = [r for r in shots["records"] if r["period"] == period]
        pr = [r for r in passes["records"] if r["period"] == period]
        halves[str(period)] = {"shots":len(sr) if shots["coverage_complete"] else None,
            "shot_goals":sum(r["category"] == "goal" for r in sr) if shots["coverage_complete"] else None,
            **pass_summary(pr, passes["coverage_complete"])}
    match = doc["match"]
    metrics = {k:strict_sum(t["metrics"].get(k) for t in team_rows) for k in
        ("goals_scored","shots","shots_on_target","xg","non_penalty_xg","passes_attempted",
         "completed_passes","incomplete_passes","unclassified_passes","progressive_passes")}
    outcome = next(t["outcome"] for t in team_rows if t["side"] == "home")
    return {"match_id":mid,"season_id":match["season_id"],"date":match["date"],"home_team_id":match["home_team_id"],
        "away_team_id":match["away_team_id"],"home_name":next(t["name"] for t in team_rows if t["side"]=="home"),
        "away_name":next(t["name"] for t in team_rows if t["side"]=="away"),"home_outcome":outcome,
        "metrics":metrics,"halves":halves,"teams":team_rows,"players":player_rows,
        "source_coverage":source_status(source), "observed_events":len(doc["events"]) if complete else None,
        "source_revision":source.get("source_revision") if source else None,
        "snapshot_fingerprint":source.get("snapshot_fingerprint") if source else None,
        "warnings":list(dict.fromkeys(teams["warnings"] + players["warnings"] + shots["warnings"] + passes["warnings"]))}


def overview(facts):
    n = len(facts)
    teams = [t for f in facts for t in f["teams"]]
    totals = {k:strict_sum(f["metrics"].get(k) for f in facts) for k in
        ("goals_scored","shots","shots_on_target","xg","non_penalty_xg","passes_attempted",
         "completed_passes","incomplete_passes","unclassified_passes","progressive_passes")}
    metrics = {k:{"total":v,"per_match":v/n if v is not None and n else None,
                  "eligible_matches":sum(f["metrics"].get(k) is not None for f in facts),"matches":n}
               for k,v in totals.items()}
    c, i = totals["completed_passes"], totals["incomplete_passes"]
    venues = {}
    for side in ("home","away"):
        rows = [t for t in teams if t["side"] == side]
        agg = cross_match.aggregate(rows)
        venues[side] = {"matches":len(rows), "metrics":agg["metrics"], "derived":agg["derived"]}
    return {"version":VERSION,"matches":n,"coverage":coverage_summary(facts),"teams":len({t["team_id"] for t in teams}),
        "listed_players":len({p["player_id"] for f in facts for p in f["players"]}),
        "metrics":metrics,"pass_completion_pct":100*c/(c+i) if c is not None and i is not None and c+i else None,
        "venues":venues,"outcomes":{k:sum(f["home_outcome"] == k for f in facts) for k in ("win","draw","loss")}
            | {"unknown":sum(f["home_outcome"] is None for f in facts)}}


def leaderboards(facts, kind):
    groups = defaultdict(list)
    for f in facts:
        for row in f["teams" if kind == "team" else "players"]:
            groups[row["team_id"] if kind == "team" else row["player_id"]].append(
                dict(row, source_coverage=f["source_coverage"], observed_events=f["observed_events"]))
    result = []
    for id_, rows in groups.items():
        if kind == "team":
            a = cross_match.aggregate(rows)
            metrics = {k:v["total"] for k,v in a["metrics"].items()}
            metrics["goals_conceded"] = strict_sum(r["metrics"].get("goals_conceded") for r in rows)
            metrics["pass_completion_pct"] = a["derived"]["pass_completion_pct"]
            result.append({"id":id_,"name":rows[0]["name"],"appearances":len(rows),
                           "listed_matches":len(rows),"metrics":metrics,
                           "coverage":{k:v["eligible_matches"] for k,v in a["metrics"].items()},
                           "source_coverage":coverage_summary(rows)})
        else:
            a = player_scouting.summarize(rows)
            metrics = {k:v["total"] for k,v in a["metrics"].items()}
            metrics.update(a["derived"])
            result.append({"id":id_,"name":rows[0]["player_name"],"appearances":a["participation"]["appearances"],
                "listed_matches":len(rows),"metrics":metrics,
                "coverage":{k:v["eligible_matches"] for k,v in a["metrics"].items()},
                "source_coverage":coverage_summary(rows)})
    return result


def trends(facts):
    matches = [{k:f[k] for k in ("match_id","date","home_team_id","away_team_id","home_name","away_name",
                                  "home_outcome","metrics","halves","source_revision","snapshot_fingerprint",
                                  "source_coverage","observed_events")}
               for f in facts]
    n = len(facts)
    def evidence(metric, values):
        return [{"match_id":f["match_id"],"value":v} for f,v in zip(facts,values)]
    result = []
    for key in ("goals_scored","shots","xg","progressive_passes"):
        values = [f["metrics"].get(key) for f in facts]
        total = strict_sum(values)
        result.append({"metric":key,"value":total/n if total is not None and n else None,
            "eligible_matches":sum(v is not None for v in values),"selected_matches":n,
            "formula":"Sum of match values / selected matches", "evidence":evidence(key,values)})
    for key in ("shots","shot_goals"):
        for period in ("1","2"):
            values = [f["halves"][period].get(key) for f in facts]
            total = strict_sum(values)
            result.append({"metric":key+"_period_"+period,"value":total/n if total is not None and n else None,
                "eligible_matches":sum(v is not None for v in values),"selected_matches":n,
                "formula":"Sum of period values / selected matches", "evidence":evidence(key,values)})
    completions = [f["metrics"]["completed_passes"] for f in facts]
    incomplete = [f["metrics"]["incomplete_passes"] for f in facts]
    c, i = strict_sum(completions), strict_sum(incomplete)
    rates = [100*a/(a+b) if a is not None and b is not None and a+b else None
             for a,b in zip(completions,incomplete)]
    result.append({"metric":"pass_completion_pct","value":100*c/(c+i) if c is not None and i is not None and c+i else None,
        "eligible_matches":sum(v is not None for v in rates),"selected_matches":n,
        "formula":"100 × pooled completed / (completed + incomplete)","evidence":evidence("pass_completion_pct",rates)})
    for period in ("1","2"):
        values = [f["halves"][period]["progressive_passes"] for f in facts]
        total = strict_sum(values)
        result.append({"metric":"progressive_passes_period_"+period,"value":total/n if total is not None and n else None,
            "eligible_matches":sum(v is not None for v in values),"selected_matches":n,
            "formula":"Sum of classified period passes / selected matches; incomplete classifications are unavailable",
            "evidence":evidence("progressive_passes",values)})
    return {"matches":matches,"measures":result,"coverage":coverage_summary(facts)}
