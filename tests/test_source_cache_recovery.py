"""Source-only recovery tests. All responses and files are disposable."""
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from uuid import UUID

from backend.tactiq_ingest import source_cache as cache
from backend.tactiq_ingest.source import BASE_URL
from backend.tactiq_ingest.source_validation import SourceValidationError, parse_array, validate_pair


def source_pair(mid):
    event = {"id": str(UUID(int=mid)), "index": 1, "period": 1,
             "timestamp": "00:00:01.000", "type": {"id": 30, "name": "Pass"},
             "team": {"id": 1}, "player": {"id": mid * 10}}
    lineups = [{"team_id": 1, "lineup": [{"player_id": mid * 10, "positions": []}]},
               {"team_id": 2, "lineup": [{"player_id": mid * 10 + 1, "positions": []}]}]
    return {"events": [event], "lineups": lineups}


def catalogs():
    competitions = [{"competition_id": 37, "season_id": 281}]
    matches = [{"match_id": mid, "competition": {"competition_id": 37},
                "season": {"season_id": 281}, "home_team": {"home_team_id": 1},
                "away_team": {"away_team_id": 2}} for mid in (1, 2)]
    return competitions, matches


class Response(io.BytesIO):
    status = 200

    def __init__(self, body, url):
        super().__init__(body)
        self.url = url
        self.headers = {"Content-Length": str(len(body))}

    def geturl(self):
        return self.url


class FetchTests(unittest.TestCase):
    def test_transient_retry_and_permanent_failure(self):
        url = BASE_URL + "events/3912592.json"
        class Opener:
            def __init__(self):
                self.calls = 0
            def open(self, request, timeout):
                self.calls += 1
                if self.calls == 1:
                    raise HTTPError(url, 503, "Unavailable", {}, None)
                return Response(b"[]", url)
        with tempfile.TemporaryDirectory() as d:
            target = Path(d) / "source.part"
            opener = Opener()
            result = cache.fetch_pinned(url, "GET", target, opener=opener, sleep=lambda _: None)
            self.assertEqual(result, {"http_status": 200, "attempts": 2})
            self.assertEqual(target.read_bytes(), b"[]")
            with self.assertRaises(SourceValidationError):
                cache.fetch_pinned("https://example.com/events/1.json", "GET", target)
            with patch.object(opener, "open", side_effect=HTTPError(url, 404, "Missing", {}, None)):
                with self.assertRaises(cache.FetchError) as error:
                    cache.fetch_pinned(url, "GET", target, opener=opener, sleep=lambda _: None)
                self.assertFalse(error.exception.retryable)

    def test_invalid_json_and_structure(self):
        for raw in (b"{", b"{}", b"[]", b'[{"x":1,"x":2}]', b"[NaN]"):
            with self.subTest(raw=raw), self.assertRaises(SourceValidationError):
                parse_array(raw)
        cs, ms = catalogs()
        pair = source_pair(1)
        pair["events"].append(dict(pair["events"][0]))
        with self.assertRaises(SourceValidationError):
            validate_pair(1, cs, ms, pair["events"], pair["lineups"])
        pair = source_pair(1)
        pair["events"][0]["related_events"] = ["missing"]
        with self.assertRaises(SourceValidationError):
            validate_pair(1, cs, ms, pair["events"], pair["lineups"])


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "cache"
        cs, ms = catalogs()
        self.patches = [
            patch.object(cache, "FULL_SEASON_IDS", (1, 2)),
            patch.object(cache, "PILOT_IDS", ()),
            patch.object(cache, "KINDS_COUNT", 4),
            patch.object(cache, "MAX_WORKERS", 1),
            patch.object(cache, "load_inputs", return_value=(Path(self.temp.name), cs, ms, {})),
            patch.object(cache, "check_space", return_value={"free_bytes": 100000}),
        ]
        for p in self.patches:
            p.start()
            self.addCleanup(p.stop)
        self.calls = []
        self.fail_once = False
        self.malformed = False
        self.duplicate = False

    def fetch(self, url, method, destination):
        self.assertEqual(method, "GET")
        kind, filename = url.rsplit("/", 2)[-2:]
        mid = int(filename.split(".")[0])
        self.calls.append((mid, kind))
        if self.fail_once and (mid, kind) == (1, "lineups"):
            self.fail_once = False
            destination.write_bytes(b"partial")
            raise cache.FetchError("interrupted", retryable=True)
        pair = source_pair(mid)
        if self.duplicate and mid == 2:
            pair["events"][0]["id"] = str(UUID(int=1))
        raw = b"{" if self.malformed else json.dumps(pair[kind]).encode()
        destination.write_bytes(raw)
        return {"http_status": 200, "attempts": 1}

    def runner(self):
        return cache.SourceCache(self.root, Path(self.temp.name), Path("unused"), fetch=self.fetch)

    def test_interrupt_resume_and_offline_repeat(self):
        self.fail_once = True
        first = self.runner().run()
        self.assertEqual(first["status"], "incomplete")
        self.assertEqual(first["retryable_matches"], 1)
        self.assertTrue((self.root / "staging/1/events.json").exists())
        second = self.runner().run()
        self.assertEqual(second["status"], "passed")
        self.assertEqual(second["validated_files"], 4)
        self.assertEqual(self.calls.count((1, "events")), 1)
        self.assertTrue(list((self.root / "quarantine").iterdir()))
        before = list(self.calls)
        third = self.runner().run(verify_only=True)
        self.assertEqual(third["status"], "passed")
        self.assertEqual(third["new_downloads_this_run"], 0)
        self.assertEqual(self.calls, before)
        self.assertEqual([r["files"]["events"]["sha256"] for r in second["matches"].values()],
                         [r["files"]["events"]["sha256"] for r in third["matches"].values()])

    def test_parallel_workers_keep_separate_ledgers(self):
        with patch.object(cache, "MAX_WORKERS", 2):
            report = self.runner().run()
        self.assertEqual(report["status"], "passed")
        self.assertEqual(report["validated_files"], 4)
        self.assertEqual(len(list((self.root / "ledger").glob("*.json"))), 2)

    def test_hash_mismatch_preserves_published_file(self):
        self.assertEqual(self.runner().run()["status"], "passed")
        target = self.root / "validated/1/events.json"
        target.write_bytes(b"corrupt")
        report = self.runner().run(verify_only=True)
        self.assertEqual(report["status"], "incomplete")
        self.assertEqual(target.read_bytes(), b"corrupt")
        self.assertIn("hash mismatch", report["validation_error"])

    def test_malformed_and_duplicate_content_quarantined(self):
        self.malformed = True
        report = self.runner().run()
        self.assertEqual(report["invalid_files"], 1)
        self.assertFalse((self.root / "validated/1").exists())
        self.assertTrue(list((self.root / "quarantine").iterdir()))
        self.malformed = False
        self.duplicate = True
        report = self.runner().run()
        self.assertIn("Duplicate event ID", report["validation_error"])
        self.assertFalse((self.root / "validated/2").exists())

    def test_verify_only_never_fetches_missing_bundle(self):
        self.runner().run()
        (self.root / "validated/2").rename(self.root / "quarantine/missing-test")
        self.calls.clear()
        report = self.runner().run(verify_only=True)
        self.assertEqual(report["status"], "incomplete")
        self.assertEqual(self.calls, [])


if __name__ == "__main__":
    unittest.main()
