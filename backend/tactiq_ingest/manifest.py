"""Explicit, revision-pinned dataset selection. No implicit season expansion."""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from .source import REVISION, read_source
from .wsl_scope import require_ingestion_enabled, validate_selection


@dataclass(frozen=True)
class DatasetManifest:
    name: str
    competition_id: int
    season_id: int
    source_revision: str
    match_ids: tuple[int, ...]

    def scope(self, match_id: int) -> tuple[int, int]:
        validate_selection(self.competition_id, self.season_id, self.source_revision, self.match_ids)
        if match_id not in self.match_ids:
            raise ValueError(f"Match {match_id} is not in the manifest")
        return self.competition_id, self.season_id


def external_storage(path: Path | None) -> Path:
    if path is None or not path.is_absolute():
        raise ValueError("Manifest workflows require an absolute external --storage path")
    root = path.resolve()
    repo = Path(__file__).resolve().parents[2]
    if root == repo or repo in root.parents:
        raise ValueError("Manifest storage must be outside the repository")
    return root


def validate_document(doc: dict, manifest: DatasetManifest, match_id: int) -> None:
    manifest.scope(match_id)
    match = doc.get("match") or {}
    if (match.get("match_id"), match.get("competition_id"), match.get("season_id")) != (
            match_id, manifest.competition_id, manifest.season_id):
        raise ValueError("Canonical match differs from manifest")
    sources = doc.get("provenance") or {}
    if not sources or any(not isinstance(s, dict) or s.get("revision") != manifest.source_revision
                          for s in sources.values()):
        raise ValueError("Canonical source revision differs from manifest")


def load_manifest(path: Path) -> DatasetManifest:
    data = json.loads(path.read_text(encoding="utf-8"))
    fields = {"schema_version", "name", "competition_id", "season_id", "source_revision", "match_ids"}
    if not isinstance(data, dict) or set(data) != fields:
        raise ValueError("Manifest must contain exactly the required fields")
    if type(data["schema_version"]) is not int or data["schema_version"] != 1:
        raise ValueError("Unsupported manifest schema version")
    if not isinstance(data["name"], str) or not data["name"].strip():
        raise ValueError("Manifest name must be nonempty")
    for key in ("competition_id", "season_id"):
        if type(data[key]) is not int or data[key] <= 0:
            raise ValueError(f"Invalid {key}")
    if data["source_revision"] != REVISION:
        raise ValueError("Manifest revision differs from the pinned source revision")
    ids = data["match_ids"]
    if not isinstance(ids, list) or not ids or any(type(i) is not int or i <= 0 for i in ids):
        raise ValueError("Manifest requires explicit positive integer match IDs")
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate match IDs in manifest")
    validate_selection(data["competition_id"], data["season_id"], data["source_revision"], ids)
    return DatasetManifest(data["name"], data["competition_id"], data["season_id"],
                           data["source_revision"], tuple(ids))


def preflight(root: Path, manifest: DatasetManifest) -> dict:
    """Verify selection against pinned catalogs before fetching any match files."""
    require_ingestion_enabled(manifest)
    catalogs, cp = read_source(root, "competitions.json")
    matches, mp = read_source(root, f"matches/{manifest.competition_id}/{manifest.season_id}.json")
    if cp.get("revision") != manifest.source_revision or mp.get("revision") != manifest.source_revision:
        raise ValueError("Catalog revision mismatch")
    if not isinstance(catalogs, list) or not any(
        isinstance(c, dict) and (c.get("competition_id"), c.get("season_id")) ==
        (manifest.competition_id, manifest.season_id) for c in catalogs
    ):
        raise ValueError("Competition/season not in pinned catalog")
    if not isinstance(matches, list):
        raise ValueError("Invalid match catalog")
    from .pipeline import validate_match
    selected = []
    for mid in manifest.match_ids:
        docs = {"competitions": catalogs, "matches": matches}
        _, checks = validate_match(docs, mid, manifest.competition_id, manifest.season_id)
        if checks.errors:
            raise ValueError(f"Match {mid}: {'; '.join(checks.errors)}")
        match = next(m for m in matches if m["match_id"] == mid)
        selected.append({"match_id": mid, "date": match.get("match_date"),
                         "home_team_id": match["home_team"]["home_team_id"],
                         "away_team_id": match["away_team"]["away_team_id"]})
    return {"name": manifest.name, "source_revision": manifest.source_revision,
            "competition_id": manifest.competition_id, "season_id": manifest.season_id,
            "selected_count": len(selected), "matches": selected}
