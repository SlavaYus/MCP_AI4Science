"""Релевантность: TF-IDF + косинус, чистый Python (без sklearn).

Зачем свой: «наиболее релевантные» нужно определять детерминированно и
воспроизводимо, без внешних эмбеддингов и без сети. Для 5–50 документов
этого достаточно, а результат объясним (совпавшие термины).
"""
from __future__ import annotations

import math
import re
from collections import Counter

STOP = {
    "a", "an", "the", "of", "for", "and", "or", "in", "on", "to", "with", "by",
    "from", "at", "as", "is", "are", "be", "we", "our", "this", "that", "these",
    "it", "its", "via", "using", "based", "can", "not", "but", "into", "than",
    "и", "в", "на", "с", "по", "для", "из", "к", "о", "не", "что", "как",
}

_TOKEN = re.compile(r"[a-zа-я0-9][a-zа-я0-9\-]{1,}")


def tokenize(text: str) -> list[str]:
    return [t for t in _TOKEN.findall((text or "").lower()) if t not in STOP and len(t) > 2]


def _tf(tokens: list[str]) -> Counter:
    return Counter(tokens)


def cosine_scores(query: str, docs: list[str]) -> list[float]:
    """Косинус между запросом и каждым документом в пространстве TF-IDF."""
    if not docs:
        return []
    q_tf = _tf(tokenize(query))
    d_tfs = [_tf(tokenize(d)) for d in docs]
    n = len(docs)
    df: Counter = Counter()
    for tf in d_tfs:
        for term in tf:
            df[term] += 1

    def idf(term: str) -> float:
        return math.log((1 + n) / (1 + df.get(term, 0))) + 1.0

    def vec(tf: Counter) -> dict[str, float]:
        return {t: c * idf(t) for t, c in tf.items()}

    qv = vec(q_tf)
    qn = math.sqrt(sum(v * v for v in qv.values())) or 1.0
    out: list[float] = []
    for tf in d_tfs:
        dv = vec(tf)
        dn = math.sqrt(sum(v * v for v in dv.values())) or 1.0
        dot = sum(qv.get(t, 0.0) * v for t, v in dv.items())
        out.append(dot / (qn * dn))
    return out


def rank(query: str, docs: list[str]) -> list[tuple[int, float]]:
    """[(индекс документа, score)] по убыванию релевантности."""
    scores = cosine_scores(query, docs)
    return sorted(enumerate(scores), key=lambda x: (-x[1], x[0]))
