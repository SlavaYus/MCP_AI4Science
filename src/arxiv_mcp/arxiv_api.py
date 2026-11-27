"""Клиент arXiv Atom API: поиск по ключевым словам, поиск по названию, PDF.

Документация: https://info.arxiv.org/help/api/user-manual.html
Особенности, которые здесь учтены:
  * не чаще 1 запроса в 3 секунды (config.ARXIV_MIN_INTERVAL);
  * `sortBy=relevance|submittedDate`, `sortOrder=ascending|descending`;
  * ответ — Atom XML, namespace `http://www.w3.org/2005/Atom`.
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field, asdict

from . import config
from .http import Fetch, fetch

NS = {"a": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}


@dataclass
class Paper:
    arxiv_id: str = ""
    title: str = ""
    abstract: str = ""
    authors: list[str] = field(default_factory=list)
    published: str = ""
    updated: str = ""
    categories: list[str] = field(default_factory=list)
    pdf_url: str = ""
    abs_url: str = ""
    doi: str = ""
    journal_ref: str = ""
    comment: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


def _clean(text: str | None) -> str:
    """Схлопнуть переводы строк и повторные пробелы (arXiv отдаёт вёрстку)."""
    if not text:
        return ""
    return re.sub(r"\s+", " ", text).strip()


def _short_id(raw: str) -> str:
    """http://arxiv.org/abs/1706.03762v5 → 1706.03762v5"""
    return raw.rsplit("/abs/", 1)[-1] if "/abs/" in raw else raw.rsplit("/", 1)[-1]


def parse_feed(xml_text: str) -> list[Paper]:
    """Разобрать Atom-фид arXiv в список Paper."""
    if not xml_text or "<feed" not in xml_text:
        return []
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return []
    out: list[Paper] = []
    for e in root.findall("a:entry", NS):
        p = Paper()
        p.arxiv_id = _short_id(_clean(e.findtext("a:id", "", NS)))
        p.title = _clean(e.findtext("a:title", "", NS))
        p.abstract = _clean(e.findtext("a:summary", "", NS))
        p.published = _clean(e.findtext("a:published", "", NS))
        p.updated = _clean(e.findtext("a:updated", "", NS))
        p.authors = [_clean(a.findtext("a:name", "", NS)) for a in e.findall("a:author", NS)]
        p.categories = [c.get("term", "") for c in e.findall("a:category", NS)]
        p.doi = _clean(e.findtext("arxiv:doi", "", NS))
        p.journal_ref = _clean(e.findtext("arxiv:journal_ref", "", NS))
        p.comment = _clean(e.findtext("arxiv:comment", "", NS))
        p.abs_url = f"https://arxiv.org/abs/{p.arxiv_id}" if p.arxiv_id else ""
        for link in e.findall("a:link", NS):
            if link.get("title") == "pdf" or link.get("type") == "application/pdf":
                p.pdf_url = link.get("href", "")
        if not p.pdf_url and p.arxiv_id:
            p.pdf_url = f"{config.ARXIV_PDF}/{p.arxiv_id}"
        out.append(p)
    return out


def build_query(keywords: list[str] | str) -> str:
    """Ключевые слова → запрос arXiv.

    Одно слово → `all:word`; несколько → `all:"a" AND all:"b"` (уточнение).
    Фразы в кавычках сохраняются как фразы.
    """
    if isinstance(keywords, str):
        parts = [k.strip() for k in re.split(r"[,;]", keywords) if k.strip()]
    else:
        parts = [str(k).strip() for k in keywords if str(k).strip()]
    if not parts:
        return ""
    terms = []
    for p in parts:
        p = p.strip('"')
        terms.append(f'all:"{p}"' if " " in p else f"all:{p}")
    return " AND ".join(terms)


def search(
    keywords: list[str] | str,
    limit: int = 20,
    sort: str = "relevance",
    start: int = 0,
) -> Fetch:
    """Поиск статей. sort: 'relevance' | 'new' (submittedDate desc)."""
    q = build_query(keywords)
    if not q:
        return Fetch(data=[], source="error", error="пустой запрос: нет ключевых слов")
    params = {
        "search_query": q,
        "start": start,
        "max_results": max(1, min(limit, 100)),
        "sortBy": "submittedDate" if sort == "new" else "relevance",
        "sortOrder": "descending",
    }
    f = fetch(config.ARXIV_API, params, namespace="arxiv-search",
              ttl=config.CACHE_TTL_SEARCH, min_interval=config.ARXIV_MIN_INTERVAL,
              parse="text")
    if not f.ok:
        return f
    papers = parse_feed(f.data)
    return Fetch(data=papers, source=f.source, error=f.error, attempts=f.attempts,
                 elapsed_ms=f.elapsed_ms)


def search_title(title: str, limit: int = 10) -> Fetch:
    """Поиск по названию: `ti:"..."`, затем — по всем полям как fallback."""
    title = (title or "").strip()
    if not title:
        return Fetch(data=[], source="error", error="пустое название")
    params = {
        "search_query": f'ti:"{title}"',
        "start": 0,
        "max_results": max(1, min(limit, 50)),
        "sortBy": "relevance",
        "sortOrder": "descending",
    }
    f = fetch(config.ARXIV_API, params, namespace="arxiv-title",
              ttl=config.CACHE_TTL_META, min_interval=config.ARXIV_MIN_INTERVAL,
              parse="text")
    if not f.ok:
        return f
    papers = parse_feed(f.data)
    if not papers:
        # arXiv строгий к пунктуации в ti: — повторяем по всем полям.
        return search(title, limit=limit, sort="relevance")
    return Fetch(data=papers, source=f.source, error=f.error, attempts=f.attempts,
                 elapsed_ms=f.elapsed_ms)


def get_by_id(arxiv_id: str) -> Fetch:
    params = {"id_list": arxiv_id, "max_results": 1}
    f = fetch(config.ARXIV_API, params, namespace="arxiv-id",
              ttl=config.CACHE_TTL_META, min_interval=config.ARXIV_MIN_INTERVAL,
              parse="text")
    if not f.ok:
        return f
    papers = parse_feed(f.data)
    return Fetch(data=papers[0] if papers else None, source=f.source, error=f.error,
                 attempts=f.attempts, elapsed_ms=f.elapsed_ms)


def html_to_text(html: str) -> str:
    """HTML → плоский текст без внешних зависимостей (bs4 не нужен)."""
    import html as _html

    s = re.sub(r"(?is)<(script|style|head|nav|footer)[^>]*>.*?</\1>", " ", html or "")
    s = re.sub(r"(?i)<br\s*/?>", "\n", s)
    s = re.sub(r"(?i)</(p|div|h[1-6]|li|tr|section|article|figure|table)>", "\n", s)
    s = re.sub(r"(?s)<[^>]+>", " ", s)
    s = _html.unescape(s)
    s = re.sub(r"[ \t\u00a0]+", " ", s)
    s = re.sub(r"\n\s*\n\s*\n+", "\n\n", s)
    return s.strip()


def fetch_fulltext_html(arxiv_id: str) -> Fetch:
    """Полный текст статьи в HTML (ar5iv). Работает там, где PDF-эндпоинт закрыт."""
    base = re.sub(r"v\d+$", "", arxiv_id or "")
    if not base:
        return Fetch(data=None, source="error", error="нет arXiv id")
    url = f"{config.AR5IV}/{base}"
    f = fetch(url, {}, namespace="ar5iv", ttl=config.CACHE_TTL_META,
              min_interval=config.ARXIV_MIN_INTERVAL, parse="text", timeout=45)
    if not f.ok:
        return f
    text = html_to_text(f.data)
    if len(text) < 500:
        return Fetch(data=None, source=f.source, error="ar5iv: текст не извлечён")
    return Fetch(data=text, source=f.source, error=f.error, attempts=f.attempts,
                 elapsed_ms=f.elapsed_ms)


def download_pdf(arxiv_id: str) -> Fetch:
    """Скачать PDF в кэш и вернуть путь. Кэш — навсегда (PDF неизменяем)."""
    import time
    import urllib.request
    from pathlib import Path

    from . import cache as _cache

    key = {"arxiv_id": arxiv_id}
    hit = _cache.get("arxiv-pdf", key, ttl=10 ** 9)
    if hit:
        p = Path(hit[0])
        if p.exists():
            return Fetch(data=str(p), source="cache")

    url = f"{config.ARXIV_PDF}/{arxiv_id}"
    dest = config.CACHE_DIR / "pdf" / f"{arxiv_id.replace('/', '_')}.pdf"
    dest.parent.mkdir(parents=True, exist_ok=True)
    last = ""
    for attempt in range(1, config.RETRIES + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": config.USER_AGENT})
            with urllib.request.urlopen(req, timeout=60) as r:
                blob = r.read()
            if not blob.startswith(b"%PDF"):
                last = "ответ не является PDF"
                continue
            dest.write_bytes(blob)
            _cache.put("arxiv-pdf", key, str(dest))
            return Fetch(data=str(dest), source="network", attempts=attempt)
        except Exception as e:  # noqa: BLE001
            last = f"{type(e).__name__}: {e}"
            if attempt < config.RETRIES:
                time.sleep(config.BACKOFF ** attempt)
    return Fetch(data=None, source="error", error=last)
