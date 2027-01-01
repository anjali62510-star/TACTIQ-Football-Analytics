import unittest
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.tactiq_db.isolation import (
    INTERMEDIATE_DATABASE, IntermediateImportPermit, assert_intermediate_target,
)
from backend.tactiq_db.loader import LoadError, load_match
from backend.tactiq_db.models import Base
from backend.tactiq_ingest.intermediate import build_document, preflight
from backend.tactiq_ingest.intermediate_scope import MANIFEST_SHA256, load_selection, select_fixtures


class IntermediateScopeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.context = preflight()
        cls.selection = cls.context[0]

    def test_frozen_selection_covers_all_teams_balanced_and_varied(self):
        matches = self.context[3]
        ids = select_fixtures(matches)
        self.assertEqual(ids, tuple(row["match_id"] for row in self.selection["matches"]))
        selected = [m for m in matches if m["match_id"] in set(ids)]
        home, away = Counter(), Counter()
        opponents = Counter()
        for match in selected:
            h = match["home_team"]["home_team_id"]
            a = match["away_team"]["away_team_id"]
            home[h] += 1
            away[a] += 1
            opponents[tuple(sorted((h, a)))] += 1
        teams = {m["home_team"]["home_team_id"] for m in matches}
        self.assertEqual(len(ids), 36)
        self.assertEqual(set(home), teams)
        self.assertEqual(set(away), teams)
        self.assertTrue(all(home[t] == away[t] == 3 for t in teams))
        self.assertTrue(all(v == 1 for v in opponents.values()))
        self.assertEqual(len(opponents), 36)

    def test_pinned_catalog_and_all_264_source_fingerprints_validate(self):
        selection, report, *_ = self.context
        self.assertEqual(len(report["matches"]), 132)
        self.assertEqual(len(selection["matches"]), 36)
        self.assertEqual(load_selection(), selection)

    def test_canonical_projection_reconciles_each_selected_fixture(self):
        for row in self.selection["matches"]:
            doc, expected, warnings = build_document(row["match_id"], self.context)
            self.assertEqual(doc["match"]["match_id"], row["match_id"])
            self.assertEqual(len(doc["events"]), expected["events"])
            self.assertEqual(len(doc["passes"]), expected["passes"])
            self.assertEqual(len(doc["shots"]), expected["shots"])
            self.assertEqual(len(doc["lineups"]), expected["lineups"])
            self.assertEqual(len(doc["position_intervals"]), expected["position_intervals"])
            self.assertFalse(warnings)

    def test_exact_external_allowlist_and_unapproved_target_rejection(self):
        self.assertEqual(assert_intermediate_target(), INTERMEDIATE_DATABASE.resolve())
        with TemporaryDirectory() as directory:
            other = Path(directory) / "unexpected.sqlite3"
            with self.assertRaises(ValueError):
                from backend.tactiq_db.isolation import validate_target_path
                validate_target_path(other, repo=Path(__file__).resolve().parents[1],
                                     allowed_targets=(INTERMEDIATE_DATABASE,))

    def test_persistent_loader_cannot_use_intermediate_permit_on_other_database(self):
        entry = self.selection["matches"][0]
        doc, _, _ = build_document(entry["match_id"], self.context)
        permit = IntermediateImportPermit(INTERMEDIATE_DATABASE, MANIFEST_SHA256)
        with TemporaryDirectory() as directory:
            engine = create_engine("sqlite:///" + str(Path(directory) / "disposable.sqlite3"))
            factory = sessionmaker(bind=engine)
            try:
                with self.assertRaises(LoadError):
                    load_match(factory, doc, permit=permit)
            finally:
                engine.dispose()

    def test_partial_match_set_resumes_from_committed_ledger(self):
        engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(engine)
        first_factory = sessionmaker(bind=engine, expire_on_commit=False)
        selected = self.selection["matches"][:4]
        docs = [build_document(row["match_id"], self.context)[0] for row in selected]
        try:
            initial = [load_match(first_factory, doc) for doc in docs[:3]]
            self.assertTrue(all(result["status"] == "imported" for result in initial))
            # A fresh session factory verifies committed per-match rows and
            # ingestion-run ledger state remain available to a resumer.
            resumed_factory = sessionmaker(bind=engine, expire_on_commit=False)
            resumed = load_match(resumed_factory, docs[3])
            self.assertEqual(resumed["status"], "imported")
            repeated = [load_match(resumed_factory, doc) for doc in docs]
            self.assertTrue(all(result["status"] == "existing" for result in repeated))
            with resumed_factory() as session:
                runs = session.execute(Base.metadata.tables["ingestion_runs"].select()).mappings().all()
                self.assertEqual({row["match_id"] for row in runs},
                                 {row["match_id"] for row in selected})
        finally:
            engine.dispose()


if __name__ == "__main__":
    unittest.main()
