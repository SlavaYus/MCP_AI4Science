"""Клиент OpenAlex: граф цитирований и счётчики цитирований.

Почему OpenAlex, а не Semantic Scholar: S2 отдаёт 403 без ключа,
OpenAlex работает без регистрации (polite pool по e-mail) и содержит
`referenced_works` (исходящие ссылки) и `cites:` (входящие цитирования).

Документация: https://docs.openalex.org/
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from . import config
from .http import Fetch, fetch

SELECT = "id,doi,title,publication_year,publication_date,cited_by_count,referenced_works,authorships,primary_location,abstract_inverted_index,type"


@dataclass
class Work:
    openalex_id: str = ""
    title: str = ""
    year: int | None = None
    date: str = ""
    cited_by_count: int = 0
    doi: str = ""
    venue: str = ""
    authors: list[str] = field(default_factory=list)
    abstract: str = ""
    referenced_works: list[str] = field(default_factory=list)
    url: str = ""

    def to_dict(self) -> dict:
        return {
            "openalex_id": self.openalex_id,
            "title": self.title,
            "year": self.year,
            "date": self.date,
            "cited_by_count": self.cited_by_count,
            "doi": self.doi,
            "venue": self.venue,
            "authors": self.authors,
            "abstract": self.abstract,
            "url": self.url,
        }


def short_id(openalex_url: str) -> str:
    """https://openalex.org/W123 → W123"""
    return (openalex_url or "").rstrip("/").rsplit("/", 1)[-1]


def abstract_from_inverted_index(idx: dict | None) -> str:
    """OpenAlex хранит абстракт как {слово: [позиции]} — восстанавливаем текст."""
    if not idx:
        return ""
    positions: list[tuple[int, str]] = []
    for word, pos in idx.items():
        for p in pos:
            positions.append((p, word))
    positions.sort()
    return re.sub(r"\s+", " ", " ".join(w for _, w in positions)).strip()


def parse_work(raw: dict) -> Work:
    w = Work()
    w.openalex_id = short_id(raw.get("id", ""))
    w.title = (raw.get("title") or "").strip()
    w.year = raw.get("publication_year")
    w.date = raw.get("publication_date") or ""
    w.cited_by_count = int(raw.get("cited_by_count") or 0)
    w.doi = (raw.get("doi") or "").replace("https://doi.org/", "")
    w.referenced_works = [short_id(x) for x in (raw.get("referenced_works") or [])]
    w.abstract = abstract_from_inverted_index(raw.get("abstract_inverted_index"))
    w.authors = [
        (a.get("author") or {}).get("display_name", "")
        for a in (raw.get("authorships") or [])
    ][:12]
    loc = raw.get("primary_location") or {}
    src = loc.get("source") or {}
    w.venue = src.get("display_name") or ""
    w.url = f"https://openalex.org/{w.openalex_id}" if w.openalex_id else ""
    return w


def _params(extra: dict) -> dict:
    p = dict(extra)
    if config.OPENALEX_MAILTO:
        p["mailto"] = config.OPENALEX_MAILTO
    return p


def find_work(title: str, per_page: int = 5) -> Fetch:
    """Найти работу по названию (title.search + выбор лучшего совпадения)."""
    title = (title or "").strip()
    if not title:
        return Fetch(data=None, source="error", error="пустое название")
    params = _params({
        "filter": f"title.search:{title}",
        "per-page": per_page,
        "select": SELECT,
    })
    f = fetch(config.OPENALEX_API, params, namespace="oa-title", ttl=config.CACHE_TTL_META)
    if not f.ok:
        return f
    results = (f.data or {}).get("results") or []
    if not results:
        return Fetch(data=None, source=f.source, error="работа не найдена в OpenAlex")
    works = [parse_work(r) for r in results]
    best = max(works, key=lambda w: (title_similarity(title, w.title), w.cited_by_count))
    return Fetch(data=best, source=f.source, error=f.error, attempts=f.attempts,
                 elapsed_ms=f.elapsed_ms)


def title_similarity(a: str, b: str) -> float:
    """Нормализованное сходство названий (0..1) — устойчиво к пунктуации и регистру."""
    from difflib import SequenceMatcher

    def norm(s: str) -> str:
        return re.sub(r"[^a-z0-9 ]+", " ", (s or "").lower()).strip()

    na, nb = norm(a), norm(b)
    if not na or not nb:
        return 0.0
    if na == nb:
        return 1.0
    return SequenceMatcher(None, na, nb).ratio()


def works_by_ids(ids: list[str]) -> Fetch:
    """Батч-запрос работ по OpenAlex id (до config.REF_BATCH за раз)."""
    ids = [i for i in ids if i]
    if not ids:
        return Fetch(data=[], source="cache")
    out: list[Work] = []
    source = "cache"
    for i in range(0, len(ids), config.REF_BATCH):
        chunk = ids[i:i + config.REF_BATCH]
        params = _params({
            "filter": "openalex_id:" + "|".join(chunk),
            "per-page": len(chunk),
            "select": SELECT,
        })
        f = fetch(config.OPENALEX_API, params, namespace="oa-ids", ttl=config.CACHE_TTL_META)
        if not f.ok:
            return f
        if f.source == "network":
            source = "network"
        out.extend(parse_work(r) for r in (f.data or {}).get("results") or [])
    return Fetch(data=out, source=source)


def citations_of(work_id: str, sort: str = "cited", limit: int = 5) -> Fetch:
    """Работы, цитирующие данную. sort: 'cited' | 'new'."""
    order = "publication_date:desc" if sort == "new" else "cited_by_count:desc"
    params = _params({
        "filter": f"cites:{work_id}",
        "sort": order,
        "per-page": max(1, min(limit, config.MAX_LIMIT)),
        "select": SELECT,
    })
    f = fetch(config.OPENALEX_API, params, namespace="oa-cites", ttl=config.CACHE_TTL_SEARCH)
    if not f.ok:
        return f
    works = [parse_work(r) for r in (f.data or {}).get("results") or []]
    total = ((f.data or {}).get("meta") or {}).get("count")
    return Fetch(data={"works": works, "total": total}, source=f.source, error=f.error,
                 attempts=f.attempts, elapsed_ms=f.elapsed_ms)


def references_of(work: Work, sort: str = "cited", limit: int = 5,
                  scan: int | None = None) -> Fetch:
    """Работы, которые цитирует данная (исходящие ссылки).

    Берём `referenced_works` (до `scan` штук), тянем метаданные батчами,
    сортируем локально: 'cited' → по числу цитирований, 'new' → по дате.
    """
    scan = scan or config.REF_SCAN
    ids = work.referenced_works[:scan]
    if not ids:
        return Fetch(data={"works": [], "total": 0}, source="cache",
                     error="у работы нет исходящих ссылок в OpenAlex")
    f = works_by_ids(ids)
    if not f.ok:
        return f
    works = f.data
    if sort == "new":
        works.sort(key=lambda w: (w.date or "", w.cited_by_count), reverse=True)
    else:
        works.sort(key=lambda w: (w.cited_by_count, w.date or ""), reverse=True)
    return Fetch(data={"works": works[:limit], "total": len(works)}, source=f.source,
                 error=f.error)
