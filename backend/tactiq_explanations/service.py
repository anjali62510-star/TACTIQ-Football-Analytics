"""On-demand explanations with bounded, evidence-keyed in-memory reuse."""
import asyncio
import threading
import time
from collections import OrderedDict, deque

from .contracts import ExplanationError, ExplanationResponse
from .evidence import build_packet, fingerprint, allowed_interpretations, validate_selection, render
from .provider import configured_provider


class RequestGuard:
    def __init__(self, ttl=300, capacity=128, clock=time.monotonic):
        self.ttl, self.capacity, self.clock = ttl, capacity, clock
        self.lock = threading.Lock()
        self.cache = OrderedDict()
        self.calls = deque()
        self.inflight = set()

    def acquire(self, key, rate):
        now = self.clock()
        with self.lock:
            entry = self.cache.get(key)
            if entry and now - entry[0] < self.ttl:
                self.cache.move_to_end(key)
                return entry[1]
            self.cache.pop(key, None)
            while self.calls and now - self.calls[0] >= 60:
                self.calls.popleft()
            if key in self.inflight or len(self.calls) >= rate:
                raise ExplanationError(429, "ai_throttled", "AI request limit reached. Try again later.")
            self.calls.append(now)
            self.inflight.add(key)
        return None

    def finish(self, key, result=None):
        with self.lock:
            self.inflight.discard(key)
            if result is not None:
                self.cache[key] = (self.clock(), result)
                self.cache.move_to_end(key)
                while len(self.cache) > self.capacity:
                    self.cache.popitem(last=False)


guard = RequestGuard()


async def explain(snapshot, source, insight, provider=None, config=None, request_guard=None):
    packet = build_packet(snapshot, source, insight)
    if packet is None:
        return ExplanationResponse(status="insufficient_evidence", explanation=None,
            message="The evidence is insufficient for an explanation.", evidence_fingerprint="")
    digest = fingerprint(packet)
    if provider is None:
        provider, config = configured_provider()
    request_guard = request_guard or guard
    key = (digest, provider.name, provider.model)
    cached = request_guard.acquire(key, config.requests_per_minute)
    if cached is not None:
        return cached
    result = None
    try:
        allowed = allowed_interpretations(insight)
        try:
            selection = await asyncio.wait_for(provider.select(packet, allowed), timeout=config.timeout)
        except TimeoutError:
            raise ExplanationError(504, "ai_timeout", "AI explanation timed out. Try again later.") from None
        except ExplanationError:
            raise
        except Exception:
            raise ExplanationError(502, "ai_provider_error", "AI provider could not complete the request.") from None
        selection = validate_selection(packet, allowed, selection)
        explanation = render(packet, selection, provider.name, provider.model)
        result = ExplanationResponse(status="generated", explanation=explanation, message=None,
                                     evidence_fingerprint=digest)
        return result
    finally:
        request_guard.finish(key, result)
