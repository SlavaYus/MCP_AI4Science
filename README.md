# arxiv-mcp — MCP-сервер поиска статей arXiv

MCP-сервер (stdio, JSON-RPC 2.0) для поиска и анализа статей на arXiv.
Источники: Atom API arXiv (метаданные, PDF/ar5iv текст) + OpenAlex (граф
цитирований, счётчики). Реализован на `FastMCP` (`mcp`), Python 3.10+.

## Инструменты

| Инструмент | Что делает | Режимы |
|------------|-----------|--------|
| `search_papers(keywords, sort, limit)` | 5 самых релевантных статей по списку ключевых слов | `sort="cited"` — самые цитируемые; `sort="new"` — самые новые |
| `get_paper(title)` | статья по названию: **абстракт** + авторы, год, arXiv id, цитирования | — |
| `get_references(title, sort, limit)` | статьи, которые **цитирует** данная (исходящие ссылки) | `cited` / `new` |
| `get_citations(title, sort, limit)` | статьи, которые **цитируют** данную (входящие цитирования) | `cited` / `new` |
| `get_paper_text(title, max_chars)` | полный текст статьи (ar5iv HTML → PDF+pypdf → абстракт) | — |
| `arxiv_health()` | диагностика сети, кэша, журнала | — |

Каждый вызов пишется в append-only журнал (переживает обрыв связи).

## Зависимости

```
pip install mcp pypdf httpx
```

В курсе уже есть venv со всеми зависимостями:
`/home/yusupov/Agent_shad/AI4Science/.venv` — `bin/arxiv-mcp` находит его
автоматически.

## Запуск

### 1. Напрямую (stdio)

```bash
cd /home/yusupov/Agent_shad/MCP_AI4Science
./bin/arxiv-mcp                      # читает JSON-RPC из stdin
```

Проверка одним запросом `tools/list`:

```bash
printf '%s\n' \
  '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2024-11-05","capabilities":{},"clientInfo":{"name":"probe","version":"0"}}}' \
  '{"jsonrpc":"2.0","method":"notifications/initialized","params":{}}' \
  '{"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}}' \
  | ./bin/arxiv-mcp
```

### 2. Автономный сценарий (без участия человека)

```bash
python3 scripts/scenario.py               # полный прогон 6 шагов
python3 scripts/scenario.py --resume      # продолжить после обрыва
python3 scripts/scenario.py --fresh       # сбросить чекпоинт
python3 scripts/scenario.py --inject-failure-at 3   # имитация обрыва связи
python3 scripts/scenario.py --offline     # только кэш, без сети
```

Сценарий поднимает сервер как дочерний процесс, выполняет все 6
инструментов в обоих режимах, пишет журнал `journal/scenario.jsonl`
(одна строка = попытка) и чекпоинт `journal/checkpoint.json`, а ответы
сохраняет в `journal/results/`. При обрыве связи сервер перезапускается и
работа продолжается с чекпоинта.

### 3. Тесты и проверка отчёта

```bash
# тесты (нужен venv с совместимым pydantic; в системном python3 версия pydantic несовместима)
/home/yusupov/Agent_shad/AI4Science/.venv/bin/python -m pytest -q

# критерий готовности (код 0 — принято)
python3 checks/check_test_report.py
```

## Подключение к Goose

### Вариант A — аргумент командной строки (без файла конфигурации)

```bash
goose session \
  --with-extension 'arxiv:/home/yusupov/Agent_shad/MCP_AI4Science/bin/arxiv-mcp'
```

### Вариант B — постоянная регистрация в `config.yaml`

Скопируйте `config.yaml` из этого репозитория в конфиг-каталог Goose
(`goose info` показывает путь; обычно `~/.config/goose/config.yaml` или
`$GOOSE_PATH_ROOT/config/config.yaml`):

```bash
cp config.yaml ~/.config/goose/config.yaml
```

В курсе MCP уже зарегистрирован в `recipes/ai4science.yaml`
(секция `extensions` → `arxiv`), поэтому для `ai4science run` / `session`
дополнительная настройка не нужна.

### Лимиты Goose (10 000 000 токенов)

Лимиты задаются переменными окружения или ключами верхнего уровня
`config.yaml` (env важнее файла):

| Ключ | Значение |
|------|----------|
| `GOOSE_CONTEXT_LIMIT` | `10000000` — размер окна контекста |
| `GOOSE_MAX_TOKENS`    | `10000000` — максимум токенов ответа |

```bash
export GOOSE_CONTEXT_LIMIT=10000000
export GOOSE_MAX_TOKENS=10000000
```

## Структура

```
src/arxiv_mcp/    реализация (server, service, arxiv_api, openalex, http, cache, relevance)
bin/arxiv-mcp     точка входа (stdio)
scripts/scenario.py  автономный сценарий с журналом и чекпоинтом
journal/          журнал и результаты прогона
report/           test_report.md (отчёт)
checks/           check_test_report.py (критерий готовности)
tests/            pytest-тесты
```

## Воспроизводимость

Результат зафиксирован git-меткой:

```bash
git tag            # список меток, напр. v1.0.0
git checkout v1.0.0
```
