"""Тесты бизнес-логики: ранжирование, режимы сортировки, деградация без сети."""
import pytest

from arxiv_mcp import arxiv_api, openalex, service
from arxiv_mcp.http import Fetch


def _paper(aid, title, published, abstract="abstract"):
    return arxiv_api.Paper(arxiv_id=aid, title=title, abstract=abstract,
                           published=published, authors=["A"], pdf_url="", abs_url="")


@pytest.fixture()
def three_papers(monkeypatch):
    papers = [
        _paper("1111.0001", "Old but famous", "2015-01-01T00:00:00Z"),
        _paper("2222.0002", "Middle", "2019-01-01T00:00:00Z"),
        _paper("3333.0003", "Brand new", "2024-01-01T00:00:00Z"),
    ]
    monkeypatch.setattr(arxiv_api, "search",
                        lambda *a, **k: Fetch(data=papers, source="network"))
    monkeypatch.setattr(service, "_enrich_with_citations",
                        lambda ps: ({"1111.0001": 900, "2222.0002": 50, "3333.0003": 1}, ""))
    return papers


def test_normalize_sort():
    assert service.normalize_sort("cited") == "cited"
    assert service.normalize_sort("MOST_CITED") == "cited"
    assert service.normalize_sort("new") == "new"
    assert service.normalize_sort(None) == "cited"
    with pytest.raises(ValueError):
        service.normalize_sort("random")


def test_search_sorted_by_citations(three_papers):
    r = service.search_papers("anything", sort="cited", limit=3)
    assert r["ok"]
    assert [i["arxiv_id"] for i in r["data"]["items"]] == ["1111.0001", "2222.0002", "3333.0003"]
    assert r["data"]["items"][0]["cited_by_count"] == 900


def test_search_sorted_by_date(three_papers):
    r = service.search_papers("anything", sort="new", limit=3)
    assert [i["arxiv_id"] for i in r["data"]["items"]] == ["3333.0003", "2222.0002", "1111.0001"]


def test_search_respects_limit(three_papers):
    r = service.search_papers("anything", sort="cited", limit=2)
    assert len(r["data"]["items"]) == 2


def test_search_arxiv_failure(monkeypatch):
    monkeypatch.setattr(arxiv_api, "search",
                        lambda *a, **k: Fetch(data=None, source="error", error="timeout"))
    r = service.search_papers("x")
    assert not r["ok"] and "timeout" in r["error"]


def test_search_empty_result(monkeypatch):
    monkeypatch.setattr(arxiv_api, "search", lambda *a, **k: Fetch(data=[], source="network"))
    r = service.search_papers("x")
    assert not r["ok"] and "ничего не найдено" in r["error"]


def test_search_survives_openalex_outage(three_papers, monkeypatch):
    monkeypatch.setattr(service, "_enrich_with_citations",
                        lambda ps: ({}, "OpenAlex недоступен (timeout)"))
    r = service.search_papers("anything", sort="cited", limit=3)
    assert r["ok"], "падение OpenAlex не должно ломать поиск по arXiv"
    assert any("OpenAlex" in n for n in r["notes"])
    assert all(i["cited_by_count"] is None for i in r["data"]["items"])


def test_get_paper_merges_sources(monkeypatch):
    paper = _paper("1706.03762", "Attention Is All You Need", "2017-06-12T00:00:00Z", "abs")
    work = openalex.Work(openalex_id="W2626778328", title="Attention Is All You Need",
                         cited_by_count=128030, year=2017, referenced_works=["W1", "W2"])
    monkeypatch.setattr(service, "resolve_paper", lambda t: (paper, work, ["note"]))
    r = service.get_paper("Attention Is All You Need")
    assert r["ok"]
    assert r["data"]["arxiv_id"] == "1706.03762"
    assert r["data"]["cited_by_count"] == 128030
    assert r["data"]["references_count"] == 2
    assert r["data"]["abstract"] == "abs"


def test_get_paper_not_found(monkeypatch):
    monkeypatch.setattr(service, "resolve_paper", lambda t: (None, None, []))
    r = service.get_paper("nonexistent")
    assert not r["ok"] and "не найдена" in r["error"]


def test_get_citations_without_openalex(monkeypatch):
    monkeypatch.setattr(service, "resolve_paper", lambda t: (None, None, ["нет"]))
    r = service.get_citations("x")
    assert not r["ok"] and "граф цитирований" in r["error"]


def test_get_references_passes_sort(monkeypatch):
    work = openalex.Work(openalex_id="W1", title="src", referenced_works=["W2"])
    monkeypatch.setattr(service, "resolve_paper", lambda t: (None, work, []))
    seen = {}

    def fake_refs(w, sort, limit):
        seen["sort"] = sort
        return Fetch(data={"works": [openalex.Work(openalex_id="W2", title="ref")],
                           "total": 1}, source="network")

    monkeypatch.setattr(openalex, "references_of", fake_refs)
    r = service.get_references("src", sort="new", limit=5)
    assert r["ok"] and seen["sort"] == "new"
    assert r["data"]["items"][0]["openalex_id"] == "W2"


def test_get_paper_text_prefers_html(monkeypatch):
    paper = _paper("1706.03762", "Attention", "2017-01-01T00:00:00Z")
    monkeypatch.setattr(service, "resolve_paper", lambda t: (paper, None, []))
    monkeypatch.setattr(arxiv_api, "fetch_fulltext_html",
                        lambda aid: Fetch(data="full text " * 100, source="network"))
    r = service.get_paper_text("Attention", max_chars=50)
    assert r["ok"] and r["data"]["source_kind"] == "html"
    assert len(r["data"]["text"]) == 50


def test_get_paper_text_degrades_to_abstract(monkeypatch):
    paper = _paper("1706.03762", "Attention", "2017-01-01T00:00:00Z", "the abstract")
    monkeypatch.setattr(service, "resolve_paper", lambda t: (paper, None, []))
    monkeypatch.setattr(arxiv_api, "fetch_fulltext_html",
                        lambda aid: Fetch(data=None, source="error", error="blocked"))
    monkeypatch.setattr(arxiv_api, "download_pdf",
                        lambda aid: Fetch(data=None, source="error", error="blocked"))
    r = service.get_paper_text("Attention")
    assert r["ok"], "при недоступности текста инструмент отдаёт абстракт, а не ошибку"
    assert r["data"]["source_kind"] == "abstract"
    assert r["data"]["text"] == "the abstract"


def test_arxiv_doi_strips_version():
    assert service._arxiv_doi("1706.03762v5") == "10.48550/arxiv.1706.03762"
    assert service._arxiv_doi("") == ""
