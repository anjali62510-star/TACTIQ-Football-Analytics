"""Read-only API/scalability benchmark for an existing SQLite dataset.

This measures the supplied DB only. It never creates or mutates a database and
does not project 132-match timings. Use a quiescent file and record the JSONL
output together with the manifest/report identities for the tested dataset.
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import sqlite3
import statistics
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import NullPool

from backend.tactiq_api.app import create_app
from backend.tactiq_api.analytics_service import load_snapshots
from backend.tactiq_db.models import Lineup, Match


def percentile(values: list[float], percent: int) -> float:
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1, (len(ordered) * percent + 99) // 100 - 1))
    return round(ordered[index], 2)


def memory_peak_bytes() -> int | None:
    if os.name == "nt":
        try:
            import ctypes
            from ctypes import wintypes

            class Counters(ctypes.Structure):
                _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
                            ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                            ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                            ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                            ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]

            counters = Counters()
            counters.cb = ctypes.sizeof(counters)
            kernel = ctypes.WinDLL("kernel32", use_last_error=True)
            get_process = kernel.GetCurrentProcess
            get_process.restype = wintypes.HANDLE
            psapi = ctypes.WinDLL("psapi", use_last_error=True)
            get_info = psapi.GetProcessMemoryInfo
            get_info.argtypes = (wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD)
            get_info.restype = wintypes.BOOL
            if get_info(get_process(), ctypes.byref(counters), counters.cb):
                return int(counters.PeakWorkingSetSize)
        except (AttributeError, OSError):
            return None
    try:
        import resource
        value = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return int(value * (1024 if platform.system() != "Darwin" else 1))
    except (ImportError, AttributeError, OSError):
        return None


def measure_request(client: TestClient, route: str, repeats: int) -> dict:
    started = time.perf_counter()
    first = client.get(route)
    first_ms = (time.perf_counter() - started) * 1000
    if first.status_code != 200:
        raise RuntimeError(f"Benchmark route returned HTTP {first.status_code}: {route}")
    samples = []
    for _ in range(repeats):
        started = time.perf_counter()
        response = client.get(route)
        samples.append((time.perf_counter() - started) * 1000)
        if response.status_code != 200:
            raise RuntimeError(f"Benchmark route returned HTTP {response.status_code}: {route}")
    return {"first_request_ms": round(first_ms, 2), "warm_ms": [round(x, 2) for x in samples],
            "p50_ms": percentile(samples, 50), "p95_ms": percentile(samples, 95),
            "response_bytes": len(first.content), "status": first.status_code}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path, help="existing SQLite database; opened read-only")
    parser.add_argument("--repeats", type=int, default=5)
    parser.add_argument("--concurrency", type=int, default=4)
    args = parser.parse_args()
    if not args.database.is_file() or not 1 <= args.repeats <= 20 or not 1 <= args.concurrency <= 16:
        parser.error("Use an existing database, 1–20 repeats, and concurrency between 1 and 16")

    uri = args.database.resolve().as_uri() + "?mode=ro"
    def connect():
        connection = sqlite3.connect(uri, uri=True, timeout=30, check_same_thread=False)
        connection.execute("PRAGMA query_only=ON")
        return connection

    engine = create_engine("sqlite://", creator=connect, poolclass=NullPool)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    with factory() as session:
        matches = list(session.scalars(select(Match).order_by(Match.date, Match.match_id)))
        if not matches:
            parser.error("The read-only database contains no matches")
        first = matches[0]
        team_id, opponent_id = first.home_team_id, first.away_team_id
        player_id = session.scalar(select(Lineup.player_id).where(Lineup.team_id == team_id)
                                   .order_by(Lineup.player_id))
        opponent_player_id = session.scalar(select(Lineup.player_id).where(Lineup.team_id == opponent_id)
                                            .order_by(Lineup.player_id))
        if player_id is None:
            parser.error("The first match team has no lineup player")
        if opponent_player_id is None:
            parser.error("The opponent team has no lineup player")
        match_ids = [row.match_id for row in matches]

    app = create_app(factory)
    route_map = {
        "match_metrics": f"/api/v1/matches/{first.match_id}/metrics",
        "competition_overview": f"/api/v1/competition-intelligence/{first.competition_id}?season_id={first.season_id}",
        "competition_trends": f"/api/v1/competition-intelligence/{first.competition_id}/trends?season_id={first.season_id}",
        "team_leaderboard": f"/api/v1/competition-intelligence/{first.competition_id}/leaderboards?season_id={first.season_id}&kind=team&limit=50",
        "player_leaderboard": f"/api/v1/competition-intelligence/{first.competition_id}/leaderboards?season_id={first.season_id}&kind=player&limit=50",
        "team_scouting": f"/api/v1/teams/{team_id}/scouting?competition_id={first.competition_id}&season_id={first.season_id}",
        "player_scouting": f"/api/v1/player-scouting/{player_id}?team_id={team_id}&competition_id={first.competition_id}&season_id={first.season_id}",
        "opposition": f"/api/v1/opposition/{team_id}?competition_id={first.competition_id}&season_id={first.season_id}",
        "team_comparison": (f"/api/v1/comparisons?mode=team&left_id={team_id}&right_id={opponent_id}"
                            f"&competition_id={first.competition_id}&season_id={first.season_id}"),
        "player_comparison": (f"/api/v1/comparisons?mode=player&left_id={player_id}&right_id="
                              f"{opponent_player_id}"
                              f"&competition_id={first.competition_id}&season_id={first.season_id}"),
    }
    output = {"environment": {"platform": platform.platform(), "python": platform.python_version(),
              "sqlite": sqlite3.sqlite_version, "database": str(args.database.resolve()),
              "database_bytes": args.database.stat().st_size, "matches": len(matches),
              "cache_conditions": "first request uses new request/connection; OS cache is uncontrolled; subsequent repeats are warm-ish"},
              "repeats": args.repeats, "routes": {}, "concurrent_reads": {}}
    def reconstruct_snapshots():
        with factory() as session:
            return len(load_snapshots(session, match_ids))

    snapshot_times = []
    for _ in range(args.repeats + 1):
        started = time.perf_counter()
        reconstructed = reconstruct_snapshots()
        snapshot_times.append((time.perf_counter() - started) * 1000)
    if reconstructed != len(matches):
        raise RuntimeError("Snapshot reconstruction did not return every database match")
    output["snapshot_reconstruction"] = {"match_count": reconstructed,
        "first_request_ms": round(snapshot_times[0], 2),
        "warm_ms": [round(x, 2) for x in snapshot_times[1:]],
        "p50_ms": percentile(snapshot_times[1:], 50), "p95_ms": percentile(snapshot_times[1:], 95),
        "cache_conditions": "new SQLAlchemy session each repeat; OS filesystem cache uncontrolled"}
    with TestClient(app, raise_server_exceptions=False) as client:
        for name, route in route_map.items():
            output["routes"][name] = measure_request(client, route, args.repeats)
        list_route = f"/api/v1/matches?competition_id={first.competition_id}&season_id={first.season_id}&limit=50"
        tasks = args.concurrency * 2
        def concurrent_request(_):
            started = time.perf_counter()
            response = client.get(list_route)
            return response.status_code, len(response.content), (time.perf_counter() - started) * 1000
        with ThreadPoolExecutor(max_workers=args.concurrency) as pool:
            results = list(pool.map(concurrent_request, range(tasks)))
        if any(status != 200 for status, _, _ in results):
            raise RuntimeError("Concurrent read returned a non-200 response")
        durations = [row[2] for row in results]
        output["concurrent_reads"] = {"workers": args.concurrency, "requests": tasks,
            "response_bytes": results[0][1], "latencies_ms": [round(x, 2) for x in durations],
            "p50_ms": percentile(durations, 50), "p95_ms": percentile(durations, 95)}
    output["peak_process_working_set_bytes"] = memory_peak_bytes()
    output["note"] = ("The first request is not a true cold-cache measurement because Windows filesystem cache "
                      "is not cleared. Frontend rendering/filter timings are collected by frontend/scripts/benchmark-ui.mjs.")
    print(json.dumps(output, indent=2))
    engine.dispose()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
