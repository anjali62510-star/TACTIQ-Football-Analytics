"""Run only the approved WSL pilot in its isolated external directory."""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from backend.tactiq_db.isolation import assert_pilot_target, pilot_import_permit
from backend.tactiq_db.loader import canonical_rows, load_match, verify_match, verify_run, verify_shared
from backend.tactiq_db.models import Base
from backend.tactiq_db.session import make_engine, session_factory
from backend.tactiq_ingest.canonical import export_match
from backend.tactiq_ingest.manifest import external_storage, load_manifest, preflight, validate_document
from backend.tactiq_ingest.source import REVISION, read_source
from sqlalchemy import select

ROOT = Path(__file__).resolve().parents[1]
PILOT = Path(r"C:\Users\Anjali\Projects\TACTIQ-pilots\wsl-2023-24-4b73468")
MANIFEST = ROOT / "ingestion/manifests/wsl-2023-24-pilot.json"
APPROVED = (3912595, 3913079, 3913098, 3913103, 3913115, 3913122,
            3913131, 3913143, 3913147, 3913158, 3913171, 3913188)
ORIGINAL = (8658, 3869519, 3869685)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_only(path):
    return sqlite3.connect(path.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)


def baseline():
    """Hash both original DBs, cached files, and sorted original match rows."""
    db = ROOT / "data/tactiq.sqlite3"
    hashes = {str(p.relative_to(ROOT)): sha(p) for p in (db, ROOT / "tactiq-dev.db")}
    cache = {str(p.relative_to(ROOT)): sha(p) for folder in ("data/raw", "data/processed")
             for p in sorted((ROOT / folder).rglob("*")) if p.is_file()}
    rows, counts = {}, {}
    with read_only(db) as conn:
        tables = [r[0] for r in conn.execute(
            "select name from sqlite_master where type='table' and name not like 'sqlite_%' order by name")]
        for table in tables:
            counts[table] = conn.execute(f'select count(*) from "{table}"').fetchone()[0]
            cols = conn.execute(f'pragma table_info("{table}")').fetchall()
            if "match_id" not in [c[1] for c in cols]:
                continue
            order = ",".join('"' + c[1] + '"' for c in sorted(cols, key=lambda c: c[5]) if c[5])
            for mid in ORIGINAL:
                data = conn.execute(f'select * from "{table}" where match_id=? order by {order}', (mid,)).fetchall()
                rows[f"{mid}/{table}"] = hashlib.sha256(
                    json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()
    return {"databases": hashes, "cache": cache, "match_rows": rows, "counts": counts}


def write_report(path, data):
    with path.open("x", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False, allow_nan=False)
        f.write("\n")


def check_paths():
    target = PILOT.resolve()
    if target == ROOT or ROOT in target.parents or target != PILOT.absolute():
        raise ValueError("Pilot root must be the exact external path without redirects")
    os.environ["DATABASE_URL"] = "sqlite:///" + (target / "pilot.sqlite3").as_posix()
    db = assert_pilot_target(target / "pilot.sqlite3", ROOT)
    source = external_storage(target / "source")
    reports = (target / "reports").resolve()
    for p in (db, source, reports):
        if target not in p.parents or p != (target / p.relative_to(target)).absolute():
            raise ValueError("Pilot path escapes the approved root")
    if source == (ROOT / "data").resolve():
        raise ValueError("Source cache aliases production")
    if target.exists():
        for p in target.rglob("*"):
            if p.is_symlink() or (p.is_file() and p.stat().st_nlink > 1):
                raise ValueError(f"Linked pilot entry is not permitted: {p}")
    if db.exists():
        with read_only(db) as conn:
            version = conn.execute("select version_num from alembic_version").fetchall()
            if version != [("0001",)]:
                raise ValueError("Existing pilot schema is not the expected migration")
            mids = {r[0] for r in conn.execute("select match_id from matches")}
            if not mids <= set(APPROVED):
                raise ValueError("Existing pilot contains unapproved matches")
            revisions = {r[0] for r in conn.execute("select source_revision from ingestion_runs")}
            if not revisions <= {REVISION}:
                raise ValueError("Existing pilot contains another source revision")
    return db, source, reports


def reconcile(factory, source, manifest):
    """Compare source IDs and nullable fields, then compare all canonical rows to SQL."""
    results = []
    with factory() as session:
        for mid in manifest.match_ids:
            events, ep = read_source(source, f"events/{mid}.json")
            lineups, lp = read_source(source, f"lineups/{mid}.json")
            doc = json.loads((source / "processed" / str(mid) / "canonical-v2.json").read_text(encoding="utf-8"))
            validate_document(doc, manifest, mid)
            rows, revision, digest = canonical_rows(doc)
            verify_shared(session, rows)
            verify_match(session, rows, mid)
            runs = Base.metadata.tables["ingestion_runs"]
            run = session.execute(select(runs).where(runs.c.match_id == mid)).mappings().one()
            verify_run(run, doc, revision, digest)
            if ep["revision"] != revision or lp["revision"] != revision:
                raise ValueError(f"{mid}: source revision mismatch")
            source_events = {e["id"]: e for e in events}
            if len(source_events) != len(events) or set(source_events) != {e["event_id"] for e in rows["events"]}:
                raise ValueError(f"{mid}: event IDs differ")
            for e in rows["events"]:
                raw = source_events[e["event_id"]]
                if e.get("location") != raw.get("location"):
                    raise ValueError(f"{mid}: location changed")
            for kind, table in (("Pass", "passes"), ("Shot", "shots"), ("Substitution", "substitutions")):
                raw_ids = {e["id"] for e in events if e.get("type", {}).get("name") == kind}
                if raw_ids != {r["event_id"] for r in rows[table]}:
                    raise ValueError(f"{mid}: {table} IDs differ")
            raw_links = set()
            for e in events:
                raw_links.update((e["id"], target, "related") for target in e.get("related_events") or [])
                for field, key, kind in (("pass", "assisted_shot_id", "assisted_shot"),
                                         ("shot", "key_pass_id", "key_pass")):
                    target = (e.get(field) or {}).get(key)
                    if target is not None:
                        raw_links.add((e["id"], target, kind))
            if raw_links != {(r["event_id"], r["target_event_id"], r["kind"]) for r in rows["event_links"]}:
                raise ValueError(f"{mid}: event links differ")
            for shot in rows["shots"]:
                if shot.get("xg") != source_events[shot["event_id"]].get("shot", {}).get("statsbomb_xg"):
                    raise ValueError(f"{mid}: xG changed")
            expected = {
                "events": len(events),
                "passes": sum(e.get("type", {}).get("name") == "Pass" for e in events),
                "shots": sum(e.get("type", {}).get("name") == "Shot" for e in events),
                "substitutions": sum(e.get("type", {}).get("name") == "Substitution" for e in events),
                "lineups": sum(len(t["lineup"]) for t in lineups),
                "position_intervals": sum(len(p.get("positions") or []) for t in lineups for p in t["lineup"]),
                "event_links": sum(len(e.get("related_events") or []) +
                    int(e.get("pass", {}).get("assisted_shot_id") is not None) +
                    int(e.get("shot", {}).get("key_pass_id") is not None) for e in events),
            }
            actual = {k: len(rows[k]) for k in expected}
            if actual != expected:
                raise ValueError(f"{mid}: source/canonical count mismatch: {expected} != {actual}")
            results.append({"match_id": mid, "source_counts": expected, "database_counts": actual,
                            "missing_event_locations": sum(e.get("location") is None for e in events),
                            "source_revision": revision, "fingerprint": digest})
        if session.connection().exec_driver_sql("PRAGMA foreign_key_check").fetchall():
            raise ValueError("Foreign-key violations")
        if session.connection().exec_driver_sql("PRAGMA integrity_check").scalar() != "ok":
            raise ValueError("SQLite integrity check failed")
        for table in Base.metadata.sorted_tables:
            keys = ",".join('"' + c.name + '"' for c in table.primary_key.columns)
            duplicates = session.connection().exec_driver_sql(
                f'SELECT 1 FROM "{table.name}" GROUP BY {keys} HAVING COUNT(*) > 1 LIMIT 1').first()
            if duplicates:
                raise ValueError(f"Duplicate primary key in {table.name}")
    return results


def main():
    manifest = load_manifest(MANIFEST)
    if (manifest.competition_id, manifest.season_id, manifest.source_revision, manifest.match_ids) != (
            37, 281, REVISION, APPROVED):
        raise ValueError("Pilot manifest differs from approved selection")
    db, source, reports = check_paths()
    before = baseline()
    reports.mkdir(parents=True, exist_ok=True)
    run = reports / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
    run.mkdir()
    write_report(run / "baseline.json", before)
    report = {"database": str(db), "source_revision": REVISION, "match_ids": list(APPROVED)}
    engine = None
    try:
        report["preflight"] = preflight(source, manifest)
        exports, failures = [], []
        for mid in manifest.match_ids:
            try:
                exports.append(export_match(source, mid, manifest))
            except Exception as exc:
                failures.append({"match_id": mid, "error": str(exc)})
        report["exports"], report["export_failures"] = exports, failures
        if failures:
            raise RuntimeError("Source export failed; database import was not started")
        assert_pilot_target(db, ROOT)
        if not db.exists():
            subprocess.run([sys.executable, "-B", "-m", "alembic", "upgrade", "head"],
                           cwd=ROOT, env=os.environ.copy(), check=True)
        assert_pilot_target(db, ROOT)
        engine = make_engine(os.environ["DATABASE_URL"])
        factory = session_factory(engine)
        permit = pilot_import_permit(manifest)
        docs = []
        for mid in manifest.match_ids:
            doc = json.loads((source / "processed" / str(mid) / "canonical-v2.json").read_text(encoding="utf-8"))
            validate_document(doc, manifest, mid)
            docs.append(doc)
        report["first_import"] = []
        for doc in docs:
            try:
                report["first_import"].append(load_match(factory, doc, permit=permit))
            except Exception as exc:
                report["first_import"].append({"match_id": doc["match"]["match_id"], "status": "failed",
                                               "error": str(exc)})
                raise RuntimeError(f"Match {doc['match']['match_id']} failed; prior matches preserved") from exc
        report["reconciliation"] = reconcile(factory, source, manifest)
        repeat = [load_match(factory, doc, permit=permit) for doc in docs]
        if any(r["status"] != "existing" or any(c["inserted"] for c in r["counts"].values()) for r in repeat):
            raise ValueError("Repeat import inserted records")
        report["repeat_import"] = repeat
        report["repeat_reconciliation"] = reconcile(factory, source, manifest)
        report["status"] = "passed"
    except Exception as exc:
        report["status"] = "failed"
        report["error"] = str(exc)
        raise
    finally:
        if engine is not None:
            engine.dispose()
        after = baseline()
        report["production_preserved"] = before == after
        write_report(run / "result.json", report)
        if before != after:
            raise RuntimeError("Production preservation check failed; stop without restoring")
        print(json.dumps({"status": report.get("status"), "report": str(run),
                          "production_preserved": before == after}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
