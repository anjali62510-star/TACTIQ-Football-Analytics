"""Offline tests for grounded explanations and the provider boundary."""
import asyncio
import copy
import json
import importlib.util
import os
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

from backend.tactiq_explanations.contracts import ExplanationError, Selection
from backend.tactiq_explanations.evidence import (
    allowed_interpretations, build_packet, confidence, fingerprint, render, validate_selection)
from backend.tactiq_explanations.provider import AIConfig, OpenAIProvider, configured_provider
from backend.tactiq_explanations.service import RequestGuard, explain
from backend.tactiq_insights import generate

ROOT = Path(__file__).resolve().parents[1] / "data" / "processed"
CONFIG = AIConfig("openai", "test-model", 2, 6)


def selection(packet, allowed):
    rows = packet["evidence"]
    return Selection(insight_id=packet["insight_id"], evidence_indices=list(range(len(rows))),
        entity_ids=sorted({r["entity_id"] for r in rows if r["entity_id"] is not None}),
        periods=sorted({r["period"] for r in rows if r["period"] is not None}),
        zones=sorted({r["zone"] for r in rows if r["zone"] is not None}), interpretation=allowed[0])


class FakeProvider:
    name, model = "test", "test-model"

    def __init__(self):
        self.calls = 0

    async def select(self, packet, allowed):
        self.calls += 1
        return selection(packet, allowed)


class ExplanationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = ROOT / "3869685" / "canonical-v2.json"
        if not path.exists():
            raise unittest.SkipTest("Local canonical snapshot required")
        cls.doc = json.loads(path.read_text(encoding="utf-8-sig"))
        cls.source = dict(source_revision=cls.doc["provenance"]["events"]["revision"],
                          snapshot_fingerprint=cls.doc["input_fingerprint"], canonical_version=cls.doc["canonical_version"])
        cls.insights = generate(cls.doc, events_complete=True)["insights"]
        cls.insight = next(i for i in cls.insights if len(i["evidence"]) >= 2 and i["sample_size"] >= 3)
        cls.packet = build_packet(cls.doc, cls.source, cls.insight)
        if cls.packet is None:
            raise AssertionError("Expected usable real-match evidence")

    def test_packet_and_numeric_rendering(self):
        p = self.packet
        self.assertEqual(p["match_id"], 3869685)
        self.assertEqual(p["insight_id"], self.insight["insight_id"])
        self.assertEqual([r["value"] for r in p["evidence"]], [r["value"] for r in self.insight["evidence"]])
        s = validate_selection(p, allowed_interpretations(self.insight), selection(p, allowed_interpretations(self.insight)))
        result = render(p, s, "test", "test-model")
        for row in p["evidence"]:
            self.assertIn(str(row["value"]), result.evidence_explanation)
        self.assertTrue(result.limitations)
        self.assertEqual(fingerprint(p), fingerprint(copy.deepcopy(p)))

    def test_invalid_source_values_and_references(self):
        for mutate in (
            lambda i: i["evidence"][0].update(value=None),
            lambda i: i["evidence"][0].update(value=float("nan")),
            lambda i: i["evidence"][0].update(entity_id=999999999),
            lambda i: i["evidence"][0].update(period=5),
            lambda i: i["evidence"][0].update(zone="invented"),
            lambda i: i["evidence"][0].update(event_ids=["unknown"]),
            lambda i: i.update(match_id=0),
            lambda i: i.update(player_id=999999999),
        ):
            i = copy.deepcopy(self.insight)
            mutate(i)
            self.assertIsNone(build_packet(self.doc, self.source, i))
        self.assertIsNone(build_packet(self.doc, None, self.insight))
        self.assertIsNone(build_packet(self.doc, {}, self.insight))

    def test_invalid_provider_claims_rejected(self):
        p = self.packet
        allowed = allowed_interpretations(self.insight)
        valid = selection(p, allowed).model_dump()
        for changes in (
            {"insight_id": "wrong"}, {"entity_ids": [999999999]}, {"periods": [5]},
            {"zones": ["invented"]}, {"evidence_indices": [0, 0]},
            {"interpretation": "invented"}, {"numeric_claim": 999},
            {"evidence_indices": [True]},
        ):
            with self.assertRaises(ExplanationError):
                validate_selection(p, allowed, dict(valid, **changes))

    def test_incomplete_coverage_and_confidence(self):
        p = copy.deepcopy(self.packet)
        p["coverage_complete"] = False
        self.assertEqual(confidence(p), "Limited")
        i = dict(self.insight, coverage_complete=False)
        self.assertEqual(allowed_interpretations(i), ["limited_evidence"])
        p["coverage_complete"] = True
        p["sample_size"] = 2
        self.assertEqual(confidence(p), "Limited")

    def test_cache_and_failure_do_not_modify_insight(self):
        before = copy.deepcopy(self.insight)
        provider, guard = FakeProvider(), RequestGuard()
        async def run():
            a = await explain(self.doc, self.source, self.insight, provider, CONFIG, guard)
            b = await explain(self.doc, self.source, self.insight, provider, CONFIG, guard)
            self.assertEqual(a, b)
            self.assertEqual(provider.calls, 1)
            changed = dict(self.source, snapshot_fingerprint="different")
            rejected = await explain(self.doc, changed, self.insight, provider, CONFIG, guard)
            self.assertEqual(rejected.status, "insufficient_evidence")
            self.assertEqual(provider.calls, 1)
        asyncio.run(run())
        self.assertEqual(self.insight, before)

    def test_timeout_rate_limit_and_insufficient(self):
        class Slow(FakeProvider):
            async def select(self, packet, allowed):
                await asyncio.sleep(1)
        async def run():
            guard = RequestGuard()
            with self.assertRaises(ExplanationError) as err:
                await explain(self.doc, self.source, self.insight, Slow(), AIConfig("test", "test", .01, 6), guard)
            self.assertEqual(err.exception.status, 504)
            guard = RequestGuard()
            provider = FakeProvider()
            await explain(self.doc, self.source, self.insight, provider, AIConfig("test", "test", 2, 1), guard)
            other = next(i for i in self.insights if i["insight_id"] != self.insight["insight_id"]
                         and i["sample_size"] >= 3 and len(i["evidence"]) <= 24)
            with self.assertRaises(ExplanationError) as err:
                await explain(self.doc, self.source, other,
                              provider, AIConfig("test", "test", 2, 1), guard)
            self.assertEqual(err.exception.status, 429)
            response = await explain(self.doc, None, self.insight, provider, CONFIG, guard)
            self.assertEqual(response.status, "insufficient_evidence")
        asyncio.run(run())

    @unittest.skipUnless(importlib.util.find_spec("openai"), "Optional OpenAI SDK not installed")
    def test_provider_configuration_and_sdk_boundary(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(ExplanationError) as err:
                configured_provider()
            self.assertEqual(err.exception.status, 503)
        with patch.dict(os.environ, {"OPENAI_API_KEY": "test-placeholder"}):
            sdk = AsyncMock()
            sdk.__aenter__.return_value = sdk
            expected = selection(self.packet, allowed_interpretations(self.insight))
            sdk.responses.parse.return_value = SimpleNamespace(status="completed", output_parsed=expected)
            with patch("openai.AsyncOpenAI", return_value=sdk):
                result = asyncio.run(OpenAIProvider(CONFIG).select(self.packet, allowed_interpretations(self.insight)))
            self.assertEqual(result, expected)
            self.assertFalse(sdk.responses.parse.call_args.kwargs["store"])
            sdk.responses.parse.return_value = SimpleNamespace(status="incomplete", output_parsed=None)
            with patch("openai.AsyncOpenAI", return_value=sdk):
                with self.assertRaises(ExplanationError) as err:
                    asyncio.run(OpenAIProvider(CONFIG).select(self.packet, allowed_interpretations(self.insight)))
                self.assertEqual(err.exception.code, "ai_invalid_output")

    def test_api_on_demand_and_errors(self):
        from fastapi.testclient import TestClient
        from sqlalchemy import create_engine
        from sqlalchemy.orm import sessionmaker
        from sqlalchemy.pool import StaticPool
        from backend.tactiq_db.models import Base
        from backend.tactiq_db.loader import load_match
        from backend.tactiq_api.app import create_app
        engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        Base.metadata.create_all(engine)
        factory = sessionmaker(bind=engine)
        load_match(factory, self.doc)
        provider = FakeProvider()
        try:
            with TestClient(create_app(factory)) as client, patch(
                "backend.tactiq_explanations.service.configured_provider", return_value=(provider, CONFIG)
            ), patch("backend.tactiq_explanations.service.guard", RequestGuard()):
                base = "/api/v1/matches/3869685/insights"
                original = client.get(base + "?limit=200").json()
                iid = original["items"][0]["insight_id"]
                url = base + "/" + iid + "/explanation"
                self.assertEqual(provider.calls, 0)
                response = client.post(url)
                self.assertEqual(response.status_code, 200, response.text)
                self.assertEqual(response.json()["explanation"]["insight_id"], iid)
                self.assertEqual(client.post(url, json={"instructions": "ignored"}).status_code, 422)
                self.assertEqual(client.post(url + "?extra=1").status_code, 422)
                self.assertEqual(client.post(base + "/000000000000000000000000/explanation").status_code, 404)
                self.assertEqual(client.post("/api/v1/matches/999999999/insights/" + iid + "/explanation").status_code, 404)
                self.assertEqual(client.get(base + "?limit=200").json(), original)
                with patch("backend.tactiq_explanations.service.configured_provider",
                           side_effect=ExplanationError(503, "ai_unavailable", "Unavailable")):
                    self.assertEqual(client.post(url).status_code, 503)
        finally:
            engine.dispose()

    @unittest.skipUnless(importlib.util.find_spec("openai"), "Optional OpenAI SDK not installed")
    def test_sdk_error_mapping(self):
        import httpx2
        import openai
        request = httpx2.Request("POST", "https://api.openai.com/v1/responses")
        response = httpx2.Response(429, request=request)
        cases = [(openai.RateLimitError("limited", response=response, body=None), 429),
                 (openai.APITimeoutError(request), 504),
                 (openai.APIError("failed", request=request, body=None), 502)]
        with patch.dict(os.environ, {"OPENAI_API_KEY": "test-placeholder"}):
            for failure, status in cases:
                sdk = AsyncMock()
                sdk.__aenter__.return_value = sdk
                sdk.responses.parse.side_effect = failure
                with patch("openai.AsyncOpenAI", return_value=sdk):
                    with self.assertRaises(ExplanationError) as err:
                        asyncio.run(OpenAIProvider(CONFIG).select(self.packet, allowed_interpretations(self.insight)))
                self.assertEqual(err.exception.status, status)
                self.assertNotIn("test-placeholder", str(err.exception))

    def test_blank_optional_configuration_uses_defaults(self):
        with patch.dict(os.environ, {"TACTIQ_AI_PROVIDER": "", "TACTIQ_AI_TIMEOUT": "",
                                     "TACTIQ_AI_REQUESTS_PER_MINUTE": ""}):
            config = AIConfig.from_environment()
        self.assertEqual((config.provider, config.timeout, config.requests_per_minute), ("openai", 20, 6))

    def test_invalid_provider_output_is_not_published(self):
        class Invalid(FakeProvider):
            async def select(self, packet, allowed):
                return dict(selection(packet, allowed).model_dump(), insight_id="wrong")
        with self.assertRaises(ExplanationError) as err:
            asyncio.run(explain(self.doc, self.source, self.insight, Invalid(), CONFIG, RequestGuard()))
        self.assertEqual(err.exception.code, "ai_invalid_output")
