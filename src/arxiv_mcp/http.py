"""HTTP-слой: троттлинг, ретраи с backoff, fallback на кэш, журнал вызовов.

Контракт: функции НЕ бросают сетевых исключений наружу — возвращают
`Fetch(data, source, error)`, где source ∈ {network, cache, stale-cache, error}.
Так инструмент всегда отвечает агенту осмысленным текстом, а не трейсбеком.
"""
from __future__ import annotations

import json
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from typing import Any

from . import cache, config

_lock = threading.Lock()
_last_call: dict[str, float] = {}


@dataclass
class Fetch:
    data: Any = None
    source: str = "error"          # network | cache | stale-cache | error
    error: str = ""
    attempts: int = 0
    elapsed_ms: int = 0
    extra: dict = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        # Пустой список — валидный результат; ошибкой считается только source='error'.
        return self.data is not None and self.source != "error"


def _throttle(host: str, min_interval: float) -> None:
    if min_interval <= 0:
        return
    with _lock:
        now = time.time()
        wait = min_interval - (now - _last_call.get(host, 0.0))
        if wait > 0:
            time.sleep(wait)
        _last_call[host] = time.time()


def _raw_get(url: str, timeout: float) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": config.USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def fetch(
    url: str,
    params: dict | None = None,
    *,
    namespace: str,
    ttl: int,
    min_interval: float = 0.0,
    parse: str = "json",
    timeout: float | None = None,
    retries: int | None = None,
) -> Fetch:
    """GET с кэшем. parse: 'json' | 'text'."""
    params = params or {}
    timeout = config.TIMEOUT if timeout is None else timeout
    retries = config.RETRIES if retries is None else retries
    key_payload = {"url": url, "params": params}

    cached = cache.get(namespace, key_payload, ttl)
    if cached and cached[1] == "fresh":
        return Fetch(data=cached[0], source="cache")

    full = url + ("?" + urllib.parse.urlencode(params, doseq=True) if params else "")
    host = urllib.parse.urlparse(url).netloc
    started = time.time()
    last_err = ""
    attempts = 0

    for attempt in range(1, retries + 1):
        attempts = attempt
        try:
            _throttle(host, min_interval)
            raw = _raw_get(full, timeout)
            text = raw.decode("utf-8", errors="replace")
            data = json.loads(text) if parse == "json" else text
            cache.put(namespace, key_payload, data)
            return Fetch(data=data, source="network", attempts=attempts,
                         elapsed_ms=int((time.time() - started) * 1000))
        except urllib.error.HTTPError as e:
            last_err = f"HTTP {e.code} {e.reason}"
            # 4xx (кроме 429) ретраить бессмысленно.
            if 400 <= e.code < 500 and e.code != 429:
                break
        except Exception as e:  # noqa: BLE001 — сеть/таймаут/DNS/парсинг
            last_err = f"{type(e).__name__}: {e}"
        if attempt < retries:
            time.sleep(config.BACKOFF ** attempt)

    stale = cache.get(namespace, key_payload, ttl, allow_stale=True)
    if stale:
        return Fetch(data=stale[0], source="stale-cache", error=last_err, attempts=attempts,
                     elapsed_ms=int((time.time() - started) * 1000))
    return Fetch(data=None, source="error", error=last_err, attempts=attempts,
                 elapsed_ms=int((time.time() - started) * 1000))


def journal(event: dict) -> None:
    """Append-only JSONL. Одна строка = один вызов инструмента.

    Запись атомарна на уровне строки (O_APPEND), поэтому журнал
    переживает обрыв процесса и параллельные вызовы.
    """
    try:
        config.JOURNAL.parent.mkdir(parents=True, exist_ok=True)
        line = json.dumps(event, ensure_ascii=False, default=str)
        with open(config.JOURNAL, "a", encoding="utf-8") as f:
            f.write(line + "\n")
            f.flush()
    except Exception:
        pass  # журнал не должен ломать инструмент
