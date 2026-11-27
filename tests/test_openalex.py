"""Тесты клиента OpenAlex: разбор работ, абстракт из inverted index, сортировки."""
from arxiv_mcp import openalex
from arxiv_mcp.http import Fetch


def test_short_id():
    assert openalex.short_id("https://openalex.org/W2626778328") == "W2626778328"
    assert openalex.short_id("W123") == "W123"
    assert openalex.short_id("") == ""


def test_abstract_from_inverted_index():
    idx = {"Neural": [0], "networks": [1], "are": [2], "powerful": [3]}
    assert openalex.abstract_from_inverted_index(idx) == "Neural networks are powerful"
    assert openalex.abstract_from_inverted_index(None) == ""
    assert openalex.abstract_from_inverted_index({}) == ""


def test_abstract_respects_positions():
    idx = {"b": [1], "a": [0], "c": [2]}
    assert openalex.abstract_from_inverted_index(idx) == "a b c"


def test_parse_work_full():
    raw = {
        "id": "https://openalex.org/W2626778328",
        "title": "Attention Is All You Need",
        "publication_year": 2017,
        "publication_date": "2017-06-12",
        "cited_by_count": 128030,
        "doi": "https://doi.org/10.48550/arxiv.1706.03762",
        "referenced_works": ["https://openalex.org/W1", "https://openalex.org/W2"],
        "authorships": [{"author": {"display_name": "Ashish Vaswani"}}],
        "primary_location": {"source": {"display_name": "NeurIPS"}},
        "abstract_inverted_index": {"Hello": [0], "world": [1]},
    }
    w = openalex.parse_work(raw)
    assert w.openalex_id == "W2626778328"
    assert w.cited_by_count == 128030
    assert w.doi == "10.48550/arxiv.1706.03762"
    assert w.referenced_works == ["W1", "W2"]
    assert w.authors == ["Ashish Vaswani"]
    assert w.venue == "NeurIPS"
    assert w.abstract == "Hello world"
    assert w.url == "https://openalex.org/W2626778328"


def test_parse_work_minimal():
    w = openalex.parse_work({"id": "https://openalex.org/W9"})
    assert w.openalex_id == "W9"
    assert w.cited_by_count == 0
    assert w.authors == []
    assert w.abstract == ""


def test_title_similarity():
    assert openalex.title_similarity("Attention Is All You Need",
                                     "attention is all you need") == 1.0
    assert openalex.title_similarity("Attention Is All You Need",
                                     "Attention Is All You Need!") > 0.9
    assert openalex.title_similarity("Deep Learning", "Quantum Chromodynamics") < 0.5
    assert openalex.title_similarity("", "x") == 0.0


def _work(wid, cites, date):
    return openalex.Work(openalex_id=wid, title=wid, cited_by_count=cites, date=date)


def test_references_sorted_by_citations(monkeypatch):
    src = openalex.Work(openalex_id="W0", title="src",
                        referenced_works=["W1", "W2", "W3"])
    works = [_work("W1", 10, "2010-01-01"), _work("W2", 500, "2015-01-01"),
             _work("W3", 50, "2020-01-01")]
    monkeypatch.setattr(openalex, "works_by_ids", lambda ids: Fetch(data=works, source="cache"))
    f = openalex.references_of(src, sort="cited", limit=2)
    assert f.ok
    assert [w.openalex_id for w in f.data["works"]] == ["W2", "W3"]
    assert f.data["total"] == 3


def test_references_sorted_by_date(monkeypatch):
    src = openalex.Work(openalex_id="W0", title="src",
                        referenced_works=["W1", "W2", "W3"])
    works = [_work("W1", 10, "2010-01-01"), _work("W2", 500, "2015-01-01"),
             _work("W3", 50, "2020-01-01")]
    monkeypatch.setattr(openalex, "works_by_ids", lambda ids: Fetch(data=works, source="cache"))
    f = openalex.references_of(src, sort="new", limit=2)
    assert [w.openalex_id for w in f.data["works"]] == ["W3", "W2"]


def test_references_without_links():
    src = openalex.Work(openalex_id="W0", title="src", referenced_works=[])
    f = openalex.references_of(src)
    assert f.ok and f.data["works"] == []
    assert "нет исходящих ссылок" in f.error


def test_find_work_empty_title():
    f = openalex.find_work("")
    assert not f.ok and "пустое название" in f.error


def test_citations_builds_correct_filter(monkeypatch):
    seen = {}

    def fake_fetch(url, params, **kw):
        seen.update(params)
        return Fetch(data={"results": [{"id": "https://openalex.org/W7",
                                        "title": "citer", "cited_by_count": 3}],
                           "meta": {"count": 42}}, source="network")

    monkeypatch.setattr(openalex, "fetch", fake_fetch)
    f = openalex.citations_of("W1", sort="new", limit=5)
    assert seen["filter"] == "cites:W1"
    assert seen["sort"] == "publication_date:desc"
    assert f.data["total"] == 42
    assert f.data["works"][0].openalex_id == "W7"
