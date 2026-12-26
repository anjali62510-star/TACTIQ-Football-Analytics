"""Retrieve pinned StatsBomb files and preserve their original bytes."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import urlopen

REVISION = "4b73468fc5b0f1950f9f66fada70ad3a4f9327cb"
BASE_URL = f"https://raw.githubusercontent.com/hudl/open-data/{REVISION}/data/"
MATCHES = {3869685: (43, 106), 3869519: (43, 106), 8658: (43, 3)}


class SourceError(RuntimeError):
    """A source file could not be retrieved or verified."""


def read_source(root: Path, relative: str) -> tuple[object, dict]:
    """Read a cached pinned file or retrieve it once. Never replace raw bytes."""
    path = root / "raw" / REVISION / relative
    metadata = path.with_suffix(".meta.json")
    url = BASE_URL + relative
    if path.exists():
        if not metadata.exists():
            raise SourceError(f"Missing provenance for {path}")
        try:
            raw = path.read_bytes()
            info = json.loads(metadata.read_text(encoding="utf-8"))
            if info["sha256"] != hashlib.sha256(raw).hexdigest() or info["url"] != url:
                raise SourceError(f"Cached file provenance mismatch: {path}")
            return json.loads(raw), info
        except (ValueError, KeyError, OSError) as exc:
            raise SourceError(f"Invalid cached file: {path}") from exc
    try:
        with urlopen(url, timeout=60) as response:
            raw = response.read()
        data = json.loads(raw)
    except (HTTPError, URLError, TimeoutError, ValueError, OSError) as exc:
        raise SourceError(f"Could not retrieve valid JSON from {url}: {exc}") from exc
    info = {
        "url": url,
        "revision": REVISION,
        "sha256": hashlib.sha256(raw).hexdigest(),
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open("xb") as handle:
            handle.write(raw)
        with metadata.open("x", encoding="utf-8") as handle:
            json.dump(info, handle, indent=2)
            handle.write("\n")
    except OSError as exc:
        raise SourceError(f"Could not preserve source file {path}: {exc}") from exc
    return data, info


def match_sources(root: Path, match_id: int) -> tuple[dict, dict]:
    """Return source documents and provenance for one supported match."""
    if match_id not in MATCHES:
        raise SourceError(f"Unsupported match ID: {match_id}")
    competition, season = MATCHES[match_id]
    paths = {
        "competitions": "competitions.json",
        "matches": f"matches/{competition}/{season}.json",
        "events": f"events/{match_id}.json",
        "lineups": f"lineups/{match_id}.json",
    }
    documents, provenance = {}, {}
    for key, relative in paths.items():
        documents[key], provenance[key] = read_source(root, relative)
    return documents, provenance
