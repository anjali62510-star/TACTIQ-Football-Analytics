"""Read-only intelligence briefs assembled from existing match analytics."""
from backend.tactiq_ingest.coverage import events_usable
from backend.tactiq_analytics.team import calculate_team_metrics
from backend.tactiq_analytics.player import calculate_player_metrics
from backend.tactiq_analytics.shots import calculate_shot_analytics
from backend.tactiq_analytics.passing import build_pass_map, summarize as pass_summary
from backend.tactiq_analytics.passing_network import network_from_map
from backend.tactiq_insights import generate

from .analytics_service import load_snapshot
from .catalog import with_names

SECTION_IDS = ("summary", "statistics", "attacking", "passing", "defensive", "players",
               "findings", "ai", "methodology")
TITLES = dict(zip(SECTION_IDS, ("Executive summary", "Match statistics", "Attacking analysis",
    "Passing and progression", "Defensive analysis", "Player contributions", "Tactical findings",
    "AI explanations", "Methodology and limitations")))
DEFENSE = ("tackles", "interceptions", "recoveries", "clearances", "blocks", "fouls_committed")


def display(value, digits=0, suffix=""):
    if value is None:
        return "Unavailable"
    return f"{value:.{digits}f}{suffix}"


def table(headers, rows):
    return {"headers": headers, "rows": rows}


def assemble(session, match_id, sections=None):
    doc, source = load_snapshot(session, match_id)
    match = with_names(session, [doc["match"]])[0]
    complete = events_usable(source)
    team = calculate_team_metrics(doc, events_complete=complete)
    players = calculate_player_metrics(doc, events_complete=complete)
    shots = calculate_shot_analytics(doc, events_complete=complete)
    passes = build_pass_map(doc, events_complete=complete)
    network = network_from_map(doc, passes)
    result = generate(doc, events_complete=complete)
    names = {r["team_id"]: r.get("name") for r in doc["teams"]}
    player_names = {r["player_id"]: r.get("name") for r in doc["players"]}
    insights = [dict(i, team_name=names.get(i["team_id"]), player_name=player_names.get(i["player_id"]))
                for i in result["insights"]]
    # Prioritize existing significance, then preserve deterministic rule ordering.
    insights.sort(key=lambda i: (i["significance"] != "strong", i["category"], i["rule_id"],
                                 i["insight_id"]))
    chosen = []
    categories = set()
    for i in insights:
        if i["category"] not in categories:
            chosen.append(i)
            categories.add(i["category"])
    chosen += [i for i in insights if i not in chosen]
    findings = chosen[:8]
    home, away = match["home_team_id"], match["away_team_id"]
    order = (home, away)
    team_rows = {r["team_id"]: r for r in team["teams"]}
    pass_rows = {tid: pass_summary([r for r in passes["records"] if r["team_id"] == tid],
                                  passes["coverage_complete"]) for tid in order}
    network_rows = {r["team_id"]: r for r in network["teams"]}
    player_rows = players["players"] + players["unattributed"]
    def defense_total(tid, key):
        values = [r["metrics"].get(key) for r in player_rows if r["team_id"] == tid]
        return None if not complete or any(v is None for v in values) else sum(values)
    headers = ["Metric", names.get(home) or str(home), names.get(away) or str(away)]
    def team_table(fields, getter):
        return table(headers, [[label, *[display(getter(tid, key), digits, suffix) for tid in order]]
                               for key, label, digits, suffix in fields])
    stats_fields = [("goals_scored","Goals",0,""),("shots","Shots",0,""),
        ("shots_on_target","Shots on target",0,""),("xg","xG",2,""),("non_penalty_xg","Non-penalty xG",2,""),
        ("pass_completion_pct","Pass completion",1,"%")]
    stats = team_table(stats_fields, lambda tid, key: team_rows[tid].get(key))
    attacking = team_table([("shots","Shots",0,""),("shots_on_target","On target",0,""),
        ("shots_off_target","Off target",0,""),("blocked_shots","Blocked",0,""),("xg","xG",2,""),
        ("non_penalty_xg","Non-penalty xG",2,"")], lambda tid, key: team_rows[tid].get(key))
    passing = team_table([("attempts","Attempts",0,""),("completion_pct","Classified completion",1,"%"),
        ("progressive_passes","Progressive passes",0,""),("progressive_evaluable","Evaluable passes",0,""),
        ("progressive_unknown","Unknown progression",0,"")], lambda tid, key: pass_rows[tid].get(key))
    network_table = table(headers, [["Network passes", *[display(network_rows[tid]["network_passes"]) for tid in order]]])
    defense = team_table([(k, k.replace("_"," ").capitalize(),0,"") for k in DEFENSE], defense_total)
    contributions = [r for r in players["players"] if r["metrics"]["goals"] is not None
        and r["playing_seconds"] != 0 and any((r["metrics"].get(k) or 0) > 0 for k in
            ("goals","assists","key_passes","tackles","interceptions"))]
    contributions.sort(key=lambda r: tuple(-(r["metrics"].get(k) or 0) for k in
        ("goals","assists","key_passes","tackles","interceptions")) + (r["player_id"],))
    player_table = table(["Player","Team","Goals","Assists","Key passes","Tackles","Interceptions"],
        [[r["player_name"] or str(r["player_id"]), names.get(r["team_id"]) or str(r["team_id"]),
          *[display(r["metrics"].get(k)) for k in ("goals","assists","key_passes","tackles","interceptions")]]
         for r in contributions[:8]])
    score = (f'{names.get(home, home)} {match["home_score"]} - {match["away_score"]} {names.get(away, away)}'
             if match["home_score"] is not None and match["away_score"] is not None else "Source score unavailable.")
    def observation_line(insight):
        row = insight["evidence"][0]
        entity = row.get("entity_id")
        name = names.get(entity) or player_names.get(entity) or insight.get("team_name") or insight.get("player_name") or "Match"
        value = row["value"] * 100 if row["unit"] == "share" else row["value"]
        unit = "%" if row["unit"] == "share" else "" if row["unit"] == "count" else " " + row["unit"]
        metric = row["metric"].replace("_", " ")
        period = f"Period {row['period']} " if row.get("period") else ""
        number = f"{value:.2f}".rstrip("0").rstrip(".")
        return f'{name} - {insight["title"]}. {period}{metric}: {number}{unit}.'
    paragraphs = {
        "summary": [score, *([observation_line(findings[0])] if findings else [])],
        "statistics": ["Goals use the source score. Event metrics exclude shootouts."],
        "attacking": ["Shot outcomes follow the existing shot classification. xG is supplied by StatsBomb."],
        "passing": ["Completion uses classified passes. Progressive totals are unavailable when any classification is unknown.",
                    "Network passes require a recorded passer and recipient on the same team."],
        "defensive": ["Counts sum recorded player and unattributed team actions. These counts do not measure defensive intent."],
        "players": ["Selected by goals, assists, key passes, tackles and interceptions in that order. This is a contribution list, not a player rating."],
        "findings": ["Deterministic rule findings describe recorded events. Significance is a rule label."],
        "ai": ["Generate explanations individually on demand. Interpretations are hypotheses and may be unavailable."],
        "methodology": ["Source: StatsBomb Open Data. Event locations describe recorded actions and provide no continuous player tracking.",
            "xG and non-penalty xG use supplied shot values. Missing values remain unavailable. Passing completion excludes unclassified outcomes.",
            "Findings use single-match samples and cannot establish causation or player intent.",
            "Metric versions: " + ", ".join([team["metric_version"], players["metric_version"],
                shots["metric_version"], result["rule_version"]])],
    }
    if not findings:
        paragraphs["findings"].append("No qualifying findings for this match.")
        paragraphs["ai"].append("No evidence-backed explanation candidates are available.")
    if not contributions:
        paragraphs["players"].append("No qualifying player contributions are available.")
    warnings = list(dict.fromkeys(team["warnings"] + players["warnings"] + shots["warnings"]
                                  + passes["warnings"] + result["warnings"]))
    paragraphs["methodology"] += warnings + ["Rule input coverage does not verify upstream event completeness."]
    tables = {"statistics":[stats], "attacking":[attacking], "passing":[passing, network_table],
              "defensive":[defense], "players":[player_table] if contributions else []}
    selected = set(SECTION_IDS if sections is None else sections)
    return {"match": match, "source": source, "report_version": "intelligence-brief-1",
            "sections": [{"id": key, "title": TITLES[key], "paragraphs": paragraphs[key],
                "tables": tables.get(key, []), "insights": findings if key == "findings" else
                findings[:3] if key == "ai" else []} for key in SECTION_IDS if key in selected]}
