"""Comparison API reconciled with the existing profiles and real snapshots."""
import unittest
import test_api_real as fixtures


@unittest.skipUnless(fixtures.HAS_API, "Install requirements-api.txt")
class ComparisonTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fixtures.RealApiTests.setUpClass()
        cls.client, cls.docs = fixtures.RealApiTests.client, fixtures.RealApiTests.docs

    @classmethod
    def tearDownClass(cls):
        fixtures.RealApiTests.tearDownClass()

    def get(self, path):
        response = self.client.get("/api/v1" + path)
        self.assertEqual(response.status_code, 200, response.text[:500])
        return response.json()

    def test_team_comparison(self):
        for doc in self.docs:
            m = doc["match"]
            a, b = m["home_team_id"], m["away_team_id"]
            scope = f"competition_id={m['competition_id']}&season_id={m['season_id']}"
            result = self.get(f"/comparisons?mode=team&left_id={a}&right_id={b}&{scope}")
            for side, tid in (("left", a), ("right", b)):
                entity = result[side]
                profile = self.get(f"/teams/{tid}/metrics?{scope}")
                for key, value in profile["metrics"].items():
                    self.assertEqual(entity["metrics"][key], value, (tid, key))
                self.assertEqual(entity["sample"]["matches"], profile["matches"])
                self.assertTrue(all(s["source_revision"] and s["input_fingerprint"] for s in entity["sample"]["sources"]))
                self.assertIn(m["match_id"], [s["match_id"] for s in entity["sample"]["sources"]])
                self.assertEqual(entity["coverage"]["xg"], entity["sample"]["matches"])
            self.assertEqual(result["source"], "StatsBomb Open Data")

    def test_player_comparison(self):
        for doc in self.docs:
            ids = [r["player_id"] for r in doc["lineups"]][:2]
            m = doc["match"]
            scope = f"competition_id={m['competition_id']}&season_id={m['season_id']}"
            result = self.get(f"/comparisons?mode=player&left_id={ids[0]}&right_id={ids[1]}&{scope}")
            for side, pid in zip(("left", "right"), ids):
                profile = self.get(f"/players/{pid}/metrics?{scope}")
                self.assertEqual(result[side]["metrics"], profile["metrics"])
                self.assertEqual(result[side]["context"]["appearances"], profile["participation"]["appearances"])
                self.assertEqual(result[side]["sample"]["matches"], profile["participation"]["listed_matches"])

    def test_invalid_and_empty_scopes(self):
        base = "/api/v1/comparisons?mode=team&left_id=779&right_id=771"
        for suffix in ("&date_from=2023-01-01&date_to=2022-01-01", "&competition_id=999999999",
                       "&season_id=999999999", "&sample_limit=0"):
            self.assertEqual(self.client.get(base + suffix).status_code, 422)
        self.assertEqual(self.client.get("/api/v1/comparisons?mode=team&left_id=779&right_id=779").status_code, 422)
        self.assertEqual(self.client.get("/api/v1/comparisons?mode=player&left_id=999999999&right_id=5503").status_code, 404)
        empty = self.get("/comparisons?mode=team&left_id=779&right_id=771&date_to=1900-01-01")
        self.assertEqual(empty["left"]["sample"]["matches"], 0)
        self.assertIsNone(empty["left"]["metrics"]["xg"])
        self.assertIsNone(empty["right"]["metrics"]["shots"])
        limited = self.get("/comparisons?mode=team&left_id=779&right_id=771&sample_limit=1")
        self.assertEqual(limited["left"]["sample"]["matches"], 1)
        self.assertEqual(limited["right"]["sample"]["matches"], 1)
        self.assertFalse(limited["sample_windows_differ"])

    def test_batched_snapshots(self):
        from sqlalchemy import event
        from sqlalchemy.orm import Session
        from backend.tactiq_api.analytics_service import load_snapshot, load_snapshots
        engine = fixtures.RealApiTests.engine
        statements = []
        def record(conn, cursor, statement, parameters, context, executemany):
            statements.append(statement)
        with Session(engine) as session:
            event.listen(engine, "before_cursor_execute", record)
            try:
                batch = load_snapshots(session, fixtures.MATCH_IDS)
            finally:
                event.remove(engine, "before_cursor_execute", record)
            self.assertEqual(set(batch), set(fixtures.MATCH_IDS))
            self.assertLessEqual(len(statements), 11)
            for mid in fixtures.MATCH_IDS:
                self.assertEqual(batch[mid], load_snapshot(session, mid))

    def test_different_windows_and_missing_values(self):
        from backend.tactiq_api.comparison_service import select_matches
        from backend.tactiq_api.team_service import combine
        from datetime import date
        rows = [{"date": None}, {"date": date(2022, 1, 1)}, {"date": date(2021, 1, 1)}]
        self.assertEqual(select_matches(rows, date(2022, 1, 1), None, 1), [rows[1]])
        self.assertIsNone(combine([{"side": "home", "outcome": None, "metrics": {"xg": None}}])["metrics"]["xg"])
        result = self.get("/comparisons?mode=team&left_id=779&right_id=771&sample_limit=2")
        self.assertTrue(result["sample_windows_differ"])


if __name__ == "__main__":
    unittest.main()
