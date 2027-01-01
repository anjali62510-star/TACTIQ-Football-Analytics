"""Subprocess helper for a temporary on-disk SQLite import crash test."""
import json
import os
import sys
from copy import deepcopy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from sqlalchemy.orm import Session  # noqa: E402

from backend.tactiq_db import isolation  # noqa: E402
from backend.tactiq_db.isolation import IntermediateImportPermit  # noqa: E402
from backend.tactiq_db.loader import LoadError, load_match  # noqa: E402
from backend.tactiq_db.session import make_engine, session_factory  # noqa: E402
from backend.tactiq_ingest.intermediate import build_document, preflight  # noqa: E402
from backend.tactiq_ingest.intermediate_scope import MANIFEST_SHA256, load_selection  # noqa: E402
from scripts import run_wsl_intermediate as runner  # noqa: E402


def main(mode, database):
    target = Path(database).resolve()
    # Test-process-only exact allowlist. Production configuration remains fixed
    # to the single user-approved intermediate database path.
    isolation.INTERMEDIATE_TARGETS = (target,)
    runner.assert_intermediate_target = lambda path=target: isolation.assert_intermediate_target(path)
    selection = load_selection()
    context = preflight()
    docs = [build_document(row["match_id"], context)[0]
            for row in selection["matches"][:4]]
    permit = IntermediateImportPermit(target, MANIFEST_SHA256)
    engine = make_engine("sqlite:///" + target.as_posix())
    try:
        if mode == "crash":
            runner._initialize(engine)
            factory = session_factory(engine)
            original_commit = Session.commit
            commits = 0

            def abrupt_before_fourth_commit(session):
                nonlocal commits
                commits += 1
                if commits == 4:
                    # The fourth match's inserts and completion ledger row are
                    # pending in SQLite. Terminate without Python cleanup.
                    os._exit(73)
                return original_commit(session)

            Session.commit = abrupt_before_fourth_commit
            for doc in docs:
                load_match(factory, doc, permit=permit)
            raise AssertionError("Crash failpoint did not run")

        if mode in {"source-mismatch", "manifest-mismatch", "database-identity-mismatch"}:
            runner._initialize(engine)
            factory = session_factory(engine)
            if mode == "source-mismatch":
                document = deepcopy(docs[0])
                document["provenance"]["events"]["sha256"] = "0" * 64
                try:
                    load_match(factory, document, permit=permit)
                except LoadError as exc:
                    print(json.dumps({"mode": mode, "rejected": str(exc)}))
                    return 0
                raise AssertionError("Source fingerprint mismatch was accepted")

            from sqlalchemy import text
            with engine.begin() as connection:
                if mode == "manifest-mismatch":
                    connection.execute(text("UPDATE intermediate_identity SET manifest_sha256=:v"),
                                       {"v": "0" * 64})
                else:
                    connection.execute(text("UPDATE intermediate_identity SET source_revision=:v"),
                                       {"v": "0" * 40})
            try:
                runner._verify_identity(engine, tuple(row["match_id"] for row in selection["matches"]))
            except ValueError as exc:
                print(json.dumps({"mode": mode, "rejected": str(exc)}))
                return 0
            raise AssertionError("Database identity mismatch was accepted")

        factory = session_factory(engine)
        results = [load_match(factory, doc, permit=permit) for doc in docs]
        print(json.dumps({"mode": mode, "results": [
            {"match_id": row["match_id"], "status": row["status"], "counts": row["counts"]}
            for row in results]}, separators=(",", ":")))
        return 0
    finally:
        engine.dispose()


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in {
        "crash", "resume", "repeat", "source-mismatch", "manifest-mismatch",
        "database-identity-mismatch"}:
        raise SystemExit("usage: intermediate_crash_worker.py MODE DATABASE")
    raise SystemExit(main(sys.argv[1], sys.argv[2]))
