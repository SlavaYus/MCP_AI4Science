"""Тесты MCP-сервера: регистрация инструментов, формат ответа, журнал вызовов."""
import json

import pytest

from arxiv_mcp import config, server


def _tool_names():
    """Имена зарегистрированных инструментов (совместимо с mcp 1.22 и 1.30)."""
    tm = getattr(server.mcp, "_tool_manager", None)
    if tm is not None and hasattr(tm, "list_tools"):
        return {t.name for t in tm.list_tools()}
    import asyncio

    tools = asyncio.run(server.mcp.list_tools())
    return {t.name for t in tools}


def test_all_tools_registered():
    names = _tool_names()
    assert {"search_papers", "get_paper", "get_references",
            "get_citations", "get_paper_text", "arxiv_health"} <= names


def test_tool_descriptions_are_self_sufficient():
    """Модель вызывает инструмент по описанию — оно должно быть содержательным."""
    tm = server.mcp._tool_manager
    for t in tm.list_tools():
        desc = (t.description or "").strip()
        assert len(desc) > 80, f"{t.name}: описание слишком короткое"
        assert "Use this when" in desc, f"{t.name}: нет подсказки когда вызывать"


def test_search_papers_formats_markdown(monkeypatch):
    monkeypatch.setattr(server.service, "search_papers", lambda *a, **k: {
        "ok": True, "source": "network", "notes": ["n1"],
        "data": {"sort": "cited", "items": [
            {"title": "Paper A", "published": "2020-01-01T00:00:00Z",
             "cited_by_count": 10, "authors": ["X", "Y"], "arxiv_id": "2001.00001",
             "relevance": 0.5}]}})
    out = server.search_papers("kw", sort="cited", limit=5)
    assert "самые цитируемые" in out
    assert "Paper A" in out and "цитирований: 10" in out
    assert "arxiv.org/abs/2001.00001" in out


def test_search_papers_error_is_text(monkeypatch):
    monkeypatch.setattr(server.service, "search_papers",
                        lambda *a, **k: {"ok": False, "error": "arXiv: timeout", "data": None})
    out = server.search_papers("kw")
    assert out.startswith("ERROR") and "timeout" in out


def test_get_paper_formats_abstract(monkeypatch):
    monkeypatch.setattr(server.service, "get_paper", lambda t: {
        "ok": True, "source": "arxiv+openalex", "notes": [],
        "data": {"title": "T", "abstract": "The abstract text", "authors": ["A"],
                 "published": "2017-06-12T00:00:00Z", "arxiv_id": "1706.03762",
                 "cited_by_count": 5}})
    out = server.get_paper("T")
    assert "# T" in out and "The abstract text" in out and "Цитирований: 5" in out


def test_get_paper_text_formats_block(monkeypatch):
    monkeypatch.setattr(server.service, "get_paper_text", lambda t, max_chars=6000: {
        "ok": True, "source": "network", "notes": [],
        "data": {"title": "T", "arxiv_id": "1706.03762", "pages": 15,
                 "chars": 11, "text": "hello world"}})
    out = server.get_paper_text("T")
    assert "```text" in out and "hello world" in out and "ar5iv" not in out


def test_every_call_is_journaled(monkeypatch, tmp_path):
    j = tmp_path / "calls.jsonl"
    monkeypatch.setattr(config, "JOURNAL", j)
    monkeypatch.setattr(server.service, "get_citations", lambda *a, **k: {
        "ok": True, "source": "network", "notes": [],
        "data": {"sort": "new", "source_paper": "S", "total": 1, "items": []}})
    server.get_citations("S", sort="new", limit=5)
    rec = json.loads(j.read_text().strip().splitlines()[-1])
    assert rec["tool"] == "get_citations"
    assert rec["args"] == {"title": "S", "sort": "new", "limit": 5}
    assert rec["ok"] is True
    assert "ts" in rec and "elapsed_ms" in rec


def test_exception_inside_service_does_not_crash_tool(monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("unexpected")

    monkeypatch.setattr(server.service, "search_papers", boom)
    out = server.search_papers("kw")
    assert out.startswith("ERROR") and "unexpected" in out


def test_health_reports_backends(monkeypatch):
    from arxiv_mcp.http import Fetch

    monkeypatch.setattr("arxiv_mcp.http.fetch",
                        lambda *a, **k: Fetch(data={}, source="cache"))
    out = server.arxiv_health()
    assert "arxiv:" in out and "openalex:" in out and "журнал:" in out
