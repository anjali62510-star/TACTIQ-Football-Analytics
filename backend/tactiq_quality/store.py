"""Small separate SQLite store for validation reports; source databases are never written."""
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
from uuid import uuid4

DEFAULT_PATH = Path(__file__).resolve().parents[2] / "data" / "quality-runs.sqlite3"


def store_path(db, configured=None):
    path = Path(configured or os.environ.get("TACTIQ_QUALITY_DATABASE") or DEFAULT_PATH).resolve()
    source = db.get_bind().url
    if source.get_backend_name() == "sqlite" and source.database not in (None, "", ":memory:"):
        if path == Path(source.database).resolve():
            raise ValueError("Quality report storage must differ from source storage.")
    return path


def read_runs(path):
    if not path.is_file():
        return []
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as conn:
        return [json.loads(r[0]) for r in conn.execute(
            "SELECT report FROM quality_runs ORDER BY created_at DESC, run_id DESC")]



def latest_run(path):
    """Read only the newest report without loading the full history."""
    if not path.is_file():
        return None
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as conn:
        row = conn.execute(
            "SELECT report FROM quality_runs ORDER BY created_at DESC, run_id DESC LIMIT 1"
        ).fetchone()
    return json.loads(row[0]) if row else None


def save_run(path, report):
    path.parent.mkdir(parents=True, exist_ok=True)
    report = {**report, "run_id": str(uuid4())}
    with closing(sqlite3.connect(path)) as conn, conn:
        conn.execute("CREATE TABLE IF NOT EXISTS quality_runs (run_id TEXT PRIMARY KEY, created_at TEXT NOT NULL, report TEXT NOT NULL)")
        conn.execute("INSERT INTO quality_runs VALUES (?, ?, ?)",
                     (report["run_id"], report["generated_at"], json.dumps(report, allow_nan=False)))
    return report


def compare_runs(current, previous):
    if not previous or current["rules_version"] != previous["rules_version"] or current["match_ids"] != previous["match_ids"]:
        return None
    old = {i["id"]: i["count"] for i in previous["issues"]}
    new = {i["id"]: i["count"] for i in current["issues"]}
    return {"previous_run_id": previous["run_id"], "new": len(new.keys() - old.keys()),
            "resolved": len(old.keys() - new.keys()),
            "changed": sum(new[k] != old[k] for k in new.keys() & old.keys())}
