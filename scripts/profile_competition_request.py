"""Bounded, request-only profiler for competition overview or trends.

The HTTP client and application lifespan are started before the timed/profiled
region and closed afterwards. The parent process enforces a hard timeout by
terminating the isolated worker. Results and logs are written outside the repo.
"""
import argparse
import cProfile
import hashlib
import json
import os
from pathlib import Path
import pstats
import subprocess
import sys
import time
import uuid

REPOSITORY = Path(__file__).resolve().parents[1]
EXPECTED_DATABASE = Path(
    r"C:\Users\Anjali\Projects\TACTIQ-pilots\wsl-2023-24-4b73468\databases\intermediate-36.sqlite3"
)
EXPECTED_DATABASE_SHA256 = "4746765da5000c95e00681ecd193065f6e87c7b1726d8338a21ed8fef8c1a8ef"
if str(REPOSITORY) not in sys.path:
    sys.path.insert(0, str(REPOSITORY))


def digest(path):
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def profile_rows(profile, sort_key, limit=30):
    stats = pstats.Stats(profile)
    stats.sort_stats(sort_key)
    rows = []
    for (filename, line, name), (primitive, calls, self_s, cumulative_s, _) in stats.stats.items():
        rows.append({"function": f"{Path(filename).name}:{line}:{name}", "calls": calls,
                     "primitive_calls": primitive, "self_seconds": round(self_s, 6),
                     "cumulative_seconds": round(cumulative_s, 6)})
    key = "cumulative_seconds" if sort_key == "cumulative" else "self_seconds"
    rows.sort(key=lambda row: row[key], reverse=True)
    return rows[:limit]


def worker(args):
    from fastapi.testclient import TestClient
    from sqlalchemy import create_engine, event
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.pool import NullPool
    from backend.tactiq_api.app import create_app
    from backend.tactiq_api import analytics_service, competition_service

    database = args.database.resolve(strict=True)
    before_hash = digest(database)
    if database != EXPECTED_DATABASE or before_hash != EXPECTED_DATABASE_SHA256:
        raise RuntimeError("refusing a database path or SHA-256 outside the approved 36-match target")
    uri = database.as_uri() + "?mode=ro"
    engine = create_engine("sqlite://", creator=lambda: __import__("sqlite3").connect(uri, uri=True),
                           poolclass=NullPool)
    sql = {"statements": 0, "execute_seconds": 0.0, "started": []}

    @event.listens_for(engine, "before_cursor_execute")
    def before_execute(_conn, _cursor, _statement, _parameters, _context, _many):
        sql["started"].append(time.perf_counter())

    @event.listens_for(engine, "after_cursor_execute")
    def after_execute(_conn, _cursor, _statement, _parameters, _context, _many):
        sql["execute_seconds"] += time.perf_counter() - sql["started"].pop()
        sql["statements"] += 1

    @event.listens_for(engine, "connect")
    def query_only(dbapi_connection, _record):
        dbapi_connection.execute("PRAGMA query_only=ON")
        if dbapi_connection.execute("PRAGMA query_only").fetchone()[0] != 1:
            raise RuntimeError("SQLite query_only could not be enabled")

    factory = sessionmaker(bind=engine, expire_on_commit=False)
    app = create_app(factory)
    load_stage = {"calls": 0, "seconds": 0.0}
    facts_stage = {"calls": 0, "seconds": 0.0}
    original_load = analytics_service._load_snapshots
    original_facts = competition_service.facts

    def timed_load(*call_args, **kwargs):
        started = time.perf_counter()
        print("stage: snapshot loading started", flush=True)
        try:
            return original_load(*call_args, **kwargs)
        finally:
            load_stage["calls"] += 1
            elapsed = time.perf_counter() - started
            load_stage["seconds"] += elapsed
            print(f"stage: snapshot loading finished batch={load_stage['calls']} elapsed={elapsed:.3f}s",
                  flush=True)

    def timed_facts(*call_args, **kwargs):
        started = time.perf_counter()
        print("stage: competition facts started", flush=True)
        try:
            return original_facts(*call_args, **kwargs)
        finally:
            facts_stage["calls"] += 1
            elapsed = time.perf_counter() - started
            facts_stage["seconds"] += elapsed
            print(f"stage: competition facts finished elapsed={elapsed:.3f}s", flush=True)

    analytics_service._load_snapshots = timed_load
    competition_service.facts = timed_facts
    path = f"/api/v1/competition-intelligence/{args.competition_id}"
    if args.endpoint == "trends":
        path += "/trends"
    path += f"?season_id={args.season_id}"
    print("worker: entering TestClient (excluded from measurement)", flush=True)
    try:
        with TestClient(app) as client:
            print(f"worker: request started {path}", flush=True)
            profile = cProfile.Profile()
            cpu_start = time.process_time()
            wall_start = time.perf_counter()
            profile.enable()
            response = client.get(path)
            profile.disable()
            wall = time.perf_counter() - wall_start
            cpu = time.process_time() - cpu_start
            body = response.content
            result = {"status": "complete", "endpoint": args.endpoint, "path": path,
                      "database": str(database), "database_sha256_before": before_hash,
                      "database_sha256_after": digest(database), "http_status": response.status_code,
                      "response_bytes": len(body), "response_sha256": hashlib.sha256(body).hexdigest(),
                      "wall_seconds": wall, "process_cpu_seconds": cpu,
                      "sql": {"statements": sql["statements"],
                              "cursor_execute_seconds": sql["execute_seconds"]},
                      "stages": {"competition_facts": facts_stage, "snapshot_loader": load_stage},
                      "profile_total_calls": pstats.Stats(profile).total_calls,
                      "top_cumulative": profile_rows(profile, "cumulative"),
                      "top_self": profile_rows(profile, "tottime")}
            if response.status_code != 200:
                result["response_excerpt"] = body[:1000].decode("utf-8", "replace")
            if args.result is None:
                raise RuntimeError("worker result path is required")
            args.result.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
            print(f"worker: request finished status={response.status_code} bytes={len(body)} "
                  f"wall={wall:.3f}s cpu={cpu:.3f}s", flush=True)
    finally:
        analytics_service._load_snapshots = original_load
        competition_service.facts = original_facts
        engine.dispose()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("endpoint", choices=("overview", "trends"))
    parser.add_argument("--competition-id", type=int, default=37)
    parser.add_argument("--season-id", type=int, default=281)
    parser.add_argument("--timeout", type=int, default=60)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--result", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.timeout < 1 or args.timeout > 300:
        parser.error("timeout must be between 1 and 300 seconds")
    if not args.database.is_file():
        parser.error("database must be an existing file")
    database = args.database.resolve()
    if database != EXPECTED_DATABASE:
        parser.error(f"database must be the approved 36-match file: {EXPECTED_DATABASE}")
    output_dir = args.output_dir.resolve()
    if output_dir == REPOSITORY or REPOSITORY in output_dir.parents:
        parser.error("diagnostic output must be outside the repository")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    if args.worker:
        worker(args)
        return

    token = uuid.uuid4().hex[:12]
    result_path = args.output_dir / f"competition-{args.endpoint}-{token}.json"
    log_path = args.output_dir / f"competition-{args.endpoint}-{token}.log"
    result_path.write_text(json.dumps({"status": "running", "endpoint": args.endpoint,
                                       "database": str(args.database.resolve())}) + "\n", encoding="utf-8")
    command = [sys.executable, str(Path(__file__).resolve()), str(args.database.resolve()), args.endpoint,
               "--competition-id", str(args.competition_id), "--season-id", str(args.season_id),
               "--timeout", str(args.timeout), "--output-dir", str(args.output_dir.resolve()),
               "--result", str(result_path.resolve()), "--worker"]
    print(f"result: {result_path}", flush=True)
    print(f"log: {log_path}", flush=True)
    print(f"parent: launching isolated request worker; hard timeout {args.timeout}s", flush=True)
    with log_path.open("w", encoding="utf-8") as log:
        process = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT)
        try:
            code = process.wait(timeout=args.timeout)
        except subprocess.TimeoutExpired:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
            result_path.write_text(json.dumps({"status": "timeout", "endpoint": args.endpoint,
                "timeout_seconds": args.timeout, "worker_exit_code": process.returncode,
                "database": str(args.database.resolve())}) + "\n", encoding="utf-8")
            print(f"parent: timed out; worker terminated with {process.returncode}", flush=True)
            raise SystemExit(124)
    print(f"parent: worker exit code {code}", flush=True)
    if code != 0:
        result_path.write_text(json.dumps({"status": "error", "endpoint": args.endpoint,
            "worker_exit_code": code, "log": str(log_path)}) + "\n", encoding="utf-8")
        raise SystemExit(code)
    print(result_path.read_text(encoding="utf-8").rstrip(), flush=True)


if __name__ == "__main__":
    main()
