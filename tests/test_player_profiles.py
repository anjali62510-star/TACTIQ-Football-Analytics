"""Player directory and profiles reconciled with the three local source snapshots."""
import unittest
from unittest.mock import patch

import test_api_real as fixtures


@unittest.skipUnless(fixtures.HAS_API, "Install requirements-api.txt")
class PlayerProfileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fixtures.RealApiTests.setUpClass()
        cls.fixture = fixtures.RealApiTests
        cls.client, cls.docs = cls.fixture.client, cls.fixture.docs

    @classmethod
    def tearDownClass(cls):
        fixtures.RealApiTests.tearDownClass()

    def get(self, path):
        response = self.client.get("/api/v1" + path)
        self.assertEqual(response.status_code, 200, response.text[:500])
        return response.json()

    def test_directory_filters_and_pagination(self):
        page = self.get("/players?limit=2")
        self.assertGreater(page["total"], 2)
        second = self.get("/players?limit=2&offset=2")
        self.assertFalse({p["player_id"] for p in page["items"]} & {p["player_id"] for p in second["items"]})
        for doc in self.docs:
            match = doc["match"]
            team = match["home_team_id"]
            query = f"/players?team_id={team}&competition_id={match['competition_id']}&season_id={match['season_id']}&limit=200"
            rows = self.get(query)["items"]
            expected = {r["player_id"] for d in self.docs if d["match"]["competition_id"] == match["competition_id"]
                        and d["match"]["season_id"] == match["season_id"] for r in d["lineups"] if r["team_id"] == team}
            self.assertEqual({p["player_id"] for p in rows}, expected)
            p = next(p for p in rows if p["name"])
            search = self.get(query + "&q=" + p["name"].split()[-1])
            self.assertIn(p["player_id"], [r["player_id"] for r in search["items"]])
            self.assertIn(team, [t["team_id"] for t in p["teams"]])
        self.assertEqual(self.get("/players?q=zzzz-no-such-player")["total"], 0)
        self.assertEqual(self.client.get("/api/v1/players?limit=0").status_code, 422)
        self.assertEqual(self.client.get("/api/v1/players/999999999").status_code, 404)

    def test_real_match_and_aggregate_reconciliation(self):
        from backend.tactiq_analytics.player import calculate_player_metrics
        from backend.tactiq_analytics.passing import calculate_passing_analytics
        ids = {r["player_id"] for d in self.docs for r in d["lineups"]}
        player_id = max(sorted(ids), key=lambda pid: sum(any(r["player_id"] == pid for r in d["lineups"]) for d in self.docs))
        profile = self.get(f"/players/{player_id}")
        history = self.get(f"/players/{player_id}/matches?limit=200")["items"]
        self.assertEqual(len(history), profile["listed_matches"])
        by_match = {r["match_id"]: r for r in history}
        self.assertEqual(len(by_match), len(history))
        for doc in self.docs:
            mid = doc["match"]["match_id"]
            if mid not in by_match:
                continue
            expected = next(p for p in calculate_player_metrics(doc, events_complete=True)["players"] if p["player_id"] == player_id)
            actual = by_match[mid]
            for key, value in expected["metrics"].items():
                self.assertEqual(actual["metrics"][key], value, (mid, key))
            for key in ("started", "substituted_on", "substituted_off", "playing_seconds"):
                self.assertEqual(actual[key], expected[key])
            passing = calculate_passing_analytics(doc, events_complete=True)
            pass_row = next((p for p in passing["players"] if p["player_id"] == player_id), None)
            self.assertEqual(actual["metrics"]["progressive_passes"], pass_row["metrics"]["progressive_passes"] if pass_row else 0)
        aggregate = self.get(f"/players/{player_id}/metrics")
        for key in ("goals", "assists", "shots", "passes_attempted", "tackles", "interceptions"):
            values = [r["metrics"][key] for r in history]
            self.assertEqual(aggregate["metrics"][key], None if None in values else sum(values))
        self.assertEqual(aggregate["participation"]["listed_matches"], len(history))
        self.assertEqual(self.get(f"/players/{player_id}/matches?limit=1&offset=1")["items"], history[1:2])

    def test_all_rosters_against_source_totals(self):
        from backend.tactiq_analytics.player import calculate_player_metrics
        expected = {3869685: (50, 6, 2, 30, 1263), 3869519: (49, 3, 1, 21, 1080), 8658: (45, 5, 2, 23, 846)}
        for doc in self.docs:
            mid = doc["match"]["match_id"]
            with self.subTest(match=mid):
                players = calculate_player_metrics(doc, events_complete=True)["players"]
                totals = (len(players), *(sum(p["metrics"].get(k, 0) for p in players)
                                           for k in ("goals", "assists", "shots", "passes_attempted")))
                self.assertEqual(totals, expected[mid])
                self.assertEqual(len({p["player_id"] for p in players}), len(players))
                pid = next(p["player_id"] for p in players if p["started"])
                match = doc["match"]
                rows = self.get(f"/players/{pid}/matches?competition_id={match['competition_id']}&season_id={match['season_id']}")["items"]
                row = next(r for r in rows if r["match_id"] == mid)
                expected_player = next(p for p in players if p["player_id"] == pid)
                for key, value in expected_player["metrics"].items():
                    self.assertEqual(row["metrics"][key], value, key)
                self.assertEqual(row["team_id"], expected_player["team_id"])

    def test_null_propagation(self):
        from backend.tactiq_api import player_service as service
        row = {"metrics": {"goals": 1, "xg": None}, "started": True, "substituted_on": False,
               "substituted_off": None, "playing_seconds": None, "warnings": []}
        with patch.object(service, "performances", return_value=[{}, {}]), patch.object(service, "performance", return_value=row):
            result = service.aggregate(None, 1)
        self.assertEqual(result["metrics"]["goals"], 2)
        self.assertIsNone(result["metrics"]["xg"])
        self.assertIsNone(result["participation"]["playing_seconds"])
        self.assertIsNone(result["metrics"]["pass_completion_pct"])


if __name__ == "__main__":
    unittest.main()
