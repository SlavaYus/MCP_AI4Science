"""Конфигурация arxiv_mcp: пути, лимиты, переменные окружения.

Все значения переопределяемы через env — это нужно и для тестов
(изолированный кэш/журнал), и для воспроизводимости сценария.
"""
from __future__ import annotations

import os
from pathlib import Path

# --- внешние API -----------------------------------------------------------
ARXIV_API = os.environ.get("ARXIV_MCP_API", "https://export.arxiv.org/api/query")
ARXIV_PDF = os.environ.get("ARXIV_MCP_PDF", "https://arxiv.org/pdf")
# ar5iv отдаёт полный текст статьи в HTML — используется, когда PDF-эндпоинт недоступен.
AR5IV = os.environ.get("ARXIV_MCP_AR5IV", "https://ar5iv.labs.arxiv.org/html")
OPENALEX_API = os.environ.get("ARXIV_MCP_OPENALEX", "https://api.openalex.org/works")
# Polite pool OpenAlex: если задан e-mail, запросы идут в приоритетную очередь.
OPENALEX_MAILTO = os.environ.get("OPENALEX_MAILTO", "")

# --- сетевые параметры -----------------------------------------------------
TIMEOUT = float(os.environ.get("ARXIV_MCP_TIMEOUT", "20"))
RETRIES = int(os.environ.get("ARXIV_MCP_RETRIES", "3"))
BACKOFF = float(os.environ.get("ARXIV_MCP_BACKOFF", "1.5"))
# arXiv просит не чаще 1 запроса в 3 секунды.
ARXIV_MIN_INTERVAL = float(os.environ.get("ARXIV_MCP_MIN_INTERVAL", "3.0"))
USER_AGENT = os.environ.get(
    "ARXIV_MCP_UA", "arxiv-mcp/1.0 (AI4Science course; mailto:student@example.org)"
)

# --- кэш -------------------------------------------------------------------
CACHE_DIR = Path(os.environ.get("ARXIV_MCP_CACHE", Path.home() / ".cache" / "arxiv_mcp"))
CACHE_TTL_SEARCH = int(os.environ.get("ARXIV_MCP_TTL_SEARCH", str(24 * 3600)))
CACHE_TTL_META = int(os.environ.get("ARXIV_MCP_TTL_META", str(7 * 24 * 3600)))
# Разрешать отдачу просроченного кэша, если сеть недоступна (offline-режим).
CACHE_STALE_OK = os.environ.get("ARXIV_MCP_STALE_OK", "1") != "0"

# --- журнал вызовов (append-only JSONL) ------------------------------------
JOURNAL = Path(
    os.environ.get("ARXIV_MCP_JOURNAL", Path.home() / ".cache" / "arxiv_mcp" / "calls.jsonl")
)

# --- поведение инструментов ------------------------------------------------
DEFAULT_LIMIT = int(os.environ.get("ARXIV_MCP_LIMIT", "5"))
MAX_LIMIT = int(os.environ.get("ARXIV_MCP_MAX_LIMIT", "25"))
# Сколько id цитируемых работ запрашивать одним батчем у OpenAlex.
REF_BATCH = int(os.environ.get("ARXIV_MCP_REF_BATCH", "50"))
# Сколько ссылок максимум вытягивать из графа (защита от гигантских библиографий).
REF_SCAN = int(os.environ.get("ARXIV_MCP_REF_SCAN", "200"))
