"""Isolated, source-only WSL acquisition and recovery. Never opens a database."""
from __future__ import annotations

import contextlib
from collections import Counter
import hashlib
import http.client
import json
import os
from pathlib import Path
import shutil
import stat
import time
from datetime import datetime, timezone
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener
from uuid import uuid4

from .source import BASE_URL, REVISION
from .source_validation import (DuplicateSourceError, SourceValidationError, StructuralValidationError,
                                VALIDATOR_VERSION, parse_array, validate_pair)
from .pipeline import validate_match
from .wsl_scope import FULL_SEASON_IDS, PILOT_IDS

CATALOG_SHA256 = "f0f3a5509f0ca9a1b5315b3a78d86d1c4c6909be5d16f2999c2d2295d6f3a22e"
KINDS = ("events", "lineups")
MAX_WORKERS = 8
MAX_FILE_BYTES = 32 * 1024 * 1024
RESERVE_BYTES = 1024 ** 3
KINDS_COUNT = len(FULL_SEASON_IDS) * len(KINDS)


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def sync_write(path, raw):
    with path.open("xb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())


def write_json(path, value, *, replace=False):
    reject_links(path)
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    temp = path.with_name(path.name + "." + uuid4().hex + ".tmp")
    sync_write(temp, raw)
    if replace:
        os.replace(temp, path)
    else:
        if path.exists():
            raise SourceValidationError("Refusing to replace immutable metadata")
        os.rename(temp, path)


def reject_links(path):
    for part in (*reversed(path.parents), path):
        try:
            info = part.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
            raise SourceValidationError("Linked or reparse-point cache path")
        if part == path and info.st_nlink > 1 and path.is_file():
            raise SourceValidationError("Hard-linked cache file")


class FetchError(RuntimeError):
    def __init__(self, message, retryable=False):
        super().__init__(message)
        self.retryable = retryable


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def fetch_pinned(url, method, destination, *, attempts=3, opener=None, sleep=time.sleep):
    """Fetch only the caller's pinned URL. Partial output is never published."""
    allowed = {BASE_URL + f"{kind}/{mid}.json" for mid in FULL_SEASON_IDS for kind in KINDS}
    if url not in allowed or method not in ("GET", "HEAD"):
        raise SourceValidationError("Unexpected source URL or method")
    opener = opener or build_opener(NoRedirect())
    for attempt in range(1, attempts + 1):
        try:
            with opener.open(Request(url, method=method), timeout=60) as response:
                if response.status != 200 or response.geturl() != url:
                    raise FetchError("Unexpected HTTP status or redirect")
                length = response.headers.get("Content-Length")
                if length is not None and (not length.isdigit() or int(length) > MAX_FILE_BYTES):
                    raise SourceValidationError("Invalid or excessive response size")
                if method == "GET":
                    size = 0
                    with destination.open("wb") as handle:
                        while chunk := response.read(128 * 1024):
                            size += len(chunk)
                            if size > MAX_FILE_BYTES:
                                raise SourceValidationError("Response exceeds file limit")
                            handle.write(chunk)
                        handle.flush()
                        os.fsync(handle.fileno())
                    if length is not None and size != int(length):
                        raise FetchError("Incomplete response body", retryable=True)
                return {"http_status": 200, "attempts": attempt}
        except HTTPError as exc:
            failure = FetchError(f"HTTP {exc.code}", retryable=exc.code in (429, 500, 502, 503, 504))
        except (URLError, TimeoutError, ConnectionError, http.client.IncompleteRead) as exc:
            failure = FetchError(type(exc).__name__, retryable=True)
        except FetchError as exc:
            failure = exc
        if not failure.retryable or attempt == attempts:
            raise failure
        sleep(min(2 ** (attempt - 1), 8))
    raise AssertionError("Unreachable")


@contextlib.contextmanager
def writer_lock(root):
    path = root / "writer.lock"
    reject_links(path)
    with path.open("a+b") as handle:
        if path.stat().st_size == 0:
            handle.write(b"0")
            handle.flush()
        handle.seek(0)
        if os.name == "nt":
            import msvcrt
            try:
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError as exc:
                raise SourceValidationError("Another source writer holds the lock") from exc
        else:
            import fcntl
            try:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError as exc:
                raise SourceValidationError("Another source writer holds the lock") from exc
        try:
            yield
        finally:
            handle.seek(0)
            if os.name == "nt":
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(handle, fcntl.LOCK_UN)


def load_inputs(pilot_source, fingerprint_path):
    raw_root = pilot_source / "raw" / REVISION
    catalog_file = raw_root / "matches/37/281.json"
    competition_file = raw_root / "competitions.json"
    for path, relative in ((catalog_file, "matches/37/281.json"), (competition_file, "competitions.json")):
        reject_links(path)
        reject_links(path.with_suffix(".meta.json"))
        meta = read_json(path.with_suffix(".meta.json"))
        if (meta.get("revision") != REVISION or meta.get("url") != BASE_URL + relative
                or meta.get("sha256") != digest(path.read_bytes())):
            raise SourceValidationError("Catalog provenance mismatch")
    if digest(catalog_file.read_bytes()) != CATALOG_SHA256:
        raise SourceValidationError("Pinned match catalog fingerprint mismatch")
    matches, catalogs = read_json(catalog_file), read_json(competition_file)
    if (not isinstance(matches, list) or len(matches) != KINDS_COUNT // 2
            or sorted(m["match_id"] for m in matches) != list(FULL_SEASON_IDS)):
        raise SourceValidationError("Catalog differs from frozen 132-match selection")
    home, away = Counter(), Counter()
    pairs = set()
    for mid in FULL_SEASON_IDS:
        teams, checks = validate_match({"competitions": catalogs, "matches": matches}, mid, 37, 281)
        if checks.errors or len(teams) != 2:
            raise SourceValidationError(f"Invalid catalog match {mid}")
        match = next(m for m in matches if m["match_id"] == mid)
        h, a = match["home_team"]["home_team_id"], match["away_team"]["away_team_id"]
        if (h, a) in pairs:
            raise SourceValidationError("Duplicate catalog pairing")
        pairs.add((h, a))
        home[h] += 1
        away[a] += 1
    if len(home) != 12 or set(home) != set(away) or any(home[t] != 11 or away[t] != 11 for t in home):
        raise SourceValidationError("Unexpected catalog team coverage")
    refs = read_json(fingerprint_path)
    if (refs.get("source_revision") != REVISION or refs.get("schema_version") != 1
            or set(refs.get("matches", {})) != {str(i) for i in PILOT_IDS}):
        raise SourceValidationError("Pilot fingerprint manifest mismatch")
    return raw_root, catalogs, matches, refs["matches"]


def check_space(path):
    # Worst-case bound includes every file at the enforced response limit.
    required = KINDS_COUNT * MAX_FILE_BYTES + 256 * 1024 ** 2 + RESERVE_BYTES
    free = shutil.disk_usage(path).free
    if free < required:
        raise SourceValidationError(f"Insufficient space: {free} bytes free, {required} required")
    return {"free_bytes": free, "required_bytes": required, "reserve_bytes": RESERVE_BYTES}

class SourceCache:
    """One writer, immutable validated bundles, recoverable staging and per-match ledgers."""

    def __init__(self, root, pilot_source, fingerprint_path, fetch=fetch_pinned):
        self.root = Path(root)
        self.pilot_source = Path(pilot_source)
        self.fingerprint_path = Path(fingerprint_path)
        self.fetch = fetch
        self.downloaded = 0
        self.current_files = {}

    def setup(self):
        reject_links(self.root)
        identity = {"schema_version": 1, "revision": REVISION, "competition_id": 37,
                    "season_id": 281, "catalog_sha256": CATALOG_SHA256,
                    "validator_version": VALIDATOR_VERSION}
        if self.root.exists():
            marker = self.root / "cache-identity.json"
            reject_links(marker)
            if not marker.is_file() or read_json(marker) != identity:
                raise SourceValidationError("Existing cache has no matching identity")
        else:
            self.root.mkdir()
            write_json(self.root / "cache-identity.json", identity)
        for name in ("staging", "validated", "ledger", "quarantine", "reports"):
            path = self.root / name
            reject_links(path)
            path.mkdir(exist_ok=True)

    def ledger(self, mid, state, files, error=None):
        value = {"match_id": mid, "revision": REVISION, "state": state,
                 "files": files, "updated_at": utc_now(), "error": error}
        write_json(self.root / "ledger" / f"{mid}.json", value, replace=True)
        return value

    def quarantine(self, path, label):
        reject_links(path)
        target = self.root / "quarantine" / (label + "-" + uuid4().hex)
        if target.exists():
            raise SourceValidationError("Quarantine collision")
        os.rename(path, target)

    def metadata(self, folder, mid, kind, refs):
        file = folder / f"{kind}.json"
        meta_path = folder / f"{kind}.meta.json"
        reject_links(file)
        reject_links(meta_path)
        meta = read_json(meta_path)
        if file.stat().st_size > MAX_FILE_BYTES:
            raise SourceValidationError("Cached source exceeds byte limit")
        raw = file.read_bytes()
        if (len(raw) > MAX_FILE_BYTES or meta.get("revision") != REVISION
                or meta.get("url") != BASE_URL + f"{kind}/{mid}.json"
                or meta.get("http_status") != 200 or meta.get("sha256") != digest(raw)
                or meta.get("bytes") != len(raw) or meta.get("origin") not in ("pilot", "downloaded")):
            raise SourceValidationError(f"{kind}: cached provenance or hash mismatch")
        expected = refs.get(str(mid), {}).get(kind)
        if expected is not None and meta["sha256"] != expected:
            raise SourceValidationError(f"{kind}: pinned pilot fingerprint mismatch")
        if (mid in PILOT_IDS) != (meta["origin"] == "pilot"):
            raise SourceValidationError(f"{kind}: invalid source origin")
        return meta, parse_array(raw)

    def stage_file(self, folder, raw_root, mid, kind, refs):
        file, meta_path = folder / f"{kind}.json", folder / f"{kind}.meta.json"
        part = folder / f"{kind}.part"
        for path in (file, meta_path, part):
            reject_links(path)
        if part.exists():
            self.quarantine(part, f"{mid}-{kind}-partial")
        if file.exists() and not meta_path.exists():
            self.quarantine(file, f"{mid}-{kind}-orphan")
        if meta_path.exists():
            meta, _ = self.metadata(folder, mid, kind, refs)
            return meta
        url = BASE_URL + f"{kind}/{mid}.json"
        if mid in PILOT_IDS:
            source = raw_root / kind / f"{mid}.json"
            source_meta = source.with_suffix(".meta.json")
            reject_links(source)
            reject_links(source_meta)
            original = read_json(source_meta)
            raw = source.read_bytes()
            if (original.get("url") != url or original.get("revision") != REVISION
                    or original.get("sha256") != digest(raw) or digest(raw) != refs[str(mid)][kind]
                    or len(raw) > MAX_FILE_BYTES):
                raise SourceValidationError(f"{kind}: pilot provenance mismatch")
            response = self.fetch(url, "HEAD", None)
            sync_write(part, raw)
            origin = "pilot"
        else:
            response = self.fetch(url, "GET", part)
            self.downloaded += 1
            origin = "downloaded"
        if response.get("http_status") != 200:
            raise SourceValidationError("Successful pinned HTTP response required")
        raw = part.read_bytes()
        if len(raw) > MAX_FILE_BYTES:
            raise SourceValidationError("Source exceeds byte limit")
        parse_array(raw)
        meta = {"match_id": mid, "kind": kind, "url": url, "revision": REVISION,
                "sha256": digest(raw), "bytes": len(raw), "origin": origin,
                "http_status": 200, "attempts": response["attempts"], "retrieved_at": utc_now()}
        if file.exists() or meta_path.exists():
            raise SourceValidationError("Refusing to overwrite staged source")
        os.rename(part, file)
        write_json(meta_path, meta)
        return meta

    def process_match(self, raw_root, catalogs, matches, refs, mid, seen_ids, seen_hashes, verify_only=False):
        folder = self.root / "validated" / str(mid)
        stage = self.root / "staging" / str(mid)
        reject_links(folder)
        reject_links(stage)
        self.current_files = {kind: {"status": "pending"} for kind in KINDS}
        if verify_only and not folder.exists():
            raise SourceValidationError("Verified bundle is missing; network disabled")
        self.ledger(mid, "pending", self.current_files)
        published = folder.exists()
        if not published:
            stage.mkdir(exist_ok=True)
            folder = stage
        try:
            for kind in KINDS:
                if not published:
                    self.current_files[kind] = {"status": "downloading"}
                    self.ledger(mid, "downloading", self.current_files)
                    try:
                        meta = self.stage_file(folder, raw_root, mid, kind, refs)
                    except SourceValidationError:
                        self.current_files[kind]["status"] = "invalid"
                        raise
                    except FetchError as exc:
                        self.current_files[kind]["status"] = "retryable" if exc.retryable else "failed"
                        raise
                else:
                    meta, _ = self.metadata(folder, mid, kind, refs)
                if meta.get("match_id") != mid or meta.get("kind") != kind:
                    raise SourceValidationError("Source identity mismatch")
                self.current_files[kind] = {**meta, "status": "staged"}
                self.ledger(mid, "downloading", self.current_files)
            em, events = self.metadata(folder, mid, "events", refs)
            lm, lineups = self.metadata(folder, mid, "lineups", refs)
            summary, ids = validate_pair(mid, catalogs, matches, events, lineups)
            if seen_ids.intersection(ids):
                raise DuplicateSourceError("Duplicate event ID across matches")
            for kind, meta in (("events", em), ("lineups", lm)):
                owner = seen_hashes.get(meta["sha256"])
                if owner is not None and owner != (mid, kind):
                    raise SourceValidationError("Duplicate source content across files")
            evidence = {"match_id": mid, "revision": REVISION, "validator_version": VALIDATOR_VERSION,
                        "files": {k: self.current_files[k]["sha256"] for k in KINDS}, **summary}
            proof = folder / "validation.json"
            reject_links(proof)
            if proof.exists():
                if read_json(proof) != evidence:
                    raise SourceValidationError("Validation evidence mismatch")
            elif published:
                raise SourceValidationError("Published bundle lacks validation evidence")
            else:
                write_json(proof, evidence)
            if not published:
                destination = self.root / "validated" / str(mid)
                if destination.exists():
                    raise SourceValidationError("Validated destination already exists")
                os.rename(stage, destination)
            seen_ids.update(ids)
            for kind in KINDS:
                meta = self.current_files[kind]
                seen_hashes[meta["sha256"]] = (mid, kind)
                meta["status"] = "validated"
            result = self.ledger(mid, "validated", self.current_files)
            result["summary"] = summary
            return result
        except (SourceValidationError, ValueError, TypeError, KeyError, AttributeError) as exc:
            if not published and stage.exists():
                self.quarantine(stage, f"{mid}-invalid")
            self.ledger(mid, "failed", self.current_files, str(exc))
            raise
        except FetchError as exc:
            state = "retryable" if exc.retryable else "failed"
            self.ledger(mid, state, self.current_files, str(exc))
            raise

    def run(self, *, verify_only=False):
        from concurrent.futures import ThreadPoolExecutor

        self.downloaded = 0
        if verify_only and not self.root.is_dir():
            raise SourceValidationError("No existing cache to verify")
        raw_root, catalogs, matches, refs = load_inputs(self.pilot_source, self.fingerprint_path)
        space = check_space(self.pilot_source)
        self.setup()
        results = {str(mid): {"match_id": mid, "state": "pending", "files": {}}
                   for mid in FULL_SEASON_IDS}
        seen_ids, seen_hashes = set(), {}
        failure = None

        def process_one(mid):
            was_published = (self.root / "validated" / str(mid)).exists()
            worker = SourceCache(self.root, self.pilot_source, self.fingerprint_path, fetch=self.fetch)
            ids, hashes = set(), {}
            try:
                result = worker.process_match(raw_root, catalogs, matches, refs, mid, ids, hashes, verify_only)
            except (SourceValidationError, FetchError, ValueError, TypeError, KeyError, AttributeError, OSError) as exc:
                state = "retryable" if isinstance(exc, FetchError) and exc.retryable else "failed"
                category = ("duplicate" if isinstance(exc, DuplicateSourceError) else
                            "structural" if isinstance(exc, StructuralValidationError) else "other")
                result = {"match_id": mid, "state": state, "files": worker.current_files,
                          "error": str(exc), "failure_category": category}
            return result, ids, hashes, worker.downloaded, was_published

        # A single process owns the writer lock. Each worker owns one match directory
        # and ledger. The coordinator checks cross-match identity before batch acceptance.
        with writer_lock(self.root), ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
            for start in range(0, len(FULL_SEASON_IDS), MAX_WORKERS):
                batch = FULL_SEASON_IDS[start:start + MAX_WORKERS]
                futures = [pool.submit(process_one, mid) for mid in batch]
                for mid, future in zip(batch, futures):
                    result, ids, hashes, downloads, was_published = future.result()
                    self.downloaded += downloads
                    if result["state"] == "validated":
                        conflict = bool(seen_ids.intersection(ids)) or any(
                            key in seen_hashes and seen_hashes[key] != owner for key, owner in hashes.items())
                        if conflict:
                            message = "Duplicate event ID or source content across matches"
                            result["state"], result["error"] = "failed", message
                            result["failure_category"] = "duplicate"
                            if not was_published:
                                self.quarantine(self.root / "validated" / str(mid), f"{mid}-cross-match-conflict")
                            self.ledger(mid, "failed", result["files"], message)
                        else:
                            seen_ids.update(ids)
                            seen_hashes.update(hashes)
                    results[str(mid)] = result
                    if result["state"] != "validated":
                        failure = result.get("error", "Source validation failed")
                if failure:
                    break
            validated = [r for r in results.values() if r["state"] == "validated"]
            files = [f for r in validated for f in r["files"].values()]
            report = {"revision": REVISION, "competition_id": 37, "season_id": 281,
                      "validator_version": VALIDATOR_VERSION, "generated_at": utc_now(),
                      "expected_matches": len(FULL_SEASON_IDS), "expected_files": KINDS_COUNT,
                      "validated_matches": len(validated), "validated_files": len(files),
                      "reused_pilot_files": sum(f["origin"] == "pilot" for f in files),
                      "downloaded_files_in_cache": sum(f["origin"] == "downloaded" for f in files),
                      "new_downloads_this_run": self.downloaded,
                      "failed_files": sum(f.get("status") in ("failed", "retryable")
                                          for r in results.values() for f in r["files"].values()),
                      "invalid_files": sum(f.get("status") == "invalid"
                                           for r in results.values() for f in r["files"].values()),
                      "unvalidated_files": KINDS_COUNT - len(files),
                      "duplicate_id_failures": sum(r.get("failure_category") == "duplicate" for r in results.values()),
                      "structural_validation_failures": sum(r.get("failure_category") in ("structural", "duplicate")
                                                            for r in results.values()),
                      "failed_matches": sum(r["state"] == "failed" for r in results.values()),
                      "retryable_matches": sum(r["state"] == "retryable" for r in results.values()),
                      "pending_matches": sum(r["state"] == "pending" for r in results.values()),
                      "validation_error": failure, "storage_preflight": space,
                      "upstream_completeness": "unknown", "matches": results}
            report["status"] = "passed" if len(validated) == len(FULL_SEASON_IDS) else "incomplete"
            write_json(self.root / "reports" / "source-validation.json", report, replace=True)
            lines = ["# WSL source validation", "", f"Status: {report['status']}",
                     f"Revision: {REVISION}", f"Validated: {len(files)}/{KINDS_COUNT} files",
                     f"Reused pilot: {report['reused_pilot_files']}",
                     f"Downloaded in cache: {report['downloaded_files_in_cache']}",
                     f"New downloads this run: {self.downloaded}",
                     f"Failed matches: {report['failed_matches']}",
                     f"Retryable matches: {report['retryable_matches']}",
                     f"Pending matches: {report['pending_matches']}",
                     "Upstream completeness: unknown", f"Error: {failure or 'none'}", "",
                     "Per-file fingerprints and match states are in source-validation.json."]
            target = self.root / "reports" / "source-validation.md"
            reject_links(target)
            temp = target.with_name(target.name + "." + uuid4().hex + ".tmp")
            sync_write(temp, ("\n".join(lines) + "\n").encode())
            os.replace(temp, target)
        return report


def preflight(pilot_source, fingerprint_path):
    raw_root, catalogs, matches, refs = load_inputs(pilot_source, fingerprint_path)
    total = 0
    for mid in PILOT_IDS:
        data = {}
        for kind in KINDS:
            path = raw_root / kind / f"{mid}.json"
            meta_path = path.with_suffix(".meta.json")
            reject_links(path)
            reject_links(meta_path)
            raw, meta = path.read_bytes(), read_json(meta_path)
            if (meta.get("revision") != REVISION or meta.get("url") != BASE_URL + f"{kind}/{mid}.json"
                    or meta.get("sha256") != digest(raw) or digest(raw) != refs[str(mid)][kind]):
                raise SourceValidationError(f"Pilot fingerprint mismatch: {mid}/{kind}")
            total += len(raw)
            data[kind] = parse_array(raw)
        validate_pair(mid, catalogs, matches, data["events"], data["lineups"])
    return {**check_space(pilot_source), "pilot_files_verified": len(PILOT_IDS) * 2,
            "pilot_source_bytes": total,
            "estimated_full_source_bytes": round(total * len(FULL_SEASON_IDS) / len(PILOT_IDS)),
            "estimate_basis": "Pilot mean, not an upper bound"}


def main():
    import argparse
    parser = argparse.ArgumentParser(description="Validate pinned WSL sources without database access")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--preflight", action="store_true", help="Check local inputs and space without writes")
    mode.add_argument("--verify-only", action="store_true", help="Revalidate published cache without network")
    args = parser.parse_args()
    repo = Path(__file__).resolve().parents[2]
    pilot_source = Path.home() / "Projects" / "TACTIQ-pilots" / "wsl-2023-24-4b73468" / "source"
    root = pilot_source / "full-season-validation"
    fingerprints = repo / "ingestion/manifests/wsl-2023-24-pilot-fingerprints.json"
    try:
        reject_links(root)
        if root.resolve() != root.absolute() or repo == root.resolve() or repo in root.resolve().parents:
            raise SourceValidationError("Invalid external validation cache path")
        manifest_path = repo / "ingestion/manifests/wsl-2023-24-full-season.json"
        from .manifest import load_manifest
        manifest = load_manifest(manifest_path)
        if manifest.match_ids != FULL_SEASON_IDS:
            raise SourceValidationError("Full-season manifest differs from frozen selection")
        space = preflight(pilot_source, fingerprints)
        if args.preflight:
            print(json.dumps(space, indent=2))
            return 0
        result = SourceCache(root, pilot_source, fingerprints).run(verify_only=args.verify_only)
        print(json.dumps({k: result[k] for k in ("status", "expected_files", "validated_files",
              "reused_pilot_files", "downloaded_files_in_cache", "new_downloads_this_run",
              "failed_files", "invalid_files", "unvalidated_files")}, indent=2))
        return 0 if result["status"] == "passed" else 1
    except (SourceValidationError, FetchError, OSError, ValueError, KeyError) as exc:
        print(json.dumps({"status": "blocked", "error": str(exc)}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
