"""Бизнес-логика arxiv_mcp: связка arXiv (текст) + OpenAlex (цитирования).

Все функции возвращают dict вида
    {"ok": bool, "source": str, "data": ..., "error": str, "notes": [str]}
и никогда не бросают исключений — MCP-инструмент должен отвечать текстом.
"""
from __future__ import annotations

import re

from . import arxiv_api, config, openalex, relevance
from .arxiv_api import Paper
from .openalex import Work

SORTS = {"cited": "cited", "citations": "cited", "most_cited": "cited", "top": "cited",
         "new": "new", "recent": "new", "latest": "new", "fresh": "new"}


def normalize_sort(sort: str | None) -> str:
    s = (sort or "cited").strip().lower()
    if s not in SORTS:
        raise ValueError(f"sort='{sort}': допустимо 'cited' (самые цитируемые) "
                         f"или 'new' (самые новые)")
    return SORTS[s]


def _result(ok: bool, data=None, source: str = "", error: str = "", notes=None) -> dict:
    return {"ok": ok, "data": data, "source": source, "error": error, "notes": notes or []}


def _arxiv_doi(arxiv_id: str) -> str:
    base = re.sub(r"v\d+$", "", arxiv_id or "")
    return f"10.48550/arxiv.{base}" if base else ""


def _enrich_with_citations(papers: list[Paper]) -> tuple[dict[str, int], str]:
    """arXiv id → cited_by_count через батч-запрос OpenAlex по DOI."""
    dois = {_arxiv_doi(p.arxiv_id): p.arxiv_id for p in papers if p.arxiv_id}
    if not dois:
        return {}, "нет id"
    from .http import fetch

    params = {"filter": "doi:" + "|".join(dois), "per-page": len(dois),
              "select": "doi,cited_by_count"}
    if config.OPENALEX_MAILTO:
        params["mailto"] = config.OPENALEX_MAILTO
    f = fetch(config.OPENALEX_API, params, namespace="oa-doi", ttl=config.CACHE_TTL_SEARCH)
    if not f.ok:
        return {}, f"OpenAlex недоступен ({f.error}) — счётчики цитирований не получены"
    out: dict[str, int] = {}
    for r in (f.data or {}).get("results") or []:
        doi = (r.get("doi") or "").replace("https://doi.org/", "").lower()
        aid = dois.get(doi)
        if aid:
            out[aid] = int(r.get("cited_by_count") or 0)
    return out, ""


def resolve_paper(title: str) -> tuple[Paper | None, Work | None, list[str]]:
    """Название → (arXiv Paper, OpenAlex Work, заметки). Любая часть может быть None."""
    notes: list[str] = []
    paper: Paper | None = None
    work: Work | None = None

    f = arxiv_api.search_title(title, limit=10)
    if f.ok and f.data:
        best = max(f.data, key=lambda p: openalex.title_similarity(title, p.title))
        sim = openalex.title_similarity(title, best.title)
        if sim >= 0.55:
            paper = best
            notes.append(f"arXiv: совпадение {sim:.0%} — «{best.title}»")
        else:
            notes.append(f"arXiv: лучшее совпадение {sim:.0%} ниже порога 55% — «{best.title}»")
    elif not f.ok:
        notes.append(f"arXiv недоступен: {f.error}")

    wf = openalex.find_work(title)
    if wf.ok and wf.data:
        work = wf.data
        notes.append(f"OpenAlex: {work.openalex_id}, цитирований {work.cited_by_count}")
    elif not wf.ok:
        notes.append(f"OpenAlex: {wf.error}")
    return paper, work, notes


def search_papers(keywords, sort: str = "cited", limit: int = 5) -> dict:
    """Поиск статей arXiv по ключевым словам.

    sort='cited' — самые цитируемые (ранжирование по cited_by_count OpenAlex),
    sort='new'   — самые новые (по дате подачи в arXiv).
    """
    sort = normalize_sort(sort)
    limit = max(1, min(int(limit or config.DEFAULT_LIMIT), config.MAX_LIMIT))
    notes: list[str] = []

    # 1. Кандидаты из arXiv: для 'new' — сразу по дате, для 'cited' — по релевантности.
    pool = max(limit * 6, 30)
    f = arxiv_api.search(keywords, limit=pool, sort="new" if sort == "new" else "relevance")
    if not f.ok:
        return _result(False, error=f"arXiv: {f.error}", source=f.source, notes=notes)
    papers: list[Paper] = f.data or []
    if not papers:
        return _result(False, error="arXiv: ничего не найдено по этим ключевым словам",
                       source=f.source, notes=notes)
    notes.append(f"arXiv: {len(papers)} кандидатов (source={f.source})")

    # 2. Счётчики цитирований.
    cites, warn = _enrich_with_citations(papers)
    if warn:
        notes.append(warn)

    # 3. Ранжирование.
    if sort == "cited":
        papers.sort(key=lambda p: (cites.get(p.arxiv_id, 0), p.published), reverse=True)
    else:
        papers.sort(key=lambda p: p.published, reverse=True)

    # 4. Релевантность запросу — как справочная метрика в выдаче.
    q = keywords if isinstance(keywords, str) else " ".join(map(str, keywords))
    rel = relevance.cosine_scores(q, [f"{p.title} {p.abstract}" for p in papers])

    items = []
    for p, r in zip(papers[:limit], rel[:limit]):
        d = p.to_dict()
        d["cited_by_count"] = cites.get(p.arxiv_id)
        d["relevance"] = round(r, 3)
        items.append(d)
    return _result(True, data={"sort": sort, "items": items}, source=f.source, notes=notes)


def get_paper(title: str) -> dict:
    """Статья по названию: абстракт, авторы, год, arXiv id, цитирования."""
    paper, work, notes = resolve_paper(title)
    if paper is None and work is None:
        return _result(False, error="статья не найдена ни в arXiv, ни в OpenAlex", notes=notes)
    data: dict = {}
    if paper:
        data.update(paper.to_dict())
    if work:
        data["openalex_id"] = work.openalex_id
        data["cited_by_count"] = work.cited_by_count
        data["year"] = work.year
        data["venue"] = work.venue
        if not data.get("abstract"):
            data["abstract"] = work.abstract
        data["references_count"] = len(work.referenced_works)
    return _result(True, data=data, source="arxiv+openalex", notes=notes)


def get_references(title: str, sort: str = "cited", limit: int = 5) -> dict:
    """Статьи, которые цитирует данная (исходящие ссылки)."""
    sort = normalize_sort(sort)
    limit = max(1, min(int(limit or config.DEFAULT_LIMIT), config.MAX_LIMIT))
    paper, work, notes = resolve_paper(title)
    if work is None:
        return _result(False, error="не удалось сопоставить статью с OpenAlex — "
                                    "граф цитирований недоступен", notes=notes)
    f = openalex.references_of(work, sort=sort, limit=limit)
    if not f.ok:
        return _result(False, error=f"OpenAlex: {f.error}", source=f.source, notes=notes)
    payload = f.data or {"works": [], "total": 0}
    notes.append(f"исходящих ссылок в OpenAlex: {len(work.referenced_works)}")
    return _result(True, data={"sort": sort, "source_paper": work.title,
                               "total": payload.get("total"),
                               "items": [w.to_dict() for w in payload.get("works", [])]},
                   source=f.source, notes=notes)


def get_citations(title: str, sort: str = "cited", limit: int = 5) -> dict:
    """Статьи, которые цитируют данную (входящие цитирования)."""
    sort = normalize_sort(sort)
    limit = max(1, min(int(limit or config.DEFAULT_LIMIT), config.MAX_LIMIT))
    paper, work, notes = resolve_paper(title)
    if work is None:
        return _result(False, error="не удалось сопоставить статью с OpenAlex — "
                                    "граф цитирований недоступен", notes=notes)
    f = openalex.citations_of(work.openalex_id, sort=sort, limit=limit)
    if not f.ok:
        return _result(False, error=f"OpenAlex: {f.error}", source=f.source, notes=notes)
    payload = f.data or {"works": [], "total": 0}
    return _result(True, data={"sort": sort, "source_paper": work.title,
                               "total": payload.get("total"),
                               "items": [w.to_dict() for w in payload.get("works", [])]},
                   source=f.source, notes=notes)


def get_paper_text(title: str, max_chars: int = 6000) -> dict:
    """Полный текст статьи по названию.

    Цепочка источников (первый успешный выигрывает):
      1. ar5iv HTML — полный текст, работает при закрытом PDF-эндпоинте;
      2. PDF с arXiv + pypdf;
      3. абстракт из arXiv (деградация, а не ошибка).
    """
    paper, work, notes = resolve_paper(title)
    if paper is None:
        return _result(False, error="статья не найдена в arXiv — текст недоступен", notes=notes)

    f = arxiv_api.fetch_fulltext_html(paper.arxiv_id)
    if f.ok:
        text = f.data
        notes.append(f"источник текста: ar5iv HTML ({f.source})")
        return _result(True, data={"arxiv_id": paper.arxiv_id, "title": paper.title,
                                   "source_kind": "html", "chars": len(text),
                                   "text": text[:max_chars]}, source=f.source, notes=notes)
    notes.append(f"ar5iv недоступен: {f.error}")

    pf = arxiv_api.download_pdf(paper.arxiv_id)
    if pf.ok:
        try:
            from pypdf import PdfReader

            reader = PdfReader(pf.data)
            chunks, total = [], 0
            for page in reader.pages:
                t = page.extract_text() or ""
                chunks.append(t)
                total += len(t)
                if total >= max_chars:
                    break
            text = re.sub(r"[ \t]+", " ", "\n".join(chunks)).strip()
            if len(text) >= 200:
                notes.append("источник текста: PDF + pypdf")
                return _result(True, data={"arxiv_id": paper.arxiv_id, "title": paper.title,
                                           "source_kind": "pdf", "pages": len(reader.pages),
                                           "chars": len(text), "text": text[:max_chars]},
                               source=pf.source, notes=notes)
        except Exception as e:  # noqa: BLE001
            notes.append(f"pypdf: {type(e).__name__}: {e}")
    else:
        notes.append(f"PDF недоступен: {pf.error}")

    notes.append("полный текст недоступен — возвращён абстракт")
    return _result(True, data={"arxiv_id": paper.arxiv_id, "title": paper.title,
                               "source_kind": "abstract", "chars": len(paper.abstract),
                               "text": paper.abstract[:max_chars]},
                   source="arxiv-abstract", notes=notes)
