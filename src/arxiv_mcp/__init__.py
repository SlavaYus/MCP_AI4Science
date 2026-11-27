"""arxiv_mcp — MCP-сервер поиска и анализа статей arXiv.

Модули:
    config      пути, переменные окружения, лимиты
    cache       дисковый кэш ответов (переживает обрыв связи)
    http        GET с ретраями, backoff, fallback на кэш, журналированием
    arxiv_api   клиент Atom API arXiv (поиск, метаданные, PDF)
    openalex    клиент OpenAlex (граф цитирований, счётчики)
    relevance   TF-IDF косинус для «наиболее релевантные»
    service     бизнес-логика: search_papers / get_paper / references / citations
    server      FastMCP-обёртка (stdio)
"""

__version__ = "1.0.0"
