"""Read-only competition discovery and analytics orchestration."""
from collections import defaultdict
from sqlalchemy import select, exists
from backend.tactiq_db.models import Competition, Season, CompetitionSeason, Match, Event, IngestionRun
from backend.tactiq_analytics import competition
from .analytics_service import load_snapshots
from .catalog import with_names
from .read_service import ResourceNotFound


class CompetitionFilterError(ValueError):
    pass


def validate(session, competition_id, season_id=None):
    if session.get(Competition, competition_id) is None:
        raise ResourceNotFound("Competition not found.")
    if season_id is not None and session.get(CompetitionSeason, (competition_id, season_id)) is None:
        raise CompetitionFilterError("Season does not belong to this competition.")


def metadata_query():
    events = exists(select(Event.event_id).where(Event.match_id == Match.match_id)).correlate(Match)
    runs = exists(select(IngestionRun.run_id).where(IngestionRun.match_id == Match.match_id)).correlate(Match)
    return select(Match.__table__, events.label("has_events"), runs.label("has_provenance"))


def directory(session, limit, offset, q=None, season_id=None):
    if season_id is not None and session.get(Season, season_id) is None:
        raise CompetitionFilterError("Unknown season ID.")
    pairs = session.execute(select(Competition.competition_id, Competition.name, Competition.country,
        Season.season_id, Season.name.label("season_name")).join(CompetitionSeason,
        CompetitionSeason.competition_id == Competition.competition_id).join(Season,
        Season.season_id == CompetitionSeason.season_id)).mappings()
    counts = defaultdict(lambda: {"matches":0,"event_matches":0,"provenance_matches":0})
    for row in session.execute(metadata_query()).mappings():
        c = counts[(row["competition_id"],row["season_id"])]
        c["matches"] += 1
        c["event_matches"] += bool(row["has_events"])
        c["provenance_matches"] += bool(row["has_provenance"])
    grouped = {}
    for r in pairs:
        if season_id is not None and r["season_id"] != season_id:
            continue
        item = grouped.setdefault(r["competition_id"],dict(competition_id=r["competition_id"],
            name=r["name"],country=r["country"],seasons=[]))
        item["seasons"].append(dict(season_id=r["season_id"],name=r["season_name"],
            **counts[(r["competition_id"],r["season_id"])]))
    items = []
    for item in grouped.values():
        item["seasons"].sort(key=lambda s: (s["name"] or "",s["season_id"]),reverse=True)
        item["matches"] = sum(s["matches"] for s in item["seasons"])
        if q and q.strip().casefold() not in " ".join([item["name"] or "",item["country"] or "",
                *[s["name"] or "" for s in item["seasons"]]]).casefold():
            continue
        items.append(item)
    items.sort(key=lambda r: ((r["name"] or "").casefold(),r["competition_id"]))
    return dict(items=items[offset:offset+limit],total=len(items),limit=limit,offset=offset)


def match_directory(session, competition_id, season_id, limit, offset):
    validate(session, competition_id, season_id)
    stmt = metadata_query().where(Match.competition_id == competition_id)
    if season_id is not None:
        stmt = stmt.where(Match.season_id == season_id)
    from sqlalchemy import func
    total = session.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = [dict(r) for r in session.execute(stmt.order_by(Match.date.desc().nulls_last(), Match.match_id.desc())
                                              .limit(limit).offset(offset)).mappings()]
    return dict(items=with_names(session, rows),total=total,limit=limit,offset=offset)


def facts(session, competition_id, season_id=None):
    validate(session, competition_id, season_id)
    stmt = select(Match.match_id).where(Match.competition_id == competition_id)
    if season_id is not None:
        stmt = stmt.where(Match.season_id == season_id)
    ids = list(session.scalars(stmt.order_by(Match.date, Match.match_id)))
    result = []
    for start in range(0,len(ids),5):
        snapshots = load_snapshots(session, ids[start:start+5])
        result.extend(competition.match_facts(*snapshots[mid]) for mid in ids[start:start+5])
    return result


SORTS = {
    "team": ("goals_scored","goals_conceded","shots","xg","non_penalty_xg","pass_completion_pct",
             "tackles","interceptions","recoveries","clearances","blocks"),
    "player": ("goals","assists","shots","xg","key_passes","completed_passes","progressive_passes",
               "tackles","interceptions","recoveries","clearances","blocks"),
}


def leaderboard_page(rows, kind, *, sort=None, order="desc", q=None, min_appearances=0, limit=50, offset=0):
    sort = sort or ("goals_scored" if kind == "team" else "goals")
    if sort not in SORTS[kind] or order not in ("asc","desc"):
        raise CompetitionFilterError("Unsupported leaderboard sort.")
    if q:
        rows = [r for r in rows if q.strip().casefold() in (r["name"] or "").casefold()]
    if min_appearances:
        rows = [r for r in rows if r["appearances"] is not None and r["appearances"] >= min_appearances]
    rows = sorted(rows,key=lambda r: r["id"])
    def rankable(row):
        coverage = row.get("source_coverage", {})
        return (coverage.get("selected_matches", 0) > 0 and
                coverage.get("reconciled_matches") == coverage["selected_matches"] and
                row["metrics"].get(sort) is not None)
    known = [r for r in rows if rankable(r)]
    unknown = [r for r in rows if not rankable(r)]
    for row in rows:
        row["ranking_eligible"] = rankable(row)
    known.sort(key=lambda r:r["metrics"][sort],reverse=order=="desc")
    rows = known + unknown
    return dict(items=rows[offset:offset+limit],total=len(rows),limit=limit,offset=offset,sort=sort,order=order)


def overview(session, competition_id, season_id=None):
    records = facts(session, competition_id, season_id)
    comp = session.get(Competition, competition_id)
    seasons = sorted({f["season_id"] for f in records})
    warnings = ["Imported match sample only. Tournament and upstream event completeness are unknown.",
                "Leaderboards rank reconciled parsed sources only; other rows are unranked."]
    if len(seasons)>1:
        warnings.append("Multiple seasons are pooled. Select a season for a narrower sample.")
    if any(f["source_revision"] is None for f in records):
        warnings.append("Some matches lack source provenance.")
    warnings += list(dict.fromkeys(w for f in records for w in f["warnings"]))
    return dict(competition_id=competition_id,competition_name=comp.name,season_id=season_id,
        seasons=seasons,**competition.overview(records),warnings=warnings)


def trend_report(session, competition_id, season_id=None):
    return dict(competition_id=competition_id,season_id=season_id,version=competition.VERSION,
                **competition.trends(facts(session, competition_id, season_id)))


def leaderboards_for_scope(session, competition_id, season_id, kind):
    return competition.leaderboards(facts(session, competition_id, season_id), kind)
