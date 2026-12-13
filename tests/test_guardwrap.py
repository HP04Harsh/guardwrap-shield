import asyncio
import json
import threading
import urllib.request
from http.server import ThreadingHTTPServer
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

import guardwrap
from guardwrap.cache import RedisSemanticCache
from guardwrap.dashboard import _DashboardHandler


@pytest.fixture(autouse=True)
def isolated_guardwrap(tmp_path, monkeypatch):
    """Reset module singletons and use isolated temp stores + mocked Qdrant/embedder."""
    monkeypatch.setenv("GUARDWRAP_STATE_FILE", str(tmp_path / "metrics.json"))
    monkeypatch.setenv("GUARDWRAP_CACHE_FILE", str(tmp_path / "cache.json"))
    monkeypatch.setenv("GUARDWRAP_QDRANT_PATH", str(tmp_path / "qdrant"))
    monkeypatch.setenv("REDIS_HOST", "127.0.0.1")
    monkeypatch.setenv("REDIS_PORT", "1")
    monkeypatch.setenv("QDRANT_HOST", "127.0.0.1")
    monkeypatch.setenv("QDRANT_PORT", "1")

    guardwrap._store_instance = None
    guardwrap._qdrant_client = None
    guardwrap._embedder = None
    guardwrap._local_cache = None

    stored_points = []

    class FakeVec(list):
        def tolist(self):
            return list(self)

    class FakeEmbedder:
        def embed(self, texts):
            text = texts[0]
            if "password" in text:
                yield FakeVec([1.0] + [0.0] * 383)
            else:
                yield FakeVec([0.0, 1.0] + [0.0] * 382)

    class FakeHit:
        def __init__(self, score, payload):
            self.score = score
            self.payload = payload

    class FakeResult:
        def __init__(self, points):
            self.points = points

    fake_qdrant = MagicMock()
    fake_qdrant.get_collection.return_value = True

    def fake_upsert(collection_name, points):
        stored_points.extend(points)

    def fake_query(collection_name, query, limit=1, with_payload=True):
        if not stored_points:
            return FakeResult([])
        best = max(stored_points, key=lambda p: sum(a * b for a, b in zip(p.vector, query)))
        score = sum(a * b for a, b in zip(best.vector, query))
        return FakeResult([FakeHit(score, best.payload)])

    fake_qdrant.upsert.side_effect = fake_upsert
    fake_qdrant.query_points.side_effect = fake_query

    guardwrap._embedder = FakeEmbedder()
    guardwrap._qdrant_client = fake_qdrant
    yield


def test_pii_redaction_counts_all_entities():
    text = "Email a@b.com, phone 9876543210, ID 123456789012 and 1234-5678-9012"
    cleaned, count = guardwrap._redact_pii(text)
    assert count == 4
    assert "[REDACTED_EMAIL]" in cleaned
    assert "[REDACTED_PHONE]" in cleaned
    assert cleaned.count("[REDACTED_ID]") == 2


def test_pii_redacts_api_keys_ssn_cards_and_masks_previews():
    text = (
        "key=sk-secret1234567890abcd ssn=123-45-6789 "
        "card=4111-2222-3333-4444 email=alice@example.com"
    )
    cleaned, findings = guardwrap.redact_pii(text)
    assert "sk-secret1234567890abcd" not in cleaned
    assert "123-45-6789" not in cleaned
    assert "4111-2222-3333-4444" not in cleaned
    assert "alice@example.com" not in cleaned
    types = {f.pii_type for f in findings}
    assert types == {"API_KEY", "SSN", "CREDIT_CARD", "EMAIL"}
    for f in findings:
        assert "secret123456" not in f.preview
        assert "alice@example.com" != f.preview


def test_shield_full_lifecycle():
    crash = False

    def fallback(prompt: str) -> str:
        return f"fallback:{prompt}"

    @guardwrap.shield(budget_usd=0.10, fallback=fallback, cost_per_call=0.05)
    def llm(prompt: str) -> str:
        if crash:
            raise RuntimeError("boom")
        return f"primary:{prompt}"

    # 1. Cache miss + PII redaction
    out1 = llm("How to reset password? alice@example.com 9876543210")
    assert "alice@example.com" not in out1
    assert "[REDACTED_EMAIL]" in out1
    assert "[REDACTED_PHONE]" in out1

    # 2. Semantic cache hit ($0 cost, saved tokens > 0)
    out2 = llm("Steps to reset password? bob@example.org 9123456789")
    assert out2 == out1

    # 3. Primary failure -> automatic fallback
    crash = True
    out3 = llm("Explain quantum computing")
    assert out3.startswith("fallback:")

    # 4. Budget exhausted -> kill switch
    with pytest.raises(guardwrap.BudgetExceededException):
        llm("Another prompt")

    metrics = guardwrap.get_metrics()
    assert metrics["total_requests"] == 4
    assert metrics["llm_calls"] == 2
    assert metrics["cache_hits"] == 1
    assert metrics["pii_blocked"] == 4
    assert metrics["used_tokens"] > 0
    assert metrics["saved_tokens"] > 0
    assert metrics["fallbacks_used"] == 1
    assert metrics["blocked_by_budget"] == 1
    assert round(metrics["spend_usd"], 4) == 0.10
    assert round(metrics["money_saved_usd"], 4) == 0.05
    assert len(metrics["leaked_events"]) == 4


def test_one_line_bare_shield_and_local_cache(monkeypatch):
    calls = 0

    @guardwrap.shield
    def ask(prompt: str) -> str:
        nonlocal calls
        calls += 1
        return f"answer:{prompt}"

    # Force zero-dependency local cache path (no Qdrant/FastEmbed)
    monkeypatch.setattr(guardwrap, "_get_qdrant", lambda: None)

    r1 = ask("What is GuardWrap semantic cache?")
    r2 = ask("What is GuardWrap semantic cache?")
    assert r1 == r2
    assert calls == 1

    m = guardwrap.get_metrics()
    assert m["cache_hits"] == 1
    assert m["saved_tokens"] > 0
    assert m["used_tokens"] > 0


def test_async_shield_and_messages_usage_extraction():
    @guardwrap.shield(budget_usd=1.0, cache_backend="local")
    async def chat_completion(*, messages):
        return SimpleNamespace(
            text=f"reply:{messages[0]['content']}",
            usage=SimpleNamespace(prompt_tokens=120, completion_tokens=30),
        )

    res = asyncio.run(
        chat_completion(messages=[{"role": "user", "content": "Email me at dev@test.io"}])
    )
    assert "[REDACTED_EMAIL]" in res.text
    m = guardwrap.get_metrics()
    assert m["prompt_tokens"] == 120
    assert m["completion_tokens"] == 30
    assert m["used_tokens"] == 150
    assert m["pii_by_type"].get("EMAIL") == 1


def test_redis_semantic_cache_roundtrip():
    class FakeRedis:
        def __init__(self):
            self.hashes = {}

        def hset(self, key, field, val):
            self.hashes.setdefault(key, {})[field] = val

        def hvals(self, key):
            return list(self.hashes.get(key, {}).values())

        def delete(self, key):
            self.hashes.pop(key, None)

    rc = RedisSemanticCache(FakeRedis())
    hit, vec = rc.lookup("How does Redis cache work?", threshold=0.80)
    assert hit is None
    rc.store("How does Redis cache work?", "Fast in-memory store", vec, response_tokens=12)

    hit2, _ = rc.lookup("How does Redis cache work?", threshold=0.80)
    assert hit2 is not None
    assert hit2.response == "Fast in-memory store"
    assert hit2.response_tokens == 12


def test_built_in_dashboard_http_endpoints():
    server = ThreadingHTTPServer(("127.0.0.1", 0), _DashboardHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/") as resp:
            html = resp.read().decode("utf-8")
            assert "Telemetry Dashboard" in html
            assert "trend-chart" in html
            assert "nav-docs" in html

        req = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/demo", data=b"", method="POST"
        )
        with urllib.request.urlopen(req) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
            assert payload["metrics"]["pii_blocked"] > 0
            assert payload["metrics"]["saved_tokens"] > 0
            assert payload["metrics"]["used_tokens"] > 0
            assert payload["metrics"]["spend_usd"] > 0
            assert len(payload["metrics"]["history"]) == 4
    finally:
        server.shutdown()
        server.server_close()
