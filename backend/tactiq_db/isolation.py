"""Fail-closed path policy for ingestion writes. No full-season target is approved."""
from __future__ import annotations

import os
import stat
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy.engine import make_url

REPO_ROOT = Path(__file__).resolve().parents[2]
PILOT_DATABASE = (Path.home() / "Projects" / "TACTIQ-pilots" /
                  "wsl-2023-24-4b73468" / "pilot.sqlite3")
FULL_SEASON_TARGETS: tuple[Path, ...] = ()
INTERMEDIATE_DATABASE = Path("C:/Users/Anjali/Projects/TACTIQ-pilots/wsl-2023-24-4b73468/databases/intermediate-36.sqlite3")
INTERMEDIATE_TARGETS = (INTERMEDIATE_DATABASE,)


def _reject_links(path: Path) -> None:
    # Check lexical ancestors before resolve, including Windows junctions.
    for part in (*reversed(path.parents), path):
        try:
            info = part.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
            raise ValueError("Linked or reparse-point target paths are forbidden")
        if part == path and info.st_nlink > 1:
            raise ValueError("Hard-linked database targets are forbidden")


def validate_target_path(path, *, repo, allowed_targets=(), protected_paths=()):
    """Resolve paths and require an exact trusted allowlist entry before any open."""
    if path is None:
        raise ValueError("An explicit database path is required")
    path = Path(path)
    if not path.is_absolute():
        raise ValueError("Database path must be absolute")
    if path.drive.startswith("\\\\"):
        raise ValueError("Network and device database paths are forbidden")
    _reject_links(path)
    target = path.resolve()
    repo = Path(repo).resolve()
    if target == repo or repo in target.parents:
        raise ValueError("Database target must be outside the repository")
    for protected in protected_paths:
        protected = Path(protected).resolve()
        if target == protected or (target.exists() and protected.exists() and target.samefile(protected)):
            raise ValueError("Protected database target")
    for allowed in allowed_targets:
        if not Path(allowed).is_absolute():
            raise ValueError("Allowlist entries must be absolute")
        _reject_links(Path(allowed))
    if target not in {Path(p).resolve() for p in allowed_targets}:
        raise ValueError("Database target is not explicitly allowlisted")
    return target


def _protected(repo, include_pilot=True):
    paths = [Path(repo) / "data" / "tactiq.sqlite3", Path(repo) / "tactiq-dev.db", INTERMEDIATE_DATABASE]
    if include_pilot:
        paths.append(PILOT_DATABASE)
    return paths


def _url_path(value):
    if not value:
        raise ValueError("Explicit DATABASE_URL required")
    try:
        url = make_url(value)
    except Exception as exc:
        raise ValueError("Invalid database URL") from exc
    if url.drivername != "sqlite" or not url.database or url.query or url.username or url.host:
        raise ValueError("A plain SQLite file URL is required")
    return Path(url.database)


def external_database_url() -> str:
    """Full-season configuration is disabled until an exact target is approved."""
    target = validate_target_path(_url_path(os.environ.get("DATABASE_URL")), repo=REPO_ROOT,
                                  allowed_targets=FULL_SEASON_TARGETS,
                                  protected_paths=_protected(REPO_ROOT))
    return "sqlite:///" + target.as_posix()


def assert_pilot_target(expected: Path, repo: Path) -> Path:
    if Path(expected).resolve() != PILOT_DATABASE.resolve():
        raise ValueError("Only the fixed approved pilot database is permitted")
    return validate_target_path(_url_path(os.environ.get("DATABASE_URL")), repo=repo,
                                allowed_targets=(PILOT_DATABASE,),
                                protected_paths=_protected(repo, include_pilot=False))


def assert_intermediate_target(path=INTERMEDIATE_DATABASE):
    return validate_target_path(path, repo=REPO_ROOT, allowed_targets=INTERMEDIATE_TARGETS,
                                protected_paths=(REPO_ROOT / "data/tactiq.sqlite3",
                                                 REPO_ROOT / "tactiq-dev.db", PILOT_DATABASE))


@dataclass(frozen=True)
class IntermediateImportPermit:
    target: Path
    manifest_sha256: str


def intermediate_import_permit():
    from backend.tactiq_ingest.intermediate_scope import load_selection, MANIFEST_SHA256
    load_selection()
    return IntermediateImportPermit(assert_intermediate_target(), MANIFEST_SHA256)


@dataclass(frozen=True)
class PilotImportPermit:
    target: Path
    match_ids: tuple[int, ...]


def pilot_import_permit(manifest) -> PilotImportPermit:
    from backend.tactiq_ingest.wsl_scope import validate_selection
    kind = validate_selection(manifest.competition_id, manifest.season_id,
                              manifest.source_revision, manifest.match_ids)
    if kind != "pilot":
        raise ValueError("Only the approved pilot may use this permit")
    target = assert_pilot_target(PILOT_DATABASE, REPO_ROOT)
    return PilotImportPermit(target, tuple(manifest.match_ids))


def verify_import_target(engine, doc, permit=None):
    """Guard persistent loader calls before opening a session."""
    from backend.tactiq_ingest.source import REVISION
    from backend.tactiq_ingest.wsl_scope import PILOT_IDS
    if engine is None or engine.dialect.name != "sqlite":
        raise ValueError("SQLite engine required")
    url = engine.url
    if url.drivername != "sqlite" or url.query:
        raise ValueError("Plain SQLite engine required")
    if url.database in (None, ":memory:"):
        if permit is not None:
            raise ValueError("Pilot permit cannot target an in-memory database")
        return
    if isinstance(permit, IntermediateImportPermit):
        from backend.tactiq_ingest.intermediate_scope import load_selection, MANIFEST_SHA256
        target = assert_intermediate_target(url.database)
        if target != permit.target or permit.manifest_sha256 != MANIFEST_SHA256 or not target.is_file():
            raise ValueError("Intermediate target or manifest mismatch")
        manifest = load_selection()
        match = doc.get("match") or {}
        entry = next((r for r in manifest["matches"] if r["match_id"] == match.get("match_id")), None)
        sources = doc.get("provenance") or {}
        if (entry is None or (match.get("competition_id"), match.get("season_id")) != (37, 281)
                or set(sources) != {"competitions", "matches", "events", "lineups"}
                or any(not isinstance(s, dict) or s.get("revision") != REVISION for s in sources.values())
                or any(sources[k].get("sha256") != entry[k + "_sha256"] for k in ("events", "lineups"))):
            raise ValueError("Canonical record is outside the approved intermediate scope")
        return
    if not isinstance(permit, PilotImportPermit):
        raise ValueError("Persistent imports require a dedicated authorized runner")
    target = validate_target_path(url.database, repo=REPO_ROOT, allowed_targets=(PILOT_DATABASE,),
                                  protected_paths=_protected(REPO_ROOT, include_pilot=False))
    if target != permit.target or not target.is_file():
        raise ValueError("Pilot engine does not match the approved database")
    match = doc.get("match") or {}
    sources = doc.get("provenance") or {}
    if (set(permit.match_ids) != set(PILOT_IDS) or match.get("match_id") not in permit.match_ids
            or (match.get("competition_id"), match.get("season_id")) != (37, 281)
            or not sources or any(not isinstance(s, dict) or s.get("revision") != REVISION
                                  for s in sources.values())):
        raise ValueError("Canonical record is outside the approved pilot scope")
