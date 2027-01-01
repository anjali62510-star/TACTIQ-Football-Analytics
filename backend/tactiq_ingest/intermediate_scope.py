"""Frozen WSL intermediate selection. No source retrieval or database writes."""
import hashlib
import itertools
import json
from collections import Counter
from pathlib import Path

from .source import REVISION
from .wsl_scope import FULL_SEASON_IDS

MANIFEST = Path(__file__).resolve().parents[2] / "ingestion/manifests/wsl-2023-24-intermediate-36.json"
MANIFEST_SHA256 = "d3800d9d9819c077f2503dcac37fe1224eab773f846d84e05e72979fc0510829"
CATALOG_SHA256 = "f0f3a5509f0ca9a1b5315b3a78d86d1c4c6909be5d16f2999c2d2295d6f3a22e"


def select_fixtures(matches):
    """First feasible balanced solution in a stable order."""
    teams = sorted({m["home_team"]["home_team_id"] for m in matches})
    if len(teams) != 12 or len(matches) != 132:
        raise ValueError("Expected the frozen 12-team, 132-match catalog")
    groups = {t: sorted((m for m in matches if m["home_team"]["home_team_id"] == t),
              key=lambda m: hashlib.sha256(("tactiq-intermediate-36-v1:" +
                                             str(m["match_id"])).encode()).hexdigest()) for t in teams}
    away, pairs, chosen = Counter(), set(), []

    def search(i):
        if i == len(teams):
            return all(away[t] == 3 for t in teams)
        home = teams[i]
        for combo in itertools.combinations(groups[home], 3):
            dest = [m["away_team"]["away_team_id"] for m in combo]
            edges = [tuple(sorted((home, d))) for d in dest]
            if len(set(edges)) != 3 or any(away[d] >= 3 for d in dest) or any(e in pairs for e in edges):
                continue
            away.update(dest)
            pairs.update(edges)
            possible = all(away[t] + sum(any(m["away_team"]["away_team_id"] == t and
                tuple(sorted((h, t))) not in pairs for m in groups[h]) for h in teams[i+1:]) >= 3
                for t in teams)
            if possible:
                chosen.extend(combo)
                if search(i+1):
                    return True
                del chosen[-3:]
            away.subtract(dest)
            pairs.difference_update(edges)
        return False

    if not search(0):
        raise ValueError("No balanced selection found")
    return tuple(sorted(m["match_id"] for m in chosen))


def load_selection():
    raw = MANIFEST.read_bytes()
    if hashlib.sha256(raw).hexdigest() != MANIFEST_SHA256:
        raise ValueError("Intermediate manifest fingerprint mismatch")
    data = json.loads(raw)
    if (set(data) != {"schema_version", "name", "competition_id", "season_id", "source_revision",
                      "catalog_sha256", "selection_method", "matches"} or
        (data["schema_version"], data["name"], data["competition_id"], data["season_id"],
         data["source_revision"], data["catalog_sha256"]) !=
        (1, "wsl-2023-24-intermediate-36", 37, 281, REVISION, CATALOG_SHA256)):
        raise ValueError("Invalid intermediate manifest")
    rows = data["matches"]
    ids = [r["match_id"] for r in rows]
    if (len(ids) != 36 or len(set(ids)) != 36 or ids != sorted(ids) or
            not set(ids) <= set(FULL_SEASON_IDS)):
        raise ValueError("Invalid intermediate match scope")
    for row in rows:
        if set(row) != {"match_id", "events_sha256", "lineups_sha256"}:
            raise ValueError("Invalid intermediate fingerprint fields")
        for key in ("events_sha256", "lineups_sha256"):
            digest = row[key]
            if not isinstance(digest, str) or len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
                raise ValueError("Invalid intermediate fingerprint")
    return data
