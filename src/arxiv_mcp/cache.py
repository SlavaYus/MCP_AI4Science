"""Дисковый кэш ответов внешних API.

Зачем: (1) arXiv просит не чаще 1 запроса в 3 с — кэш снимает нагрузку;
(2) сценарий должен переживать обрыв связи — при недоступности сети
отдаём просроченную запись (stale) вместо ошибки;
(3) воспроизводимость: прогон по метке git повторяется на том же кэше.
"""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
import time
from pathlib import Path
from typing import Any

from . import config


def _key(namespace: str, payload: Any) -> str:
    raw = json.dumps(payload, sort_keys=True, ensure_ascii=False, default=str)
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32]
    return f"{namespace}-{digest}"


def path_for(namespace: str, payload: Any) -> Path:
    return config.CACHE_DIR / f"{_key(namespace, payload)}.json"


def get(namespace: str, payload: Any, ttl: int, allow_stale: bool | None = None) -> tuple[Any, str] | None:
    """Вернуть (data, 'fresh'|'stale') или None."""
    p = path_for(namespace, payload)
    if not p.exists():
        return None
    try:
        rec = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None
    age = time.time() - float(rec.get("ts", 0))
    if age <= ttl:
        return rec.get("data"), "fresh"
    if allow_stale is None:
        allow_stale = config.CACHE_STALE_OK
    if allow_stale:
        return rec.get("data"), "stale"
    return None


def put(namespace: str, payload: Any, data: Any) -> None:
    """Атомарная запись: temp-файл + os.replace (устойчиво к обрыву процесса)."""
    p = path_for(namespace, payload)
    p.parent.mkdir(parents=True, exist_ok=True)
    rec = {"ts": time.time(), "namespace": namespace, "request": payload, "data": data}
    fd, tmp = tempfile.mkstemp(dir=str(p.parent), suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(rec, f, ensure_ascii=False)
        os.replace(tmp, p)
    except Exception:
        Path(tmp).unlink(missing_ok=True)
        raise


def stats() -> dict:
    files = list(config.CACHE_DIR.glob("*.json")) if config.CACHE_DIR.exists() else []
    size = sum(f.stat().st_size for f in files)
    return {"entries": len(files), "bytes": size, "dir": str(config.CACHE_DIR)}
