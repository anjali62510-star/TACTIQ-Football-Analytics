"""Canonical projection tests using small StatsBomb-shaped records."""
import json
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from backend.tactiq_ingest.canonical import export_match, project
from backend.tactiq_ingest.normalize import normalize_event


def sample():
    base = {"index": 1, "period": 1, "timestamp": "00:01:02.345",
            "team": {"id": 1, "name": "A"}, "player": {"id": 10},
            "possession": 2, "possession_team": {"id": 1}, "location": [12, 34]}
    events = [
        base | {"id": "pass-id", "type": {"id": 30, "name": "Pass"},
                "pass": {"recipient": {"id": 11}, "end_location": [50, 40],
                         "assisted_shot_id": "shot-id", "length": 38}},
        base | {"id": "shot-id", "index": 2, "type": {"id": 16, "name": "Shot"},
                "shot": {"statsbomb_xg": 0.2, "key_pass_id": "pass-id",
                         "end_location": [120, 40, 1]}},
        base | {"id": "sub-id", "index": 3, "type": {"id": 19, "name": "Substitution"},
                "substitution": {"replacement": {"id": 11}, "outcome": {"id": 1}}},
        {"id": "start-id", "index": 4, "period": 1, "timestamp": "00:00:00",
         "team": {"id": 2}, "type": {"id": 18, "name": "Half Start"}},
    ]
    snapshot = {
        "match_id": 7, "competition_id": 43, "season_id": 106,
        "normalization_version": "1", "fingerprint": "fixture",
        "provenance": {"events": {"sha256": "fixture"}},
        "events": [normalize_event(e, 7, 43, 106) for e in events],
        "lineups": [{"team_id": 1, "team_name": "A", "players": [
            {"player_id": 10, "player_name": "One", "positions": [
                {"position_id": 3, "from": "00:00", "from_period": 1,
                 "to": None, "to_period": None}]},
            {"player_id": 11, "player_name": "Two", "positions": []}]},
            {"team_id": 2, "team_name": "B", "players": []}],
    }
    match = {"match_id": 7, "home_team": {"home_team_id": 1},
             "away_team": {"away_team_id": 2}}
    competition = {"competition_id": 43, "season_id": 106, "competition_name": "World Cup", "season_name": "2022"}
    return snapshot, match, competition


class CanonicalTests(unittest.TestCase):
    def test_entities_and_specializations(self):
        snapshot, match, competition = sample()
        before = deepcopy(snapshot)
        result = project(snapshot, match, competition)
        self.assertEqual(snapshot, before)
        self.assertEqual(result["events"][0]["event_id"], "pass-id")
        self.assertEqual(result["events"][0]["elapsed_ms"], 62345)
        self.assertEqual(result["events"][0]["location"], [12, 34])
        self.assertNotIn("pass", result["events"][0]["attributes"])
        self.assertEqual(result["passes"][0]["recipient_id"], 11)
        self.assertEqual(result["shots"][0]["xg"], 0.2)
        self.assertEqual(result["shots"][0]["end_location"], [120, 40, 1])
        self.assertEqual({x["kind"] for x in result["event_links"]},
                         {"assisted_shot", "key_pass"})
        self.assertEqual(result["substitutions"][0]["replacement_player_id"], 11)
        self.assertIsNone(result["position_intervals"][0]["to"])
        self.assertIsNone(result["events"][3]["player_id"])
        self.assertIsNone(result["events"][3]["location"])

    def test_invalid_relationships(self):
        for field, value in [("player_id", 999), ("team_id", 999),
                             ("possession_team_id", 999)]:
            snapshot, match, competition = sample()
            snapshot["events"][0][field] = value
            with self.assertRaises(ValueError):
                project(snapshot, match, competition)
        snapshot, match, competition = sample()
        snapshot["events"][0]["pass"]["recipient"]["id"] = 999
        with self.assertRaises(ValueError):
            project(snapshot, match, competition)

    def test_unresolved_links_reported(self):
        snapshot, match, competition = sample()
        snapshot["events"][0]["pass"]["assisted_shot_id"] = "missing"
        self.assertEqual(len(project(snapshot, match, competition)["warnings"]), 1)

    def test_export_repeat_preserves_day_four_snapshot(self):
        snapshot, match, competition = sample()
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            directory = root / "processed" / "7"
            directory.mkdir(parents=True)
            original = json.dumps(snapshot)
            (directory / "snapshot.json").write_text(original, encoding="utf-8")
            def source(root, path):
                return ([match] if path.startswith("matches/") else [competition]), {}
            with patch("backend.tactiq_ingest.canonical.ingest_match", return_value={"errors": []}), \
                 patch("backend.tactiq_ingest.canonical.read_source", side_effect=source), \
                 patch.dict("backend.tactiq_ingest.canonical.MATCHES", {7: (43, 106)}):
                self.assertEqual(export_match(root, 7)["status"], "created")
                self.assertEqual(export_match(root, 7)["status"], "skipped")
            self.assertEqual((directory / "snapshot.json").read_text(encoding="utf-8"), original)


if __name__ == "__main__":
    unittest.main()
