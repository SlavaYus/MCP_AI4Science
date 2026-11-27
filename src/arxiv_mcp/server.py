"""FastMCP-сервер arxiv_mcp (stdio).

Инструменты (namespace в Goose: `arxiv`):
    search_papers    поиск по ключевым словам, 2 режима: самые цитируемые / самые новые
    get_paper        статья по названию: абстракт + метаданные + цитирования
    get_references   5 статей, которые цитирует данная (тоже 2 режима)
    get_citations    5 статей, которые цитируют данную (тоже 2 режима)
    get_paper_text   текст PDF статьи по названию
    arxiv_health     диагностика: сеть, кэш, журнал

Каждый вызов пишется в append-only журнал (config.JOURNAL) — это основа
сценария без участия человека: журнал переживает обрыв связи.
"""
from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timezone

from mcp.server.fastmcp import FastMCP

from . import __version__, cache, config, service
from .http import journal

mcp = FastMCP("arxiv")


# --------------------------------------------------------------------------
# форматирование
# --------------------------------------------------------------------------

def _fmt_paper(d: dict, i: int) -> str:
    title = d.get("title") or "(без названия)"
    year = (d.get("published") or d.get("date") or "")[:4] or d.get("year") or "?"
    cites = d.get("cited_by_count")
    cites_s = f"{cites}" if cites is not None else "н/д"
    authors = d.get("authors") or []
    auth = ", ".join(authors[:4]) + (" и др." if len(authors) > 4 else "")
    lines = [f"{i}. **{title}** ({year}) — цитирований: {cites_s}"]
    if auth:
        lines.append(f"   Авторы: {auth}")
    if d.get("arxiv_id"):
        lines.append(f"   arXiv: https://arxiv.org/abs/{d['arxiv_id']}")
    elif d.get("url"):
        lines.append(f"   OpenAlex: {d['url']}")
    if d.get("venue"):
        lines.append(f"   Венуе: {d['venue']}")
    if d.get("relevance") is not None:
        lines.append(f"   Релевантность запросу: {d['relevance']}")
    return "\n".join(lines)


def _fmt_list(res: dict, header: str) -> str:
    if not res.get("ok"):
        return f"ERROR [{header}]: {res.get('error') or 'неизвестная ошибка'}"
    data = res.get("data") or {}
    items = data.get("items") or []
    mode = {"cited": "самые цитируемые", "new": "самые новые"}.get(data.get("sort"), "")
    out = [f"## {header} — {mode}"]
    if data.get("source_paper"):
        out.append(f"Исходная статья: «{data['source_paper']}»")
    if data.get("total") is not None:
        out.append(f"Всего в графе: {data['total']}")
    if not items:
        out.append("Ничего не найдено.")
    for i, d in enumerate(items, 1):
        out.append(_fmt_paper(d, i))
    if res.get("notes"):
        out.append("_Заметки: " + "; ".join(res["notes"]) + "_")
    return "\n".join(out)


def _log(tool: str, args: dict, res: dict, started: float) -> None:
    data = res.get("data") or {}
    n = len(data.get("items") or []) if isinstance(data, dict) else 0
    journal({
        "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "tool": tool,
        "args": args,
        "ok": bool(res.get("ok")),
        "source": res.get("source", ""),
        "items": n,
        "error": res.get("error", ""),
        "elapsed_ms": int((time.time() - started) * 1000),
        "version": __version__,
    })


# --------------------------------------------------------------------------
# инструменты
# --------------------------------------------------------------------------

@mcp.tool()
def search_papers(keywords: str, sort: str = "cited", limit: int = 5) -> str:
    """Find arXiv papers by a list of keywords and return the top matches.

    Use this when the user asks to find / подобрать papers on a topic, e.g.
    "найди статьи про diffusion models" or "подбери 5 работ по graph neural
    networks". Keywords may be a comma-separated string ("graph neural
    network, link prediction") or a natural phrase.

    Args:
        keywords: comma-separated keywords or a short phrase describing the topic.
        sort: "cited" — most cited papers first (default);
              "new"   — most recently submitted papers first.
        limit: how many papers to return (default 5, max 25).

    Returns a numbered list with title, year, citation count, authors and
    arXiv link.
    """
    started = time.time()
    args = {"keywords": keywords, "sort": sort, "limit": limit}
    try:
        res = service.search_papers(keywords, sort=sort, limit=limit)
    except Exception as e:  # noqa: BLE001
        res = {"ok": False, "error": f"{type(e).__name__}: {e}", "data": None}
    _log("search_papers", args, res, started)
    return _fmt_list(res, f"Поиск: {keywords}")


@mcp.tool()
def get_paper(title: str) -> str:
    """Fetch one paper by its (approximate) title and show its abstract.

    Use this when the user names a paper, e.g. "что в статье Attention Is All
    You Need?" or "дай абстракт статьи про AlphaFold". The title does not have
    to be exact — fuzzy matching is applied.

    Returns title, authors, year, arXiv id, citation count, reference count
    and the full abstract.
    """
    started = time.time()
    args = {"title": title}
    try:
        res = service.get_paper(title)
    except Exception as e:  # noqa: BLE001
        res = {"ok": False, "error": f"{type(e).__name__}: {e}", "data": None}
    _log("get_paper", args, res, started)
    if not res.get("ok"):
        return f"ERROR [get_paper]: {res.get('error')}"
    d = res["data"]
    out = [f"# {d.get('title')}"]
    meta = []
    if d.get("authors"):
        meta.append("Авторы: " + ", ".join(d["authors"][:8]) + (" и др." if len(d["authors"]) > 8 else ""))
    if d.get("published"):
        meta.append(f"Опубликовано: {d['published'][:10]}")
    if d.get("arxiv_id"):
        meta.append(f"arXiv: https://arxiv.org/abs/{d['arxiv_id']}")
    if d.get("doi"):
        meta.append(f"DOI: {d['doi']}")
    if d.get("cited_by_count") is not None:
        meta.append(f"Цитирований: {d['cited_by_count']}")
    if d.get("references_count") is not None:
        meta.append(f"Ссылок в статье: {d['references_count']}")
    if d.get("categories"):
        meta.append("Категории: " + ", ".join(d["categories"][:4]))
    out.extend(meta)
    out.append("")
    out.append("## Абстракт")
    out.append(d.get("abstract") or "(абстракт недоступен)")
    if res.get("notes"):
        out.append("")
        out.append("_Заметки: " + "; ".join(res["notes"]) + "_")
    return "\n".join(out)


@mcp.tool()
def get_references(title: str, sort: str = "cited", limit: int = 5) -> str:
    """List the papers that a given paper CITES (its outgoing references).

    Use this when the user asks "какие статьи цитирует <название>", "на чём
    основана эта работа", "что она ссылается". The paper is located by
    approximate title.

    Args:
        title: approximate title of the source paper.
        sort: "cited" — most cited references first (default);
              "new"   — most recent references first.
        limit: how many references to return (default 5, max 25).
    """
    started = time.time()
    args = {"title": title, "sort": sort, "limit": limit}
    try:
        res = service.get_references(title, sort=sort, limit=limit)
    except Exception as e:  # noqa: BLE001
        res = {"ok": False, "error": f"{type(e).__name__}: {e}", "data": None}
    _log("get_references", args, res, started)
    return _fmt_list(res, f"Цитируемые статьи: {title}")


@mcp.tool()
def get_citations(title: str, sort: str = "cited", limit: int = 5) -> str:
    """List the papers that CITE a given paper (its incoming citations).

    Use this when the user asks "кто цитирует <название>", "какие работы
    ссылаются на эту статью", "самые цитируемые последователи". The paper is
    located by approximate title.

    Args:
        title: approximate title of the source paper.
        sort: "cited" — most cited citing papers first (default);
              "new"   — most recent citing papers first.
        limit: how many citing papers to return (default 5, max 25).
    """
    started = time.time()
    args = {"title": title, "sort": sort, "limit": limit}
    try:
        res = service.get_citations(title, sort=sort, limit=limit)
    except Exception as e:  # noqa: BLE001
        res = {"ok": False, "error": f"{type(e).__name__}: {e}", "data": None}
    _log("get_citations", args, res, started)
    return _fmt_list(res, f"Цитирующие статьи: {title}")


@mcp.tool()
def get_paper_text(title: str, max_chars: int = 6000) -> str:
    """Download a paper's PDF from arXiv and return its extracted text.

    Use this when the abstract is not enough and the user needs the actual
    content: "прочитай статью <название>", "что написано во введении",
    "выпиши метод из статьи". The paper is located by approximate title.

    Args:
        title: approximate title of the paper.
        max_chars: how many characters of text to return (default 6000).
    """
    started = time.time()
    args = {"title": title, "max_chars": max_chars}
    try:
        res = service.get_paper_text(title, max_chars=max_chars)
    except Exception as e:  # noqa: BLE001
        res = {"ok": False, "error": f"{type(e).__name__}: {e}", "data": None}
    _log("get_paper_text", args, res, started)
    if not res.get("ok"):
        return f"ERROR [get_paper_text]: {res.get('error')}"
    d = res["data"]
    kind = {"html": "ar5iv HTML", "pdf": "PDF", "abstract": "абстракт"}.get(
        d.get("source_kind", ""), d.get("source_kind", "?"))
    pages = f", страниц: {d['pages']}" if d.get("pages") else ""
    return (f"# {d['title']} (arXiv:{d['arxiv_id']})\n"
            f"Источник текста: {kind}{pages}, символов: {d['chars']}\n\n"
            f"```text\n{d['text']}\n```")


@mcp.tool()
def arxiv_health() -> str:
    """Check that the arXiv/OpenAlex backends and the local cache are reachable.

    Use this when a previous call failed with a network error, or when the
    user asks whether the arXiv tool works. Returns per-backend status,
    cache statistics and the journal path.
    """
    from .http import fetch

    started = time.time()
    checks = {}
    f = fetch(config.ARXIV_API, {"search_query": "all:test", "max_results": 1},
              namespace="health-arxiv", ttl=60, min_interval=0, parse="text", retries=1)
    checks["arxiv"] = f.source if f.ok else f"error: {f.error}"
    g = fetch(config.OPENALEX_API, {"filter": "title.search:test", "per-page": 1,
                                    "select": "id,title"},
              namespace="health-openalex", ttl=60, retries=1)
    checks["openalex"] = g.source if g.ok else f"error: {g.error}"
    st = cache.stats()
    res = {"ok": all(not str(v).startswith("error") for v in checks.values()),
           "data": {"checks": checks, "cache": st, "journal": str(config.JOURNAL)},
           "source": "local"}
    _log("arxiv_health", {}, res, started)
    lines = [f"arxiv_mcp v{__version__}"]
    for k, v in checks.items():
        lines.append(f"  {k}: {v}")
    lines.append(f"  кэш: {st['entries']} записей, {st['bytes'] / 1024:.0f} КиБ ({st['dir']})")
    lines.append(f"  журнал: {config.JOURNAL}")
    return "\n".join(lines)


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
