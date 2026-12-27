"""Generate descriptive observations from existing analytics outputs."""
import hashlib
import json
from collections import defaultdict

from .rules import Thresholds, VERSION
from .advanced_thresholds import AdvancedThresholds, RULESET_VERSION
from .periods import add_period_insights
from .channels import add_channel_insights
from .progression import add_progression_insights


def generate(snapshot, *, events_complete, thresholds=None, advanced_thresholds=None):
    from backend.tactiq_analytics.team import calculate_team_metrics
    from backend.tactiq_analytics.player import calculate_player_metrics
    from backend.tactiq_analytics.shot_map import build_shot_map
    from backend.tactiq_analytics.passing import build_pass_map, summarize as pass_summary
    from backend.tactiq_analytics.passing_network import network_from_map
    from backend.tactiq_analytics.shots import summarize as shot_summary

    t = thresholds or Thresholds()
    advanced = advanced_thresholds or AdvancedThresholds()
    mid = snapshot["match"]["match_id"]
    team_data = calculate_team_metrics(snapshot, events_complete=events_complete)
    player_data = calculate_player_metrics(snapshot, events_complete=events_complete)
    shot_map = build_shot_map(snapshot, events_complete=events_complete)
    pass_map = build_pass_map(snapshot, events_complete=events_complete)
    network = network_from_map(snapshot, pass_map)
    teams = {r["team_id"]: r for r in team_data["teams"]}
    players = player_data["players"]
    names = {p["player_id"]: p.get("player_name") for p in players}
    team_names = {r["team_id"]: r.get("team_name") for r in team_data["teams"]}
    warnings = list(dict.fromkeys(team_data["warnings"] + player_data["warnings"] +
                                  shot_map["warnings"] + pass_map["warnings"]))
    insights = []

    def evidence(metric, value, unit, dataset, entity_id=None, period=None, event_ids=(), formula=None):
        return {"metric": metric, "value": value, "unit": unit, "dataset": dataset,
                "entity_id": entity_id, "period": period, "event_ids": list(event_ids), "formula": formula}

    def emit(rule, category, title, explanation, evidence_rows, *, team_id=None, player_id=None,
             strong=False, sample=0, sample_unit="events", context=None, version=VERSION,
             methodology=None, coverage=None, coverage_complete=True, distribution=None):
        if any(e["value"] is None for e in evidence_rows):
            return
        identity = json.dumps([version, mid, rule, team_id, player_id, context], separators=(",", ":"))
        iid = hashlib.sha256(identity.encode()).hexdigest()[:24]
        insights.append({"insight_id": iid, "match_id": mid, "team_id": team_id, "player_id": player_id,
            "category": category, "title": title, "explanation": explanation, "evidence": evidence_rows,
            "significance": "strong" if strong else "notable", "rule_id": rule, "rule_version": version,
            "sample_size": sample, "sample_unit": sample_unit, "coverage_complete": coverage_complete,
            "limitations": ["Descriptive event statistics do not establish tactical intent or causation."] +
                (["Single-match goals minus xG cannot establish finishing ability."] if rule in ("goals_xg_gap", "player_scoring") else []),
            "methodology": methodology or "docs/methodology/tactical-insights.md", "coverage": coverage,
            "distribution": distribution})

    def te(tid, metric, value, unit="count", dataset="team", **kw):
        return evidence(metric, value, unit, dataset, tid, **kw)

    def pe(pid, metric, value, unit="count"):
        return evidence(metric, value, unit, "player", pid)

    shot_records = shot_map["records"]
    for tid, team in teams.items():
        shots = [r for r in shot_records if r["team_id"] == tid]
        sm = shot_summary(shots, complete=shot_map["coverage_complete"])
        n, xg = sm["shots"], sm["xg"]
        if n and xg is not None and n >= t.min_shots:
            average = xg / n
            if average <= t.low_xg_per_shot:
                emit("shot_volume_low_xg", "attacking", "High volume, low average xG",
                     "The team recorded many attempts with a low average source xG per shot.",
                     [te(tid, "shots", n, dataset="shots"), te(tid, "xg", xg, "xG", "shots"),
                      te(tid, "average_xg_per_shot", average, "xG/shot", "shots", formula="xg / shots")],
                     team_id=tid, sample=n, sample_unit="shots")
        if n is not None and n >= t.min_goal_shots and sm["goals_minus_xg"] is not None:
            gap = sm["goals_minus_xg"]
            if abs(gap) >= t.goal_xg_gap:
                emit("goals_xg_gap", "attacking", "Shot goals differ from xG",
                     "Ordinary shot goals differ from the supplied expected goals total in this match.",
                     [te(tid, "goals", sm["goals"], dataset="shots"), te(tid, "xg", xg, "xG", "shots"),
                      te(tid, "goals_minus_xg", gap, "goals", "shots")], team_id=tid,
                     strong=abs(gap) >= 2*t.goal_xg_gap, sample=n, sample_unit="shots")
        if shot_map["coverage_complete"] and n and n >= t.min_period_shots:
            periods = defaultdict(list)
            for r in shots:
                periods[r["period"]].append(r)
            for period, group in sorted(periods.items()):
                share = len(group) / n
                if share >= t.period_share:
                    emit("shot_period_share", "attacking", "Shots concentrated in one period",
                         "A large share of this team's attempts occurred in the indicated period.",
                         [te(tid, "period_shots", len(group), dataset="shot_map", period=period,
                             event_ids=[r["event_id"] for r in group]),
                          te(tid, "match_shots", n, dataset="shots"),
                          te(tid, "period_share", share, "share", "shot_map", period=period,
                             formula="period shots / team shots")], team_id=tid, sample=n,
                         sample_unit="shots", context=period)
        passes = [r for r in pass_map["records"] if r["team_id"] == tid]
        pm = pass_summary(passes, pass_map["coverage_complete"])
        if (pm["progressive_passes"] is not None and pm["progressive_passes"] >= t.progressive_passes):
            emit("progressive_volume", "passing", "Progressive passing volume",
                 "The team recorded a notable number of completed progressive passes under the existing coordinate rule.",
                 [te(tid, "progressive_passes", pm["progressive_passes"], dataset="passing"),
                  te(tid, "progressive_evaluable", pm["progressive_evaluable"], dataset="passing")],
                 team_id=tid, sample=pm["progressive_evaluable"], sample_unit="passes")
        net = next(r for r in network["teams"] if r["team_id"] == tid)
        denom = net["network_passes"]
        nodes = [r for r in network["nodes"] if r["team_id"] == tid and r["network_involvement"] is not None]
        if denom is not None and denom >= t.min_network_passes and nodes:
            top = max(nodes, key=lambda r: (r["network_involvement"], -r["player_id"]))
            share = top["network_involvement"] / (2 * denom)
            if share >= t.network_share:
                pid = top["player_id"]
                emit("network_concentration", "passing", "Passing links concentrated around a player",
                     "This player accounts for a large share of the team's directed network endpoints.",
                     [evidence("network_involvement", top["network_involvement"], "endpoints", "network", pid),
                      te(tid, "network_passes", denom, dataset="network"),
                      evidence("network_share", share, "share", "network", pid,
                               formula="network involvement / (2 * team network passes)")],
                     team_id=tid, player_id=pid, sample=denom, sample_unit="network passes")

    ids = list(teams)
    if len(ids) == 2:
        a, b = ids
        sa = [r for r in shot_records if r["team_id"] == a]
        sb = [r for r in shot_records if r["team_id"] == b]
        ma = shot_summary(sa, complete=shot_map["coverage_complete"])
        mb = shot_summary(sb, complete=shot_map["coverage_complete"])
        if ma["xg"] is not None and mb["xg"] is not None:
            for high, low, hm, lm in ((a,b,ma,mb),(b,a,mb,ma)):
                if (hm["shots"] >= t.min_shots and hm["shots"] < lm["shots"]
                        and hm["xg"] - lm["xg"] >= t.xg_gap):
                    emit("fewer_shots_more_xg", "attacking", "More xG from fewer shots",
                         "This team generated more source xG despite taking fewer eligible shots than its opponent.",
                         [te(high, "shots", hm["shots"], dataset="shots"), te(low, "shots", lm["shots"], dataset="shots"),
                          te(high, "xg", hm["xg"], "xG", "shots"), te(low, "xg", lm["xg"], "xG", "shots")],
                         team_id=high, sample=hm["shots"] + lm["shots"], sample_unit="shots")
        pa = pass_summary([r for r in pass_map["records"] if r["team_id"] == a], pass_map["coverage_complete"])
        pb = pass_summary([r for r in pass_map["records"] if r["team_id"] == b], pass_map["coverage_complete"])
        if all(p["completion_pct"] is not None and p["completed"] + p["incomplete"] >= t.min_classified_passes
               for p in (pa,pb)):
            gap = abs(pa["completion_pct"] - pb["completion_pct"])
            if gap >= t.completion_gap_pp:
                emit("completion_gap", "passing", "Passing completion differs",
                     "The teams' completion rates differ across classified passes.",
                     [te(a,"completion_pct",pa["completion_pct"],"%","passing"),
                      te(b,"completion_pct",pb["completion_pct"],"%","passing"),
                      te(a,"classified_passes",pa["completed"]+pa["incomplete"],dataset="passing",
                         formula="completed + incomplete"),
                      te(b,"classified_passes",pb["completed"]+pb["incomplete"],dataset="passing",
                         formula="completed + incomplete")], strong=gap >= 2*t.completion_gap_pp,
                     sample=pa["completed"]+pa["incomplete"]+pb["completed"]+pb["incomplete"], sample_unit="passes")
        nets = {r["team_id"]: r["network_passes"] for r in network["teams"]}
        if all(nets.get(tid) is not None and nets[tid] >= t.min_network_passes for tid in (a,b)):
            leaders = {tid: max((r for r in network["nodes"] if r["team_id"] == tid),
                        key=lambda r: (r["network_involvement"], -r["player_id"]), default=None) for tid in (a,b)}
            if all(leaders.values()):
                shares = {tid: leaders[tid]["network_involvement"] / (2*nets[tid]) for tid in (a,b)}
                if abs(shares[a]-shares[b]) >= t.network_gap:
                    ev = []
                    for tid in (a,b):
                        ev += [evidence("network_involvement", leaders[tid]["network_involvement"], "endpoints",
                                        "network", leaders[tid]["player_id"]),
                               te(tid,"network_passes",nets[tid],dataset="network"),
                               te(tid,"leading_player_share",shares[tid],"share","network",
                                  formula="leading player involvement / (2 * team network passes)")]
                    emit("network_share_gap", "passing", "Network concentration differs",
                         "The leading player's share of network endpoints differs between teams.", ev,
                         sample=nets[a]+nets[b], sample_unit="network passes")
        defensive = {}
        for tid in (a,b):
            buckets = [p["metrics"] for p in players + player_data["unattributed"] if p["team_id"] == tid]
            vals = [p["tackles"] for p in buckets]
            defensive[tid] = None if not events_complete or any(v is None for v in vals) else sum(vals)
        if all(v is not None for v in defensive.values()) and abs(defensive[a]-defensive[b]) >= t.defensive_gap:
            emit("tackle_gap", "defensive", "Tackle counts differ",
                 "The teams recorded different numbers of tackle events. Counts depend on opportunities to defend.",
                 [te(tid,"tackles",defensive[tid],dataset="player_team_sum",
                     formula="player and unattributed tackle counts") for tid in (a,b)],
                 strong=abs(defensive[a]-defensive[b]) >= 2*t.defensive_gap,
                 sample=sum(defensive.values()), sample_unit="tackles")

    if shot_map["coverage_complete"]:
        periods = defaultdict(int)
        for r in shot_records:
            periods[r["period"]] += 1
        if 1 in periods and 2 in periods and min(periods[1],periods[2]) >= t.min_period_shots:
            if abs(periods[1]-periods[2]) >= t.period_change:
                emit("half_shot_change", "match_control", "Shot volume changes between halves",
                     "The number of eligible shots differs between the first and second periods.",
                     [evidence("shots",periods[p],"count","shot_map",period=p,
                               event_ids=[r["event_id"] for r in shot_records if r["period"] == p]) for p in (1,2)],
                     sample=periods[1]+periods[2], sample_unit="shots")
    for tid in teams:
        buckets = [p["metrics"] for p in players + player_data["unattributed"] if p["team_id"] == tid]
        for metric, threshold in (("fouls_committed",t.fouls),("yellow_cards",t.cards),("red_cards",t.cards)):
            vals = [p[metric] for p in buckets]
            if events_complete and vals and all(v is not None for v in vals) and sum(vals) >= threshold:
                emit("high_" + metric, "defensive", "Elevated " + metric.replace("_"," "),
                     "The recorded team count meets the configured activity threshold.",
                     [te(tid,metric,sum(vals),dataset="player_team_sum",formula="player and unattributed counts")],
                     team_id=tid, sample=sum(vals), sample_unit="actions")
    for p in players:
        pid, tid, m = p["player_id"], p["team_id"], p["metrics"]
        if (m["shots"] is not None and m["shots"] >= t.player_shots and m["goals"] is not None
                and m["goals"] >= t.player_goals and m["xg"] is not None):
            emit("player_scoring", "player", "Multiple goals from recorded shots",
                 "The player scored multiple ordinary shot goals in the selected match.",
                 [pe(pid,"goals",m["goals"]),pe(pid,"shots",m["shots"]),pe(pid,"xg",m["xg"],"xG")],
                 team_id=tid, player_id=pid, strong=m["goals"] >= 2*t.player_goals,
                 sample=m["shots"], sample_unit="shots")
        if (m["passes_attempted"] is not None and m["passes_attempted"] >= t.player_passes
                and m["key_passes"] is not None and m["key_passes"] >= t.player_key_passes):
            emit("player_key_passes", "player", "Notable key-pass contribution",
                 "The player's recorded key passes meet the configured match threshold.",
                 [pe(pid,"key_passes",m["key_passes"]),pe(pid,"passes_attempted",m["passes_attempted"])],
                 team_id=tid, player_id=pid, sample=m["passes_attempted"], sample_unit="passes")
        for metric, threshold in (("tackles",t.player_tackles),("interceptions",t.player_interceptions)):
            if m[metric] is not None and m[metric] >= threshold:
                emit("player_" + metric, "player", "Notable " + metric,
                     "The player's recorded defensive action count meets the configured threshold.",
                     [pe(pid,metric,m[metric])], team_id=tid, player_id=pid, sample=m[metric], sample_unit="actions")
    for p in players:
        pid, tid, m = p["player_id"], p["team_id"], p["metrics"]
        team_keys = [r["metrics"]["key_passes"] for r in players + player_data["unattributed"] if r["team_id"] == tid]
        if (m["key_passes"] is None or not team_keys or any(v is None for v in team_keys)):
            continue
        total = sum(team_keys)
        if total >= t.team_key_passes and m["key_passes"] / total >= t.player_key_share:
            emit("player_key_share", "player", "Large share of team key passes",
                 "The player supplied a large share of the team's recorded key passes.",
                 [pe(pid,"key_passes",m["key_passes"]),
                  te(tid,"key_passes",total,dataset="player_team_sum",formula="player and unattributed key passes"),
                  evidence("key_pass_share",m["key_passes"]/total,"share","player",pid,
                           formula="player key passes / team key passes")],
                 team_id=tid, player_id=pid, sample=total, sample_unit="team key passes")
    add_period_insights(shot_map, advanced, emit)
    add_channel_insights(pass_map, sorted(teams), advanced, emit)
    add_progression_insights(pass_map, sorted(teams), advanced, emit)
    insights.sort(key=lambda r: (r["category"], r["rule_id"], r["team_id"] or 0, r["player_id"] or 0, r["insight_id"]))
    if len({r["insight_id"] for r in insights}) != len(insights):
        raise ValueError("Duplicate insight identity")
    return {"match_id": mid, "rule_version": RULESET_VERSION, "thresholds": {**vars(t), **vars(advanced)}, "insights": insights,
            "warnings": warnings}
