"""Retrieve pinned StatsBomb files without replacing cached source bytes."""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import urlopen

REVISION = "4b73468fc5b0f1950f9f66fada70ad3a4f9327cb"
BASE_URL = f"https://raw.githubusercontent.com/hudl/open-data/{REVISION}/data/"
MATCHES = {3869685: (43, 106), 3869519: (43, 106), 8658: (43, 3)}


class SourceError(RuntimeError):
    """A source file could not be retrieved or verified."""


def publish_bytes(path: Path, data: bytes) -> None:
    """Publish a complete file without replacing an existing destination."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.link(temp, path)
    except OSError as exc:
        raise SourceError(f"Could not publish {path} without replacing existing data") from exc
    finally:
        os.unlink(temp)


def fetch_bytes(url: str) -> bytes:
    try:
        with urlopen(url, timeout=60) as response:
            raw = response.read()
        json.loads(raw)
        return raw
    except (HTTPError, URLError, TimeoutError, ValueError, OSError) as exc:
        raise SourceError(f"Could not retrieve valid JSON from {url}") from exc


def read_source(root: Path, relative: str) -> tuple[object, dict]:
    """Verify cached pairs. Recover a missing partner only from matching pinned bytes."""
    path = root / "raw" / REVISION / relative
    metadata = path.with_suffix(".meta.json")
    url = BASE_URL + relative
    info = None
    try:
        if metadata.exists():
            info = json.loads(metadata.read_text(encoding="utf-8"))
            if (not isinstance(info, dict) or info.get("url") != url
                    or info.get("revision") != REVISION
                    or not isinstance(info.get("sha256"), str)
                    or len(info["sha256"]) != 64):
                raise SourceError(f"Invalid cached provenance: {metadata}")
        if path.exists():
            raw = path.read_bytes()
            if info is not None:
                if hashlib.sha256(raw).hexdigest() != info["sha256"]:
                    raise SourceError(f"Cached checksum mismatch: {path}")
                return json.loads(raw), info
            # A crash between publications left raw bytes without metadata.
            # Recover only if the pinned source confirms the exact bytes.
            if fetch_bytes(url) != raw:
                raise SourceError(f"Incomplete or conflicting cached source: {path}")
        else:
            raw = fetch_bytes(url)
            if info is not None and hashlib.sha256(raw).hexdigest() != info["sha256"]:
                raise SourceError(f"Cached metadata conflicts with pinned source: {metadata}")
            publish_bytes(path, raw)
        if info is None:
            info = {"url": url, "revision": REVISION, "sha256": hashlib.sha256(raw).hexdigest(),
                    "retrieved_at": datetime.now(timezone.utc).isoformat()}
            publish_bytes(metadata, (json.dumps(info, indent=2) + "\n").encode("utf-8"))
        return json.loads(raw), info
    except (ValueError, KeyError, OSError) as exc:
        raise SourceError(f"Invalid cached source: {path}") from exc


def match_scope(match_id: int, manifest=None) -> tuple[int, int]:
    if manifest is not None:
        from .wsl_scope import require_ingestion_enabled
        require_ingestion_enabled(manifest)
        return manifest.scope(match_id)
    if match_id not in MATCHES:
        raise SourceError(f"Unsupported match ID: {match_id}")
    return MATCHES[match_id]


def assert_match_enabled(match_id: int, competition: int, season: int) -> None:
    from .wsl_scope import PILOT_IDS
    expected = MATCHES.get(match_id)
    if match_id in PILOT_IDS:
        expected = (37, 281)
    if expected != (competition, season):
        raise ValueError("Match is outside the enabled ingestion scope")


def match_sources(root: Path, match_id: int, manifest=None) -> tuple[dict, dict]:
    competition, season = match_scope(match_id, manifest)
    paths = {"competitions": "competitions.json", "matches": f"matches/{competition}/{season}.json",
             "events": f"events/{match_id}.json", "lineups": f"lineups/{match_id}.json"}
    documents, provenance = {}, {}
    for key, relative in paths.items():
        documents[key], provenance[key] = read_source(root, relative)
    return documents, provenance
