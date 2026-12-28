"""Preparation brief using the existing brief table and display conventions."""
from backend.tactiq_api.brief_service import display, table
from backend.tactiq_api.opposition_service import analyze


def assemble(session, team_id, **scope):
    report = analyze(session, team_id, **scope)
    scout, prep = report["scouting"], report["preparation"]
    rows = scout["matches"]
    def section(id, title, paragraphs=(), tables=(), findings=()):
        return dict(id=id, title=title, paragraphs=list(paragraphs), tables=list(tables), findings=list(findings))
    def metrics(keys):
        return table(["Metric", "Total", "Per match", "Eligible"], [
            [label, display(scout["metrics"][key]["total"], 2), display(scout["metrics"][key]["per_match"], 2),
             str(scout["metrics"][key]["eligible_matches"]) + " / " + str(scout["selected_matches"])]
            for key, label in keys])
    def finding(id, title, lines):
        return dict(id=id, title=title, lines=lines)
    def title(key):
        return key.replace("_", " ").capitalize()
    attacking = [("goals_scored","Goals"),("shots","Shots"),("shots_on_target","Shots on target"),
                 ("xg","xG"),("non_penalty_xg","Non-penalty xG")]
    passing = [(k,title(k)) for k in ("passes_attempted","completed_passes","key_passes",
                                      "progressive_passes","through_balls","crosses")]
    defensive = [(k,title(k)) for k in prep["defensive_distribution"]]
    match_table = table(["Match", "Venue", "Competition / season", "Source revision"], [
        [str(r["match_id"]), r["side"], str(r["competition_id"]) + " / " + str(r["season_id"]),
         r["source_revision"] or "Unavailable"] for r in rows])
    player_table = table(["Player", "Goals", "Assists", "Key passes", "Tackles", "Appearances"], [
        [p["name"] or str(p["player_id"]), *[display(p["metrics"][k]["total"]) for k in
          ("goals","assists","key_passes","tackles")], display(p["participation"]["appearances"])]
        for p in report["contributors"]])
    findings = [finding(f["rule_id"], f["title"], [
        str(f["matching_matches"]) + " / " + str(f["sample_size"]) + " eligible matches",
        f["methodology"], *["Match " + str(e["match_id"]) + " · " + e["metric"] + ": " +
        display(e["value"], 2) for e in f["evidence"]]]) for f in scout["findings"]]
    return {"title":(report["team_name"] or str(team_id)) + " · Match Preparation Brief",
        "score":str(scout["selected_matches"]) + " selected matches",
        "context":str(report["available_matches"]) + " available in scope",
        "provenance":"StatsBomb Open Data · " + prep["version"],
        "sections":[section("summary","Opponent overview", report["limitations"], [match_table]),
            section("attacking","Attacking analysis", ["Shot conversion: " +
                display(prep["shot_conversion_pct"], 1, "%")], [metrics(attacking)]),
            section("passing","Passing and progression", ["Completion: " +
                display(scout["derived"]["pass_completion_pct"], 1, "%")], [metrics(passing)]),
            section("defensive","Defensive activity", [], [metrics(defensive)]),
            section("players","Recorded contributors", ["Selection uses contribution thresholds."], [player_table]),
            section("findings","Cross-match observations", [] if findings else ["No qualifying findings."], [], findings),
            section("methodology","Methodology and limitations", scout["warnings"] + report["limitations"] +
                ["Metrics require complete selected coverage. Passing completion uses classified passes.",
                 "Event locations describe recorded actions. They do not establish formations or intent."])]}
