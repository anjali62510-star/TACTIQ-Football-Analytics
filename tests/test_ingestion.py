"""Small source-shaped fixtures for ingestion tests."""
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

from backend.tactiq_ingest.normalize import elapsed_ms, normalize_event
from backend.tactiq_ingest.pipeline import process_documents
from backend.tactiq_ingest.source import SourceError, read_source
from backend.tactiq_ingest.validation import validate_events, validate_lineups


def event():
    return {"id": "example-event", "index": 1, "period": 1,
            "timestamp": "00:01:02.345", "type": {"id": 30, "name": "Pass"},
            "team": {"id": 1, "name": "Team A"}, "possession": 1,
            "pass": {"length": 12.0, "end_location": [40, 30]}}


def documents():
    return {"competitions": [{"competition_id": 43, "season_id": 106}],
            "matches": [{"match_id": 7, "competition": {"competition_id": 43},
                         "season": {"season_id": 106},
                         "home_team": {"home_team_id": 1},
                         "away_team": {"away_team_id": 2}}],
            "events": [event()],
            "lineups": [{"team_id": 1, "lineup": [{"player_id": 9,
                         "positions": [{"position_id": 23, "from": "00:00",
                                        "to": "45:00", "from_period": 1, "to_period": 1}]}]},
                        {"team_id": 2, "lineup": []}]}


class IngestionTests(unittest.TestCase):
    def test_valid_optional_fields(self):
        e = event()
        self.assertFalse(validate_events([e], {1, 2}).errors)
        normalized = normalize_event(e, 7, 43, 106)
        self.assertIsNone(normalized["player_id"])
        self.assertIsNone(normalized["location"])
        self.assertNotIn("recipient", normalized["pass"])
        self.assertNotIn("outcome", normalized["pass"])
        self.assertEqual(normalized["elapsed_ms"], 62345)
        self.assertEqual(elapsed_ms("00:00:00"), 0)

    def test_shot_xg(self):
        e = event()
        e.update(type={"id": 16, "name": "Shot"}, shot={"statsbomb_xg": 0.25})
        del e["pass"]
        self.assertFalse(validate_events([e], {1, 2}).errors)
        self.assertEqual(normalize_event(e, 7, 43, 106)["shot"]["statsbomb_xg"], 0.25)
        e["shot"]["statsbomb_xg"] = 1.1
        self.assertTrue(validate_events([e], {1, 2}).errors)

    def test_coordinates_and_duplicates(self):
        e = event()
        e["location"] = [121, 20]
        self.assertTrue(validate_events([e], {1, 2}).errors)
        e["location"] = [120, 80]
        self.assertFalse(validate_events([e], {1, 2}).errors)
        self.assertTrue(validate_events([e, e], {1, 2}).errors)

    def test_malformed_json(self):
        with tempfile.TemporaryDirectory() as d, patch(
            "backend.tactiq_ingest.source.urlopen", return_value=io.BytesIO(b"{bad")
        ):
            with self.assertRaises(SourceError):
                read_source(Path(d), "events/7.json")

    def test_missing_source(self):
        with tempfile.TemporaryDirectory() as d, patch(
            "backend.tactiq_ingest.source.urlopen",
            side_effect=HTTPError("example", 404, "Not Found", None, None)
        ):
            with self.assertRaises(SourceError):
                read_source(Path(d), "events/7.json")

    @patch.dict("backend.tactiq_ingest.source.MATCHES", {7: (43, 106)})
    def test_repeat_and_changed_input(self):
        with tempfile.TemporaryDirectory() as d:
            args = (Path(d), 7, 43, 106, documents(), {"events": {"sha256": "a"}})
            self.assertEqual(process_documents(*args)["inserted"], 1)
            self.assertEqual(process_documents(*args)["skipped"], 1)
            changed = (*args[:-1], {"events": {"sha256": "b"}})
            self.assertTrue(process_documents(*changed)["errors"])
            self.assertEqual(len(list(Path(d).rglob("snapshot.json"))), 1)

    def test_lineup_positions(self):
        data = documents()["lineups"]
        self.assertFalse(validate_lineups(data, {1, 2}).errors)
        data[0]["lineup"][0]["positions"][0]["position_id"] = None
        self.assertTrue(validate_lineups(data, {1, 2}).errors)

    def test_open_position_interval_and_invalid_period(self):
        data = documents()["lineups"]
        position = data[0]["lineup"][0]["positions"][0]
        position.update(to=None, to_period=None)
        self.assertFalse(validate_lineups(data, {1, 2}).errors)
        position["from_period"] = "invalid"
        self.assertTrue(validate_lineups(data, {1, 2}).errors)

    def test_invalid_team_reference(self):
        e = event()
        e["team"] = {"id": []}
        self.assertTrue(validate_events([e], {1, 2}).errors)

    @patch.dict("backend.tactiq_ingest.source.MATCHES", {7: (43, 106)})
    def test_missing_match_reference(self):
        data = documents()
        data["matches"] = []
        with tempfile.TemporaryDirectory() as d:
            result = process_documents(Path(d), 7, 43, 106, data, {})
            self.assertTrue(result["errors"])
            self.assertFalse(list(Path(d).rglob("snapshot.json")))


if __name__ == "__main__":
    unittest.main()
