"""Тесты кэша, HTTP-слоя (ретраи, fallback на stale) и релевантности."""
import time

import pytest

from arxiv_mcp import cache, config, http, relevance


# ---------------- кэш ----------------

def test_cache_roundtrip(clean_cache):
    cache.put("ns", {"q": 1}, {"answer": 42})
    got = cache.get("ns", {"q": 1}, ttl=60)
    assert got == ({"answer": 42}, "fresh")


def test_cache_miss(clean_cache):
    assert cache.get("ns", {"q": "absent"}, ttl=60) is None


def test_cache_stale(clean_cache, monkeypatch):
    cache.put("ns", {"q": 2}, "old")
    p = cache.path_for("ns", {"q": 2})
    rec = __import__("json").loads(p.read_text())
    rec["ts"] = time.time() - 10_000
    p.write_text(__import__("json").dumps(rec))
    assert cache.get("ns", {"q": 2}, ttl=60) == ("old", "stale")
    assert cache.get("ns", {"q": 2}, ttl=60, allow_stale=False) is None


def test_cache_key_is_stable_and_order_independent(clean_cache):
    a = cache.path_for("ns", {"x": 1, "y": 2})
    b = cache.path_for("ns", {"y": 2, "x": 1})
    assert a == b


def test_cache_stats(clean_cache):
    cache.put("ns", {"k": 1}, "v")
    st = cache.stats()
    assert st["entries"] >= 1 and st["bytes"] > 0


# ---------------- HTTP ----------------

def test_fetch_retries_then_succeeds(monkeypatch, clean_cache):
    attempts = {"n": 0}

    def flaky(url, timeout):
        attempts["n"] += 1
        if attempts["n"] < 2:
            raise OSError("connection reset")
        return b'{"ok": true}'

    monkeypatch.setattr(http, "_raw_get", flaky)
    f = http.fetch("https://example.org/x", {"a": 1}, namespace="t", ttl=60)
    assert f.ok and f.source == "network" and f.attempts == 2
    assert f.data == {"ok": True}


def test_fetch_falls_back_to_stale_cache(monkeypatch, clean_cache):
    cache.put("t", {"url": "https://example.org/y", "params": {}}, {"cached": 1})
    p = cache.path_for("t", {"url": "https://example.org/y", "params": {}})
    rec = __import__("json").loads(p.read_text())
    rec["ts"] = time.time() - 10_000
    p.write_text(__import__("json").dumps(rec))

    def dead(url, timeout):
        raise OSError("network is unreachable")

    monkeypatch.setattr(http, "_raw_get", dead)
    f = http.fetch("https://example.org/y", {}, namespace="t", ttl=60)
    assert f.ok and f.source == "stale-cache"
    assert f.data == {"cached": 1}
    assert "unreachable" in f.error


def test_fetch_error_without_cache(monkeypatch, clean_cache):
    def dead(url, timeout):
        raise OSError("boom")

    monkeypatch.setattr(http, "_raw_get", dead)
    f = http.fetch("https://example.org/z", {}, namespace="t", ttl=60)
    assert not f.ok and f.source == "error" and "boom" in f.error


def test_fetch_does_not_retry_404(monkeypatch, clean_cache):
    import urllib.error

    calls = {"n": 0}

    def not_found(url, timeout):
        calls["n"] += 1
        raise urllib.error.HTTPError(url, 404, "Not Found", {}, None)

    monkeypatch.setattr(http, "_raw_get", not_found)
    f = http.fetch("https://example.org/404", {}, namespace="t", ttl=60, retries=3)
    assert not f.ok and calls["n"] == 1


def test_journal_appends_jsonl(tmp_path, monkeypatch):
    j = tmp_path / "calls.jsonl"
    monkeypatch.setattr(config, "JOURNAL", j)
    http.journal({"tool": "a", "ok": True})
    http.journal({"tool": "b", "ok": False})
    lines = j.read_text().strip().splitlines()
    assert len(lines) == 2
    assert '"tool": "a"' in lines[0]


# ---------------- релевантность ----------------

def test_cosine_ranks_relevant_first():
    docs = ["graph neural networks for link prediction",
            "protein folding with transformers",
            "link prediction in knowledge graphs"]
    scores = relevance.cosine_scores("link prediction graph", docs)
    assert scores[0] > scores[1]
    assert scores[2] > scores[1]


def test_rank_returns_indices_sorted():
    docs = ["graph neural network", "quantum chromodynamics", "graph network"]
    order = relevance.rank("graph network", docs)
    assert order[0][0] == 2, "документ без лишних терминов должен быть первым"
    assert order[-1][0] == 1
    assert [s for _, s in order] == sorted([s for _, s in order], reverse=True)


def test_cosine_empty_inputs():
    assert relevance.cosine_scores("q", []) == []
    assert relevance.cosine_scores("", ["doc"]) == [0.0]


def test_tokenize_drops_stopwords():
    toks = relevance.tokenize("The graph of neural networks")
    assert "the" not in toks and "of" not in toks
    assert "graph" in toks and "networks" in toks
