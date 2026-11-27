"""Тесты клиента arXiv: разбор Atom, построение запроса, HTML→текст."""
from arxiv_mcp import arxiv_api


def test_parse_feed_fields(atom_feed):
    papers = arxiv_api.parse_feed(atom_feed)
    assert len(papers) == 2
    p = papers[0]
    assert p.arxiv_id == "1706.03762v5"
    assert p.title == "Attention Is All You Need"
    assert p.authors == ["Ashish Vaswani", "Noam Shazeer"]
    assert p.doi == "10.48550/arXiv.1706.03762"
    assert p.journal_ref == "NeurIPS 2017"
    assert p.categories == ["cs.CL", "cs.LG"]
    assert p.pdf_url.endswith("1706.03762v5")
    assert p.abs_url == "https://arxiv.org/abs/1706.03762v5"


def test_parse_feed_collapses_whitespace(atom_feed):
    p = arxiv_api.parse_feed(atom_feed)[0]
    assert "\n" not in p.abstract
    assert "  " not in p.abstract
    assert p.abstract.startswith("The dominant sequence")


def test_parse_feed_bad_input():
    assert arxiv_api.parse_feed("") == []
    assert arxiv_api.parse_feed("<html>not a feed</html>") == []
    assert arxiv_api.parse_feed("<feed><broken") == []


def test_build_query_single_and_multi():
    assert arxiv_api.build_query("transformer") == "all:transformer"
    assert arxiv_api.build_query(["graph", "neural"]) == "all:graph AND all:neural"
    assert arxiv_api.build_query("graph neural network") == 'all:"graph neural network"'
    assert arxiv_api.build_query("a, b; c") == "all:a AND all:b AND all:c"
    assert arxiv_api.build_query("") == ""
    assert arxiv_api.build_query(["  ", ""]) == ""


def test_html_to_text_strips_markup():
    html = ("<html><head><style>x{}</style></head><body>"
            "<h1>Title</h1><p>First &amp; second</p><script>bad()</script>"
            "<div>Third</div></body></html>")
    text = arxiv_api.html_to_text(html)
    assert "Title" in text and "First & second" in text and "Third" in text
    assert "bad()" not in text and "<" not in text


def test_search_empty_keywords_returns_error():
    f = arxiv_api.search("", limit=5)
    assert not f.ok
    assert "пустой запрос" in f.error


def test_search_uses_cache(monkeypatch, clean_cache):
    calls = {"n": 0}

    def fake_raw(url, timeout):
        calls["n"] += 1
        return b"<feed xmlns='http://www.w3.org/2005/Atom'></feed>"

    monkeypatch.setattr("arxiv_mcp.http._raw_get", fake_raw)
    arxiv_api.search("caching test", limit=3)
    arxiv_api.search("caching test", limit=3)
    assert calls["n"] == 1, "второй одинаковый запрос должен идти из кэша"
