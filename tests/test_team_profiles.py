"""Reconcile team profiles with existing match analytics and source scores."""
import unittest
import test_api_real as fixtures


@unittest.skipUnless(fixtures.HAS_API, "Install requirements-api.txt")
class TeamProfileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fixtures.RealApiTests.setUpClass()
        cls.client, cls.docs = fixtures.RealApiTests.client, fixtures.RealApiTests.docs

    @classmethod
    def tearDownClass(cls):
        fixtures.RealApiTests.tearDownClass()

    def get(self, path):
        r = self.client.get("/api/v1" + path)
        self.assertEqual(r.status_code, 200, r.text[:500])
        return r.json()

    def test_directory_filters(self):
        page = self.get("/teams?limit=1")
        self.assertGreater(page["total"], 1)
        self.assertNotEqual(page["items"][0]["team_id"], self.get("/teams?limit=1&offset=1")["items"][0]["team_id"])
        for doc in self.docs:
            m = doc["match"]
            tid = m["home_team_id"]
            name = next(t["name"] for t in doc["teams"] if t["team_id"] == tid)
            rows = self.get(f"/teams?q={name}&competition_id={m['competition_id']}&season_id={m['season_id']}")["items"]
            self.assertIn(tid, [r["team_id"] for r in rows])
        self.assertEqual(self.get("/teams?q=zzzz-no-team")["total"], 0)
        self.assertEqual(self.client.get("/api/v1/teams/999999999").status_code, 404)
        self.assertEqual(self.client.get("/api/v1/teams?limit=0").status_code, 422)

    def test_match_metrics_and_aggregation(self):
        from backend.tactiq_analytics.team import calculate_team_metrics
        from backend.tactiq_analytics.passing import calculate_passing_analytics
        from backend.tactiq_analytics.player import calculate_player_metrics
        by_team = {}
        for doc in self.docs:
            m = doc["match"]
            expected = calculate_team_metrics(doc, events_complete=True)["teams"]
            passing = {p["team_id"]: p for p in calculate_passing_analytics(doc, events_complete=True)["teams"]}
            players = calculate_player_metrics(doc, events_complete=True)
            for i, team in enumerate(expected):
                tid = team["team_id"]
                with self.subTest(match=m["match_id"], team=tid):
                    history = self.get(f"/teams/{tid}/matches?limit=200")["items"]
                    row = next(r for r in history if r["match_id"] == m["match_id"])
                    self.assertEqual(row["side"], "home" if i == 0 else "away")
                    self.assertEqual(row["outcome"], team["outcome"])
                    for k in ("goals_scored", "goals_conceded", "shots", "shots_on_target", "xg", "non_penalty_xg",
                              "passes_attempted", "completed_passes", "incomplete_passes"):
                        self.assertEqual(row["metrics"][k], team[k], k)
                    for k in ("key_passes", "progressive_passes", "progressive_evaluable"):
                        self.assertEqual(row["metrics"][k], passing[tid]["metrics"][k], k)
                    for k in ("tackles", "interceptions", "recoveries", "clearances", "blocks", "fouls_committed", "yellow_cards", "red_cards"):
                        buckets = [p["metrics"][k] for p in players["players"] + players["unattributed"] if p["team_id"] == tid]
                        self.assertEqual(row["metrics"][k], sum(buckets), k)
                    by_team.setdefault(tid, {})[m["match_id"]] = row
        for tid, records in by_team.items():
            agg = self.get(f"/teams/{tid}/metrics")
            rows = list(records.values())
            self.assertEqual(agg["matches"], len(rows))
            self.assertEqual(agg["home_matches"] + agg["away_matches"], len(rows))
            for k in ("goals_scored", "goals_conceded", "shots", "passes_attempted", "xg"):
                self.assertAlmostEqual(agg["metrics"][k], sum(r["metrics"][k] for r in rows))
            for side in ("home", "away"):
                filtered = self.get(f"/teams/{tid}/matches?side={side}&sort=oldest&limit=1")
                self.assertEqual(filtered["total"], sum(r["side"] == side for r in rows))
                self.assertTrue(all(r["side"] == side for r in filtered["items"]))
            for outcome in ("win", "draw", "loss"):
                self.assertEqual(self.get(f"/teams/{tid}/matches?outcome={outcome}")["total"],
                                 sum(r["outcome"] == outcome for r in rows))

    def test_missing_values_and_score(self):
        from backend.tactiq_api.team_service import combine, result
        row = {"side": "home", "outcome": None, "metrics": {"xg": None}}
        agg = combine([row])
        self.assertIsNone(agg["metrics"]["xg"])
        self.assertIsNone(agg["wins"])
        self.assertIsNone(result({"home_score": None, "away_score": 1}, 1))
        self.assertEqual(result({"home_team_id": 1, "home_score": 3, "away_score": 3}, 1), "draw")


if __name__ == "__main__":
    unittest.main()
